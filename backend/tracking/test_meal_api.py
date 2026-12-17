from datetime import timedelta
from decimal import Decimal

from django.core.cache import cache
from django.contrib.auth import get_user_model
from rest_framework.test import APIClient

from accounts.testing import mfa_client
from customers.models import CustomerProfile
from .models import MealLog, MealSchedule
from .test_meals import PW, MealBase

User = get_user_model()


class MealApiTests(MealBase):
    def setUp(self):
        super().setUp()
        cache.clear()
        self.staff_client = mfa_client("staff@example.com", PW)
        self.client_ = APIClient()
        self.client_.post("/api/auth/login/", {"email": "c@example.com", "password": PW}, format="json")

    def test_staff_creates_lists_and_ends_a_meal_schedule(self):
        body = {"kind": "SHAKE", "time_slot": "MORNING", "scheduled_time": "08:00"}
        res = self.staff_client.post(f"/api/tracking/customers/{self.profile.pk}/meal-schedules/", body, format="json")
        self.assertEqual(res.status_code, 201)
        again = self.staff_client.post(f"/api/tracking/customers/{self.profile.pk}/meal-schedules/", body, format="json")
        self.assertEqual(again.status_code, 409)                      # same meal, same slot
        listed = self.staff_client.get(f"/api/tracking/customers/{self.profile.pk}/meal-schedules/").json()
        self.assertEqual(len(listed), 3)
        ended = self.staff_client.post(f"/api/tracking/meal-schedules/{res.json()['id']}/end/")
        self.assertEqual(ended.status_code, 200)
        self.assertIsNotNone(ended.json()["effective_until"])

    def test_customer_cannot_manage_schedules(self):
        res = self.client_.post(f"/api/tracking/customers/{self.profile.pk}/meal-schedules/",
                                {"kind": "SHAKE", "time_slot": "MORNING", "scheduled_time": "08:00"}, format="json")
        self.assertEqual(res.status_code, 403)

    def test_customer_sees_today_and_yesterday_with_options(self):
        MealSchedule.objects.update(effective_from=self.today - timedelta(days=3))   # new schedules start today
        rows = self.client_.get("/api/tracking/my/meals/").json()
        self.assertEqual(len(rows), 4)                                # 2 meals x 2 days
        shake = next(r for r in rows if r["kind"] == "SHAKE")
        self.assertEqual(shake["status"], "PENDING")
        self.assertEqual({o["name"] for o in shake["options"]}, {"Formula 1 Vanilla", "Formula 1 Chocolate"})
        self.assertEqual(shake["choose_total"], 3)
        self.assertEqual((shake["usually_at_centre"], shake["people_default"]), (False, 1))

    def test_customer_reports_and_sees_the_lines(self):
        body = {"schedule_id": str(self.shake.pk), "consumption_date": str(self.today), "status": "CONSUMED",
                "picks": [{"customer_product": str(self.f1_van.pk), "quantity": 2},
                          {"customer_product": str(self.f1_choc.pk), "quantity": 1}]}
        res = self.client_.post("/api/tracking/my/meals/", body, format="json")
        self.assertEqual((res.status_code, res.json()["changed"]), (200, True))
        self.assertEqual(self.left(self.f1_van), Decimal("58"))
        shake = next(r for r in self.client_.get("/api/tracking/my/meals/").json()
                     if r["kind"] == "SHAKE" and r["consumption_date"] == str(self.today))
        self.assertEqual(shake["status"], "CONSUMED")
        self.assertEqual(len(shake["lines"]), 4)                      # two flavours, protein, Shakemate

    def test_bad_total_is_a_409_and_changes_nothing(self):
        body = {"schedule_id": str(self.shake.pk), "consumption_date": str(self.today), "status": "CONSUMED",
                "picks": [{"customer_product": str(self.f1_van.pk), "quantity": 2}]}
        self.assertEqual(self.client_.post("/api/tracking/my/meals/", body, format="json").status_code, 409)
        self.assertEqual(self.left(self.f1_van), Decimal("60"))
        self.assertEqual(MealLog.objects.filter(status="CONSUMED").count(), 0)

    def test_someone_elses_schedule_is_a_404(self):
        other_user = User.objects.create_customer("o@example.com", PW, email_verified=True)
        CustomerProfile.objects.create(user=other_user, phone="8", approval_status="APPROVED")
        other = APIClient()
        other.post("/api/auth/login/", {"email": "o@example.com", "password": PW}, format="json")
        body = {"schedule_id": str(self.shake.pk), "consumption_date": str(self.today), "status": "SKIPPED"}
        self.assertEqual(other.post("/api/tracking/my/meals/", body, format="json").status_code, 404)

    def test_staff_correction_needs_a_reason_and_fixes_old_days(self):
        day = self.today - timedelta(days=5)
        body = {"schedule_id": str(self.shake.pk), "consumption_date": str(day), "status": "SKIPPED"}
        self.assertEqual(self.staff_client.post("/api/tracking/meals/correct/", body, format="json").status_code, 400)
        MealSchedule.objects.filter(pk=self.shake.pk).update(effective_from=day - timedelta(days=1))
        body["reason"] = "Customer told us"
        self.assertEqual(self.staff_client.post("/api/tracking/meals/correct/", body, format="json").status_code, 200)
        # the same old day is refused to the customer
        self.assertEqual(self.client_.post("/api/tracking/my/meals/", body, format="json").status_code, 409)

    def test_centre_flag_is_saved_and_returned(self):
        body = {"kind": "SHAKE", "time_slot": "MORNING", "scheduled_time": "08:00", "usually_at_centre": True}
        res = self.staff_client.post(f"/api/tracking/customers/{self.profile.pk}/meal-schedules/", body, format="json")
        self.assertEqual((res.status_code, res.json()["usually_at_centre"]), (201, True))

    def test_stock_cards_show_pooled_days_left(self):
        cards = {c["product"]: c for c in self.client_.get("/api/inventory/my/stock/").json()}
        van, choc = cards["Formula 1 Vanilla"], cards["Formula 1 Chocolate"]
        self.assertEqual((van["days_left"], van["days_left_pooled_label"]), ("40.0", "Formula 1"))   # 120 scoops, 3 a night
        self.assertEqual(van["days_left"], choc["days_left"])                                         # the same figure on each flavour
        self.assertEqual(cards["Shakemate"]["days_left"], "18.0")
        self.assertEqual(cards["Afresh Peach"]["days_left"], "50.0")

    def test_single_product_still_uses_its_own_schedule(self):
        MealSchedule.objects.all().delete()                           # no meals, so nothing is pooled
        cards = self.client_.get("/api/inventory/my/stock/").json()
        self.assertTrue(all(c["days_left"] is None and c["days_left_pooled_label"] is None for c in cards))