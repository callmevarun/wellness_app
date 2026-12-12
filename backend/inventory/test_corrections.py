import uuid
from datetime import timedelta
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.utils import timezone
from rest_framework.test import APIClient

from accounts.testing import mfa_client
from notifications.models import Notification
from tracking.models import ConsumptionSchedule, DoseLog
from tracking.test_doses import DoseBase
from .models import CustomerProduct, ProductPackage, StockTransaction

User = get_user_model()
PW = "S0me-long-pass-123"


class CorrectionBase(DoseBase):
    def package(self):
        return ProductPackage.objects.order_by("created_at").first()

    def adjust(self, remaining, reason="Recount at the shop", package=None, client=None):
        pid = package or self.package().pk
        body = {"remaining_quantity": str(remaining), "reason": reason}
        return (client or self.staff).post(f"/api/inventory/packages/{pid}/adjust/", body, format="json")

    def set_status(self, status, assignment=None, client=None):
        aid = assignment or self.assignment.pk
        return (client or self.staff).post(f"/api/inventory/customer-products/{aid}/status/", {"status": status}, format="json")


class AdjustmentTests(CorrectionBase):
    def test_starting_stock_for_an_existing_customer(self):
        self.stock(units=60, count=1)                      # bought a full tub...
        res = self.adjust(35, "Starting stock at launch")  # ...but 25 scoops were already used before the app
        self.assertEqual((res.status_code, res.json()["changed"], res.json()["stock_in_hand"]), (200, True, "35.00"))
        package = self.package()
        self.assertEqual((package.remaining_quantity, package.status), (Decimal("35.00"), "OPENED"))
        row = StockTransaction.objects.get(transaction_type="ADJUSTMENT")
        self.assertEqual((row.quantity, row.reason, row.created_by), (Decimal("-25.00"), "Starting stock at launch", self.staff_user))
        self.assert_ledger_matches_balances()

    def test_empty_and_back_again(self):
        self.stock(units=10, count=1)
        self.adjust(0, "Spilled")
        self.assertEqual((self.package().remaining_quantity, self.package().status), (Decimal("0.00"), "EMPTY"))
        self.adjust(10, "Found it again")
        self.assertEqual((self.package().remaining_quantity, self.package().status), (Decimal("10.00"), "OPENED"))
        self.assert_ledger_matches_balances()

    def test_asking_for_the_current_balance_changes_nothing(self):
        self.stock(units=10, count=1)
        res = self.adjust(10)                              # a sealed tub, counted full
        self.assertEqual((res.status_code, res.json()["changed"]), (200, False))
        self.assertEqual(self.package().status, "UNOPENED")
        self.adjust(6)
        again = self.adjust(6)                             # the same request repeated
        self.assertFalse(again.json()["changed"])
        self.assertEqual(StockTransaction.objects.filter(transaction_type="ADJUSTMENT").count(), 1)

    def test_cannot_exceed_the_original_size_and_bad_input_is_refused(self):
        self.stock(units=10, count=1)
        self.assertEqual(self.adjust("10.01").status_code, 409)
        for bad in ("-1", "abc", "1.234", ""):
            self.assertEqual(self.adjust(bad).status_code, 400, bad)
        for reason in ("", "   "):
            self.assertEqual(self.adjust(5, reason).status_code, 400, reason)
        self.assertEqual(self.staff.post(f"/api/inventory/packages/{self.package().pk}/adjust/", {"remaining_quantity": "5"}, format="json").status_code, 400)
        self.assertEqual(StockTransaction.objects.filter(transaction_type="ADJUSTMENT").count(), 0)
        self.assertEqual(self.package().remaining_quantity, Decimal("10.00"))

    def test_raising_a_balance_is_allowed_up_to_the_original(self):
        self.stock(units=10, count=1)
        self.report()                                      # 8 left
        res = self.adjust(10, "Customer did not take it")
        self.assertEqual(res.status_code, 200)
        self.assertEqual((self.package().remaining_quantity, self.package().status), (Decimal("10.00"), "OPENED"))
        self.assert_ledger_matches_balances()

    def test_a_dose_change_that_would_overfill_a_package_is_refused_clearly(self):
        self.stock(units=10, count=1)
        self.report()                                      # takes 2: 8 left
        self.adjust(10, "Topped back up")                  # staff already restored it
        res = self.report(status="SKIPPED")                # reversing the dose would add 2 more: 12 > 10
        self.assertEqual(res.status_code, 409)
        self.assertIn("started with", res.json()["detail"])
        self.assertEqual(DoseLog.objects.get().status, "CONSUMED")          # nothing half-done
        self.assertEqual(StockTransaction.objects.filter(transaction_type="REVERSAL").count(), 0)
        self.assertEqual(self.package().remaining_quantity, Decimal("10.00"))
        self.assert_ledger_matches_balances()

    def test_a_lower_balance_can_trigger_a_low_stock_alert(self):
        self.stock(units=60, count=1)
        self.assertEqual(Notification.objects.filter(notification_type="LOW_STOCK").count(), 0)
        self.adjust(8)                                     # 4 days at 2 a day
        self.assertEqual(Notification.objects.filter(notification_type="LOW_STOCK").count(), 2)

    def test_unknown_package_and_wrong_roles(self):
        self.stock(units=10, count=1)
        self.assertEqual(self.adjust(5, package=uuid.uuid4()).status_code, 404)
        self.assertEqual(self.adjust(5, client=self.client_).status_code, 403)
        User.objects.create_superuser("admin@example.com", PW)
        self.assertEqual(self.adjust(5, client=mfa_client("admin@example.com", PW)).status_code, 403)
        self.assertIn(self.adjust(5, client=APIClient()).status_code, (401, 403))
        self.assertEqual(self.package().remaining_quantity, Decimal("10.00"))


