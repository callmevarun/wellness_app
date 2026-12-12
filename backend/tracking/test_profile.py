import uuid
from datetime import timedelta
from decimal import Decimal

from django.utils import timezone
from rest_framework.test import APIClient

from customers.models import WellnessGoal
from inventory.models import CustomerProduct
from .models import ConsumptionSchedule, DoseLog, WeightRecord
from .test_doses import DoseBase, customer_client


class ProfileBase(DoseBase):
    """DoseBase gives a customer with one product and a schedule of 2 scoops a day (one person, morning)."""

    def setUp(self):
        super().setUp()
        self.url = f"/api/tracking/customers/{self.profile.pk}/profile/"

    def page(self):
        res = self.staff.get(self.url)
        self.assertEqual(res.status_code, 200)
        return res.json()

    def block(self):
        return self.page()["products"][0]

    def second_schedule(self, per_dose="2", **extra):
        return ConsumptionSchedule.objects.create(
            customer_product=self.assignment, time_slot="NIGHT", scheduled_time="21:00",
            quantity_per_dose=Decimal(per_dose), effective_from=self.today - timedelta(days=10), **extra,
        )


class DaysLeftTests(ProfileBase):
    def test_days_left_is_stock_divided_by_daily_use(self):
        self.stock(units=20, count=1)
        self.assertEqual(self.block()["days_left"], "10.0")           # 20 scoops, 2 a day
        self.assertEqual(self.block()["attention"], [])

    def test_sharing_multiplies_the_daily_use(self):
        self.stock(units=20, count=1)
        self.assignment.people_sharing = 2
        self.assignment.save()
        self.assertEqual(self.block()["days_left"], "5.0")            # 4 scoops a day now

    def test_two_schedules_add_up(self):
        self.stock(units=20, count=1)
        self.second_schedule("3")
        self.assertEqual(self.block()["days_left"], "4.0")            # 5 a day

    def test_result_rounds_down(self):
        self.stock(units=7, count=1)
        self.assertEqual(self.block()["days_left"], "3.5")
        self.stock(units=1, count=1)                                    # 8 scoops total
        self.assertEqual(self.block()["days_left"], "4.0")
        self.second_schedule("3")                                       # 5 a day: 8 / 5 = 1.6
        self.assertEqual(self.block()["days_left"], "1.6")

    def test_ended_and_future_schedules_do_not_count(self):
        self.stock(units=20, count=1)
        self.second_schedule("2", effective_until=self.today - timedelta(days=1))      # ended yesterday
        ConsumptionSchedule.objects.create(
            customer_product=self.assignment, time_slot="EVENING", scheduled_time="18:00",
            quantity_per_dose=Decimal("5"), effective_from=self.today + timedelta(days=3),
        )
        self.assertEqual(self.block()["days_left"], "10.0")

    def test_no_estimate_without_a_running_schedule_or_when_paused(self):
        self.stock(units=20, count=1)
        self.schedule.effective_until = self.today - timedelta(days=1)
        self.schedule.save()
        self.assertIsNone(self.block()["days_left"])
        self.schedule.effective_until = None
        self.schedule.save()
        self.assignment.status = "PAUSED"
        self.assignment.save()
        self.assertIsNone(self.block()["days_left"])


class AttentionFlagTests(ProfileBase):
    def test_low_stock_triggers_at_the_threshold_but_not_above(self):
        self.stock(units=8, count=1)                                    # exactly 4.0 days, threshold is 4
        self.assertEqual(self.block()["attention"], ["LOW_STOCK"])
        self.stock(units=1, count=1)                                    # 9 scoops: 4.5 days
        self.assertEqual(self.block()["attention"], [])

    def test_out_of_stock(self):
        self.assertEqual(self.block()["attention"], ["OUT_OF_STOCK"])

    def test_no_schedule_flag_but_not_when_one_is_about_to_start(self):
        self.stock(units=20, count=1)
        self.schedule.effective_until = self.today - timedelta(days=1)
        self.schedule.save()
        self.assertEqual(self.block()["attention"], ["NO_SCHEDULE"])
        ConsumptionSchedule.objects.create(
            customer_product=self.assignment, time_slot="MORNING", scheduled_time="08:00",
            quantity_per_dose=Decimal("2"), effective_from=self.today + timedelta(days=2),
        )
        self.assertEqual(self.block()["attention"], [])

    def test_shortfall_is_flagged_and_shown_in_recent_doses(self):
        self.report()                                                   # no stock at all: the whole dose is short
        page = self.page()
        self.assertEqual(page["products"][0]["attention"], ["OUT_OF_STOCK", "SHORTFALL"])
        self.assertEqual(page["recent_doses"][0]["shortfall_quantity"], "2.00")
        self.assertEqual(page["needs_attention"][0]["flags"], ["OUT_OF_STOCK", "SHORTFALL"])
        self.assertEqual(page["needs_attention"][0]["product"], "Mix")

    def test_old_shortfalls_stop_being_flagged(self):
        self.stock(units=100, count=1)
        old = self.today - timedelta(days=20)
        DoseLog.objects.create(schedule=self.schedule, consumption_date=old, quantity=2, unit="scoop",
                               status="CONSUMED", shortfall_quantity=1, consumed_at=timezone.now(),
                               first_reported_at=timezone.now(), last_reported_at=timezone.now())
        self.assertEqual(self.page()["recent_doses"], [])
        self.assertEqual(self.block()["attention"], [])

    def test_paused_product_shows_no_stock_alerts(self):
        self.assignment.status = "PAUSED"
        self.assignment.save()
        self.assertEqual(self.block()["attention"], [])

    def test_a_healthy_page_needs_no_attention(self):
        self.stock(units=60, count=1)
        self.assertEqual(self.page()["needs_attention"], [])


