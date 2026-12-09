import uuid
from datetime import timedelta
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.db.models import Sum
from django.test import TestCase
from django.utils import timezone
from rest_framework.test import APIClient

from accounts.testing import mfa_client
from customers.models import CustomerProfile
from inventory import services as inventory_services
from inventory.models import CustomerProduct, Product, ProductPackage, StockTransaction
from .models import ConsumptionSchedule, DoseLog, DoseLogHistory

User = get_user_model()
PW = "S0me-long-pass-123"
MY = "/api/tracking/my/doses/"
FIX = "/api/tracking/doses/correct/"


def customer_client(email, status="APPROVED"):
    user = User.objects.create_customer(email, PW, email_verified=True)
    profile = CustomerProfile.objects.create(user=user, phone="9999999999", approval_status=status)
    client = APIClient()
    client.post("/api/auth/login/", {"email": email, "password": PW}, format="json")
    return profile, client


class DoseBase(TestCase):
    def setUp(self):
        cache.clear()
        self.today = timezone.localdate()
        self.staff_user = User.objects.create_user("staff@example.com", PW, role="STAFF")
        self.staff = mfa_client("staff@example.com", PW)
        self.profile, self.client_ = customer_client("c@example.com")
        self.product = Product.objects.create(name="Mix", brand="Acme", packaging_unit="tub", consumption_unit="scoop")
        self.assignment = CustomerProduct.objects.create(customer=self.profile, product=self.product, assigned_by=self.staff_user)
        self.schedule = ConsumptionSchedule.objects.create(
            customer_product=self.assignment, time_slot="MORNING", scheduled_time="08:00",
            quantity_per_dose=Decimal("2"), effective_from=self.today - timedelta(days=10),
        )

    def stock(self, units=3, count=2):
        inventory_services.record_purchase(self.assignment.pk, Decimal(units), self.today, self.staff_user, package_count=count)

    def report(self, day=None, status="CONSUMED", client=None, schedule=None):
        body = {"schedule_id": str(schedule or self.schedule.pk), "consumption_date": str(day or self.today), "status": status}
        return (client or self.client_).post(MY, body, format="json")

    def fix(self, day, status, reason="Customer told us", schedule=None):
        body = {"schedule_id": str(schedule or self.schedule.pk), "consumption_date": str(day), "status": status, "reason": reason}
        return self.staff.post(FIX, body, format="json")

    def assert_ledger_matches_balances(self):
        # The core promise: every package's cached balance equals the sum of its ledger rows
        for package in ProductPackage.objects.all():
            total = package.stock_transactions.aggregate(s=Sum("quantity"))["s"] or 0
            self.assertEqual(total, package.remaining_quantity, package.pk)

    def remaining(self):
        return [p.remaining_quantity for p in ProductPackage.objects.order_by("created_at")]