class ProductStatusTests(CorrectionBase):
    def test_pausing_stops_reports_estimates_and_alerts_and_resuming_restores_them(self):
        self.stock(units=60, count=1)
        res = self.set_status("PAUSED")
        self.assertEqual((res.status_code, res.json()["status"], res.json()["changed"]), (200, "PAUSED", True))
        self.assertEqual(self.report().status_code, 409)                                   # the customer cannot report
        page = self.staff.get(f"/api/tracking/customers/{self.profile.pk}/profile/").json()
        self.assertIsNone(page["products"][0]["days_left"])
        self.assertEqual(ConsumptionSchedule.objects.count(), 1)                           # the schedule is left alone
        self.set_status("ACTIVE")
        self.assertEqual(self.report().status_code, 200)
        self.assertEqual(self.staff.get(f"/api/tracking/customers/{self.profile.pk}/profile/").json()["products"][0]["days_left"], "29.0")

    def test_completing_ends_the_course_and_tidies_the_schedules(self):
        self.stock(units=60, count=1)
        today = self.today
        night = ConsumptionSchedule.objects.create(      # running, ends in the future
            customer_product=self.assignment, time_slot="NIGHT", scheduled_time="21:00", quantity_per_dose=Decimal("2"),
            effective_from=today - timedelta(days=5), effective_until=today + timedelta(days=20))
        old = ConsumptionSchedule.objects.create(        # already ended
            customer_product=self.assignment, time_slot="EVENING", scheduled_time="18:00", quantity_per_dose=Decimal("1"),
            effective_from=today - timedelta(days=9), effective_until=today - timedelta(days=4))
        future = ConsumptionSchedule.objects.create(     # never started
            customer_product=self.assignment, time_slot="AFTERNOON", scheduled_time="14:00", quantity_per_dose=Decimal("1"),
            effective_from=today + timedelta(days=3))
        res = self.set_status("COMPLETED")
        self.assertEqual((res.status_code, res.json()["status"]), (200, "COMPLETED"))
        self.assertIsNotNone(CustomerProduct.objects.get().ended_at)
        self.schedule.refresh_from_db(), night.refresh_from_db(), old.refresh_from_db()
        self.assertEqual(self.schedule.effective_until, today)                             # open-ended: stopped today
        self.assertEqual(night.effective_until, today)                                     # running: shortened to today
        self.assertEqual(old.effective_until, today - timedelta(days=4))                   # history untouched
        self.assertFalse(ConsumptionSchedule.objects.filter(pk=future.pk).exists())        # never ran: removed
        self.assertEqual(ProductPackage.objects.get().remaining_quantity, Decimal("60.00"))   # the stock record stays
        self.assertEqual(self.report().status_code, 409)

    def test_completed_is_final_but_the_product_can_be_assigned_again(self):
        self.set_status("COMPLETED")
        self.assertEqual(self.set_status("ACTIVE").status_code, 409)
        self.assertEqual(self.set_status("PAUSED").status_code, 409)
        again = self.staff.post(f"/api/inventory/customers/{self.profile.pk}/products/", {"product_id": str(self.product.pk)}, format="json")
        self.assertEqual(again.status_code, 201)                                            # a new course, a new record
        self.assertEqual(CustomerProduct.objects.count(), 2)

    def test_repeating_a_status_changes_nothing(self):
        self.assertFalse(self.set_status("ACTIVE").json()["changed"])
        self.set_status("PAUSED")
        self.assertFalse(self.set_status("PAUSED").json()["changed"])
        self.set_status("COMPLETED")
        done = self.set_status("COMPLETED")
        self.assertEqual((done.status_code, done.json()["changed"]), (200, False))

    def test_a_paused_product_can_be_completed_directly(self):
        self.set_status("PAUSED")
        self.assertEqual(self.set_status("COMPLETED").status_code, 200)

    def test_bad_values_unknown_ids_and_roles(self):
        self.assertEqual(self.set_status("PENDING").status_code, 400)
        self.assertEqual(self.set_status("nonsense").status_code, 400)
        self.assertEqual(self.set_status("PAUSED", assignment=uuid.uuid4()).status_code, 404)
        self.assertEqual(self.set_status("PAUSED", client=self.client_).status_code, 403)
        self.assertIn(self.set_status("PAUSED", client=APIClient()).status_code, (401, 403))
        self.assertEqual(CustomerProduct.objects.get().status, "ACTIVE")

    def test_completing_a_product_with_recorded_doses_keeps_them(self):
        self.stock(units=60, count=1)
        self.report()
        self.set_status("COMPLETED")
        self.assertEqual(DoseLog.objects.count(), 1)
        self.assert_ledger_matches_balances()