class ContentTests(ProfileBase):
    def test_product_block_shows_stock_sharing_and_packages(self):
        self.stock(units=10, count=2)
        self.assignment.people_sharing = 2
        self.assignment.save()
        self.report()                                                   # opens the older tub (2 scoops x 2 people)
        block = self.block()
        self.assertEqual((block["product"]["name"], block["stock_in_hand"], block["people_sharing"]), ("Mix", "16.00", 2))
        self.assertEqual((block["closed_count"], block["open_count"]), (1, 1))
        self.assertEqual(len(block["packages"]), 2)
        self.assertEqual([s["time_slot"] for s in block["schedules"]], ["MORNING"])
        self.assertEqual(block["days_left"], "4.0")                     # 16 / (2 x 2)

    def test_completed_products_are_hidden_and_ended_schedules_are_not_listed(self):
        self.schedule.effective_until = self.today - timedelta(days=1)
        self.schedule.save()
        self.assertEqual(self.block()["schedules"], [])
        CustomerProduct.objects.update(status="COMPLETED", ended_at=timezone.now())
        self.assertEqual(self.page()["products"], [])

    def test_doses_are_limited_to_the_last_14_days(self):
        for ago in (0, 13, 14, 30):
            DoseLog.objects.create(schedule=self.schedule, consumption_date=self.today - timedelta(days=ago),
                                   quantity=2, unit="scoop")
        shown = [d["consumption_date"] for d in self.page()["recent_doses"]]
        self.assertEqual(shown, [str(self.today), str(self.today - timedelta(days=13))])

    def test_weights_block_has_summary_last_five_and_no_corrected_entries(self):
        now = timezone.now()
        records = [WeightRecord.objects.create(customer=self.profile, weight_kg=Decimal(90 - i), recorded_at=now - timedelta(days=20 - i),
                                               recorded_by=self.staff_user) for i in range(7)]
        wrong = WeightRecord.objects.create(customer=self.profile, weight_kg=Decimal("99"), recorded_at=now - timedelta(days=1),
                                            recorded_by=self.staff_user)
        WeightRecord.objects.create(customer=self.profile, weight_kg=Decimal("83"), recorded_at=wrong.recorded_at,
                                    recorded_by=self.staff_user, corrects=wrong, notes="typo")
        weights = self.page()["weights"]
        self.assertEqual(len(weights["recent"]), 5)
        self.assertNotIn("99.00", [r["weight_kg"] for r in weights["recent"]])
        self.assertEqual((weights["summary"]["current_weight"], weights["summary"]["starting_weight"]), ("83.00", "90.00"))

    def test_goals_and_status_history_with_private_reasons(self):
        WellnessGoal.objects.create(customer=self.profile, goal_type="WEIGHT_LOSS", start_weight=90, target_weight=75,
                                    start_date=self.today)
        self.staff.post(f"/api/customers/{self.profile.pk}/status/", {"status": "SUSPENDED", "reason": "Missed payments"}, format="json")
        page = self.page()
        self.assertEqual([(g["goal_type"], g["target_weight"]) for g in page["goals"]], [("WEIGHT_LOSS", "75.00")])
        self.assertEqual(page["customer"]["approval_status"], "SUSPENDED")
        self.assertEqual(page["customer"]["status_history"][0]["reason"], "Missed payments")
        self.assertEqual(page["customer"]["email"], "c@example.com")

    def test_pending_customer_has_an_empty_but_valid_page(self):
        customer_client("p@example.com", "PENDING")
        from django.contrib.auth import get_user_model
        pending = get_user_model().objects.get(email="p@example.com").customer_profile
        page = self.staff.get(f"/api/tracking/customers/{pending.pk}/profile/").json()
        self.assertEqual((page["products"], page["recent_doses"], page["needs_attention"], page["goals"]), ([], [], [], []))
        self.assertEqual(page["customer"]["approval_status"], "PENDING")
        self.assertIsNone(page["weights"]["summary"]["current_weight"])

    def test_one_customers_page_never_contains_anothers_data(self):
        other, _ = customer_client("other@example.com")
        WeightRecord.objects.create(customer=other, weight_kg=Decimal("55"), recorded_at=timezone.now(), recorded_by=self.staff_user)
        self.assertIsNone(self.page()["weights"]["summary"]["current_weight"])
        self.assertEqual(len(self.page()["products"]), 1)


class AccessTests(ProfileBase):
    def test_only_staff_may_open_it(self):
        self.assertEqual(self.client_.get(self.url).status_code, 403)
        self.assertIn(APIClient().get(self.url).status_code, (401, 403))

    def test_unknown_customer_is_404(self):
        self.assertEqual(self.staff.get(f"/api/tracking/customers/{uuid.uuid4()}/profile/").status_code, 404)

    def test_query_count_grows_slowly_with_more_products(self):
        from django.db import connection
        from django.test.utils import CaptureQueriesContext
        from inventory.models import Product
        self.stock(units=20, count=2)
        for name in ("Fibre", "Tea", "Aloe"):                           # three more products for the same customer
            product = Product.objects.create(name=name, brand="Acme", packaging_unit="tub", consumption_unit="scoop")
            CustomerProduct.objects.create(customer=self.profile, product=product, assigned_by=self.staff_user)
        with CaptureQueriesContext(connection) as queries:
            self.assertEqual(len(self.staff.get(self.url).json()["products"]), 4)
        self.assertLess(len(queries), 40)                               # a ceiling that catches accidental per-row loops