class ReportingTests(DoseBase):
    def test_consumed_takes_stock_from_oldest_package(self):
        self.stock()
        self.assertEqual(self.report().status_code, 200)
        self.assertEqual(self.remaining(), [Decimal("1.00"), Decimal("3.00")])
        row = StockTransaction.objects.get(transaction_type="CONSUMPTION")
        self.assertEqual((row.quantity, row.created_by), (Decimal("-2.00"), self.profile.user))
        dose = DoseLog.objects.get()
        self.assertEqual((dose.status, dose.shortfall_quantity, dose.unit), ("CONSUMED", 0, "scoop"))
        self.assertIsNotNone(dose.consumed_at)
        self.assertEqual(ProductPackage.objects.order_by("created_at")[0].status, "OPENED")
        self.assert_ledger_matches_balances()

    def test_dose_can_span_two_packages(self):
        self.stock()
        self.report(self.today - timedelta(days=1))
        self.report(self.today)
        self.assertEqual(self.remaining(), [Decimal("0.00"), Decimal("2.00")])
        self.assertEqual([p.status for p in ProductPackage.objects.order_by("created_at")], ["EMPTY", "OPENED"])
        today_dose = DoseLog.objects.get(consumption_date=self.today)
        self.assertEqual(today_dose.stock_transactions.count(), 2)      # one row per package it drew from
        self.assert_ledger_matches_balances()

    def test_shortfall_when_stock_runs_out(self):
        self.stock(units=1, count=1)
        self.report()
        dose = DoseLog.objects.get()
        self.assertEqual((dose.status, dose.shortfall_quantity), ("CONSUMED", Decimal("1.00")))
        self.assertEqual(self.remaining(), [Decimal("0.00")])
        self.assert_ledger_matches_balances()

    def test_no_stock_at_all_is_a_full_shortfall_and_still_accepted(self):
        self.assertEqual(self.report().status_code, 200)
        dose = DoseLog.objects.get()
        self.assertEqual((dose.status, dose.shortfall_quantity), ("CONSUMED", Decimal("2.00")))

    def test_repeating_the_same_report_changes_nothing(self):
        self.stock()
        self.report()
        again = self.report()
        self.assertEqual((again.status_code, again.json()["changed"]), (200, False))
        self.assertEqual(self.remaining(), [Decimal("1.00"), Decimal("3.00")])
        self.assertEqual(StockTransaction.objects.filter(transaction_type="CONSUMPTION").count(), 1)
        self.assertEqual(DoseLogHistory.objects.count(), 1)

    def test_skipped_touches_no_stock(self):
        self.stock()
        self.report(status="SKIPPED")
        self.assertEqual(self.remaining(), [Decimal("3.00"), Decimal("3.00")])
        self.assertEqual(DoseLog.objects.get().consumed_at, None)

    def test_changing_consumed_to_skipped_reverses_and_back_again_deducts(self):
        self.stock()
        self.report()
        self.report(status="SKIPPED")
        self.assertEqual(self.remaining(), [Decimal("3.00"), Decimal("3.00")])
        rev = StockTransaction.objects.get(transaction_type="REVERSAL")
        self.assertEqual((rev.quantity, rev.reversal_of.quantity), (Decimal("2.00"), Decimal("-2.00")))
        dose = DoseLog.objects.get()
        self.assertEqual((dose.status, dose.consumed_at, dose.shortfall_quantity), ("SKIPPED", None, 0))
        self.report()                                                    # changed her mind again
        self.assertEqual(self.remaining(), [Decimal("1.00"), Decimal("3.00")])
        actions = list(DoseLogHistory.objects.order_by("changed_at").values_list("action", "new_status"))
        self.assertEqual(actions, [("REPORT", "CONSUMED"), ("CORRECT", "SKIPPED"), ("CORRECT", "CONSUMED")])
        self.assert_ledger_matches_balances()

    def test_reversal_restores_a_package_across_two_sources(self):
        self.stock()
        self.report(self.today - timedelta(days=1))
        self.report(self.today)                                          # spans both packages
        self.report(self.today, "SKIPPED")
        self.assertEqual(self.remaining(), [Decimal("1.00"), Decimal("3.00")])
        self.assertEqual([p.status for p in ProductPackage.objects.order_by("created_at")], ["OPENED", "OPENED"])
        self.assert_ledger_matches_balances()

    def test_reversal_of_a_shortfall_dose_only_returns_what_was_taken(self):
        self.stock(units=1, count=1)
        self.report()
        self.report(status="SKIPPED")
        self.assertEqual(self.remaining(), [Decimal("1.00")])
        self.assertEqual(DoseLog.objects.get().shortfall_quantity, 0)
        self.assert_ledger_matches_balances()


class WindowAndRuleTests(DoseBase):
    def test_customer_window_is_today_and_yesterday(self):
        self.assertEqual(self.report(self.today - timedelta(days=1)).status_code, 200)
        self.assertEqual(self.report(self.today - timedelta(days=2)).status_code, 409)
        self.assertEqual(self.report(self.today + timedelta(days=1)).status_code, 409)
        self.assertEqual(DoseLog.objects.count(), 1)

    def test_customer_may_correct_inside_window_but_not_outside(self):
        yesterday = self.today - timedelta(days=1)
        self.report(yesterday)
        self.assertEqual(self.report(yesterday, "SKIPPED").status_code, 200)
        old = self.today - timedelta(days=4)
        DoseLog.objects.create(schedule=self.schedule, consumption_date=old, quantity=2, unit="scoop")
        self.assertEqual(self.report(old, "SKIPPED").status_code, 409)

    def test_staff_can_correct_older_days_with_a_reason(self):
        self.stock()
        old = self.today - timedelta(days=5)
        res = self.fix(old, "CONSUMED")
        self.assertEqual(res.status_code, 200)
        self.assertEqual(self.remaining(), [Decimal("1.00"), Decimal("3.00")])
        history = DoseLogHistory.objects.get()
        self.assertEqual((history.source, history.changed_by, history.reason), ("STAFF", self.staff_user, "Customer told us"))
        self.assert_ledger_matches_balances()

    def test_staff_reason_is_required(self):
        for body in ({"reason": ""}, {"reason": "   "}, {}):
            payload = {"schedule_id": str(self.schedule.pk), "consumption_date": str(self.today), "status": "SKIPPED", **body}
            self.assertEqual(self.staff.post(FIX, payload, format="json").status_code, 400, body)
        self.assertEqual(DoseLog.objects.count(), 0)

    def test_staff_cannot_report_the_future_or_days_outside_the_schedule(self):
        self.assertEqual(self.fix(self.today + timedelta(days=1), "CONSUMED").status_code, 409)
        self.assertEqual(self.fix(self.today - timedelta(days=30), "CONSUMED").status_code, 409)   # before it started

    def test_day_after_schedule_ended_is_refused(self):
        self.schedule.effective_until = self.today - timedelta(days=1)
        self.schedule.save()
        self.assertEqual(self.report(self.today).status_code, 409)

    def test_pending_is_not_a_reportable_status(self):
        self.report()
        self.assertEqual(self.report(status="PENDING").status_code, 400)
        self.assertEqual(self.report(status="nonsense").status_code, 400)

    def test_paused_product_refuses_customer_but_not_staff(self):
        self.assignment.status = "PAUSED"
        self.assignment.save()
        self.assertEqual(self.report().status_code, 409)
        self.assertEqual(self.fix(self.today, "SKIPPED").status_code, 200)

    def test_verified_dose_locks_out_the_customer_and_staff_change_clears_it(self):
        self.report()
        DoseLog.objects.update(verified_by=self.staff_user, verified_at=timezone.now())
        self.assertEqual(self.report(status="SKIPPED").status_code, 409)
        self.assertEqual(self.fix(self.today, "SKIPPED").status_code, 200)
        dose = DoseLog.objects.get()
        self.assertEqual((dose.status, dose.verified_by, dose.verified_at), ("SKIPPED", None, None))

    def test_another_customers_or_unknown_schedule_is_404(self):
        _, other = customer_client("other@example.com")
        self.assertEqual(self.report(client=other).status_code, 404)
        self.assertEqual(self.report(schedule=uuid.uuid4()).status_code, 404)
        self.assertEqual(DoseLog.objects.count(), 0)


class ListingAndAccessTests(DoseBase):
    def test_my_doses_lists_today_and_yesterday_with_status(self):
        rows = self.client_.get(MY).json()
        self.assertEqual([(r["consumption_date"], r["status"]) for r in rows],
                         [(str(self.today), "PENDING"), (str(self.today - timedelta(days=1)), "PENDING")])
        self.assertEqual((rows[0]["product"], rows[0]["quantity"], rows[0]["unit"]), ("Mix", "2.00", "scoop"))
        self.report()
        self.assertEqual(self.client_.get(MY).json()[0]["status"], "CONSUMED")
        self.assertNotIn("shortfall_quantity", self.client_.get(MY).json()[0])

    def test_my_doses_skips_paused_products_and_ended_schedules(self):
        self.schedule.effective_until = self.today - timedelta(days=1)
        self.schedule.save()
        self.assertEqual(len(self.client_.get(MY).json()), 1)            # only yesterday remains
        self.assignment.status = "PAUSED"
        self.assignment.save()
        self.assertEqual(self.client_.get(MY).json(), [])

    def test_staff_history_shows_shortfall(self):
        self.report()
        rows = self.staff.get(f"/api/tracking/customers/{self.profile.pk}/doses/").json()
        self.assertEqual((rows[0]["status"], rows[0]["shortfall_quantity"]), ("CONSUMED", "2.00"))
        self.assertEqual(self.staff.get(f"/api/tracking/customers/{uuid.uuid4()}/doses/").status_code, 404)

    def test_roles_are_kept_apart(self):
        body = {"schedule_id": str(self.schedule.pk), "consumption_date": str(self.today), "status": "CONSUMED"}
        self.assertEqual(self.staff.get(MY).status_code, 403)                     # staff are not customers
        self.assertEqual(self.staff.post(MY, body, format="json").status_code, 403)
        self.assertEqual(self.client_.post(FIX, {**body, "reason": "x"}, format="json").status_code, 403)
        self.assertEqual(self.client_.get(f"/api/tracking/customers/{self.profile.pk}/doses/").status_code, 403)
        self.assertIn(APIClient().get(MY).status_code, (401, 403))

    def test_unapproved_or_suspended_customers_are_refused(self):
        _, pending = customer_client("p@example.com", "PENDING")
        _, suspended = customer_client("s@example.com", "SUSPENDED")
        self.assertEqual(pending.get(MY).status_code, 403)
        self.assertEqual(suspended.get(MY).status_code, 403)