import uuid
from datetime import timedelta
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.test import TestCase
from django.utils import timezone
from rest_framework.test import APIClient

from accounts.testing import mfa_client
from customers.models import WellnessGoal
from .models import WeightRecord
from .test_doses import customer_client

User = get_user_model()
PW = "S0me-long-pass-123"


class WeightBase(TestCase):
    def setUp(self):
        cache.clear()
        self.staff_user = User.objects.create_user("staff@example.com", PW, role="STAFF")
        self.staff = mfa_client("staff@example.com", PW)
        self.profile, self.client_ = customer_client("c@example.com")
        self.weights_url = f"/api/tracking/customers/{self.profile.pk}/weights/"
        self.goals_url = f"/api/tracking/customers/{self.profile.pk}/goals/"
        self.now = timezone.now()

    def ago(self, days):
        return (self.now - timedelta(days=days)).replace(microsecond=0).isoformat()

    def add(self, kg, days_ago=0, **extra):
        body = {"weight_kg": str(kg), "recorded_at": self.ago(days_ago), **extra}
        return self.staff.post(self.weights_url, body, format="json")

    def goal(self, goal_type="WEIGHT_LOSS", **extra):
        return self.staff.post(self.goals_url, {"goal_type": goal_type, **extra}, format="json")

    def summary(self):
        return self.staff.get(self.weights_url).json()["summary"]


class RecordingTests(WeightBase):
    def test_record_and_read_back(self):
        res = self.add("82.5", notes="First visit")
        self.assertEqual((res.status_code, res.json()["weight_kg"], res.json()["notes"]), (201, "82.50", "First visit"))
        self.assertEqual(WeightRecord.objects.get().recorded_by, self.staff_user)

    def test_default_time_is_now(self):
        res = self.staff.post(self.weights_url, {"weight_kg": "70"}, format="json")
        self.assertEqual(res.status_code, 201)
        self.assertLess(self.now - WeightRecord.objects.get().recorded_at, timedelta(minutes=2))

    def test_implausible_or_malformed_weights_refused(self):
        for bad in ("19.99", "400.01", "0", "-70", "700", "abc", "70.123", ""):
            self.assertEqual(self.add(bad).status_code, 400, bad)
        self.assertEqual(WeightRecord.objects.count(), 0)

    def test_future_time_refused(self):
        self.assertEqual(self.add("70", days_ago=-1).status_code, 409)

    def test_double_click_is_refused_but_a_different_weight_or_time_is_fine(self):
        self.assertEqual(self.add("70", days_ago=2).status_code, 201)
        self.assertEqual(self.add("70", days_ago=2).status_code, 409)
        self.assertEqual(self.add("71", days_ago=2).status_code, 201)
        self.assertEqual(self.add("70", days_ago=3).status_code, 201)
        self.assertEqual(WeightRecord.objects.count(), 3)

    def test_only_approved_customers_get_weights(self):
        _, _ = customer_client("p@example.com", "PENDING")
        pending = User.objects.get(email="p@example.com").customer_profile
        res = self.staff.post(f"/api/tracking/customers/{pending.pk}/weights/", {"weight_kg": "70"}, format="json")
        self.assertEqual(res.status_code, 409)
        self.assertEqual(self.staff.post(f"/api/tracking/customers/{uuid.uuid4()}/weights/", {"weight_kg": "70"}, format="json").status_code, 409)
        self.assertEqual(self.staff.get(f"/api/tracking/customers/{uuid.uuid4()}/weights/").status_code, 404)


class CorrectionTests(WeightBase):
    def correct(self, record_id, kg, note="Typed the wrong digit", **extra):
        return self.staff.post(f"/api/tracking/weights/{record_id}/correct/", {"weight_kg": str(kg), "note": note, **extra}, format="json")

    def test_correction_replaces_the_wrong_value_and_keeps_it_visible_to_staff(self):
        wrong = self.add("87", days_ago=1).json()["id"]
        res = self.correct(wrong, "78")
        self.assertEqual((res.status_code, res.json()["corrects"]), (201, wrong))
        self.assertEqual(self.summary()["current_weight"], "78.00")
        rows = self.staff.get(self.weights_url).json()["records"]
        self.assertEqual({(r["weight_kg"], r["corrected"]) for r in rows}, {("87.00", True), ("78.00", False)})
        self.assertEqual(WeightRecord.objects.count(), 2)                      # nothing was deleted or edited
        self.assertEqual(WeightRecord.objects.get(pk=wrong).weight_kg, Decimal("87.00"))

    def test_correction_keeps_the_original_time_unless_given(self):
        wrong = self.add("87", days_ago=5).json()["id"]
        new = self.correct(wrong, "78").json()
        self.assertEqual(WeightRecord.objects.get(pk=new["id"]).recorded_at, WeightRecord.objects.get(pk=wrong).recorded_at)

    def test_a_note_is_required(self):
        wrong = self.add("87").json()["id"]
        for body in ({"note": ""}, {"note": "   "}, {}):
            res = self.staff.post(f"/api/tracking/weights/{wrong}/correct/", {"weight_kg": "78", **body}, format="json")
            self.assertEqual(res.status_code, 400, body)

    def test_a_record_can_only_be_corrected_once_but_the_correction_can_be_corrected(self):
        wrong = self.add("87").json()["id"]
        first = self.correct(wrong, "78").json()["id"]
        self.assertEqual(self.correct(wrong, "79").status_code, 409)
        self.assertEqual(self.correct(first, "77.5", note="Scale was off").status_code, 201)
        self.assertEqual(self.summary()["current_weight"], "77.50")

    def test_unknown_record_and_bad_values(self):
        self.assertEqual(self.correct(uuid.uuid4(), "78").status_code, 409)
        wrong = self.add("87").json()["id"]
        self.assertEqual(self.correct(wrong, "700").status_code, 400)
        self.assertEqual(self.correct(wrong, "78", recorded_at=self.ago(-1)).status_code, 409)


class SummaryTests(WeightBase):
    def test_current_weight_is_the_latest_by_time_not_by_entry_order(self):
        self.add("80", days_ago=0)
        self.add("85", days_ago=10)                  # entered later, but measured earlier
        self.assertEqual(self.summary()["current_weight"], "80.00")

    def test_without_a_goal_starting_is_the_first_record(self):
        self.add("90", days_ago=20)
        self.add("84", days_ago=1)
        s = self.summary()
        self.assertEqual((s["starting_weight"], s["current_weight"], s["target_weight"], s["change_since_start"]),
                         ("90.00", "84.00", None, "-6.00"))

    def test_with_a_goal_starting_and_target_come_from_the_goal(self):
        self.add("90", days_ago=20)
        self.goal(start_weight="88", target_weight="75")
        self.add("84", days_ago=1)
        s = self.summary()
        self.assertEqual((s["starting_weight"], s["current_weight"], s["target_weight"], s["change_since_start"], s["goal_type"]),
                         ("88.00", "84.00", "75.00", "-4.00", "WEIGHT_LOSS"))

    def test_no_data_gives_empty_summary(self):
        s = self.summary()
        self.assertEqual((s["starting_weight"], s["current_weight"], s["target_weight"], s["change_since_start"]), (None,) * 4)


class GoalTests(WeightBase):
    def test_start_weight_defaults_to_the_current_weight(self):
        self.add("90", days_ago=3)
        res = self.goal(target_weight="75")
        self.assertEqual((res.status_code, res.json()["start_weight"], res.json()["target_weight"]), (201, "90.00", "75.00"))

    def test_weight_goal_without_any_weight_is_refused(self):
        self.assertEqual(self.goal(target_weight="75").status_code, 409)
        self.assertEqual(self.goal(start_weight="90").status_code, 409)          # target missing
        self.assertEqual(WellnessGoal.objects.count(), 0)

    def test_direction_must_match_the_goal_type(self):
        self.assertEqual(self.goal("WEIGHT_LOSS", start_weight="70", target_weight="80").status_code, 409)
        self.assertEqual(self.goal("WEIGHT_LOSS", start_weight="70", target_weight="70").status_code, 409)
        self.assertEqual(self.goal("WEIGHT_GAIN", start_weight="70", target_weight="60").status_code, 409)
        self.assertEqual(self.goal("WEIGHT_GAIN", start_weight="50", target_weight="58").status_code, 201)

    def test_only_one_active_weight_goal_but_lifestyle_goals_are_extra(self):
        self.assertEqual(self.goal(start_weight="90", target_weight="75").status_code, 201)
        self.assertEqual(self.goal("MAINTENANCE", start_weight="75", target_weight="75").status_code, 409)
        self.assertEqual(self.goal("LIFESTYLE").status_code, 201)
        self.assertEqual(self.goal("LIFESTYLE").status_code, 201)

    def test_finishing_a_goal_allows_a_new_one(self):
        gid = self.goal(start_weight="90", target_weight="75").json()["id"]
        res = self.staff.post(f"/api/tracking/goals/{gid}/status/", {"status": "COMPLETED"}, format="json")
        self.assertEqual((res.status_code, res.json()["status"]), (200, "COMPLETED"))
        self.assertEqual(self.staff.post(f"/api/tracking/goals/{gid}/status/", {"status": "CANCELLED"}, format="json").status_code, 409)
        self.assertEqual(self.goal(start_weight="75", target_weight="72").status_code, 201)
        self.assertEqual(self.staff.post(f"/api/tracking/goals/{gid}/status/", {"status": "ACTIVE"}, format="json").status_code, 400)

    def test_target_date_cannot_precede_start_date(self):
        today = timezone.localdate()
        res = self.goal(start_weight="90", target_weight="75", start_date=str(today), target_date=str(today - timedelta(days=1)))
        self.assertEqual(res.status_code, 409)

    def test_goal_listing_and_unknown_customer(self):
        self.goal(start_weight="90", target_weight="75")
        self.assertEqual(len(self.staff.get(self.goals_url).json()), 1)
        self.assertEqual(self.staff.get(f"/api/tracking/customers/{uuid.uuid4()}/goals/").status_code, 404)

    def test_pending_customer_cannot_get_goals(self):
        customer_client("p@example.com", "PENDING")
        pending = User.objects.get(email="p@example.com").customer_profile
        res = self.staff.post(f"/api/tracking/customers/{pending.pk}/goals/",
                              {"goal_type": "WEIGHT_LOSS", "start_weight": "90", "target_weight": "75"}, format="json")
        self.assertEqual(res.status_code, 409)


class CustomerViewAndAccessTests(WeightBase):
    def test_customer_sees_own_real_history_and_target_but_no_correction_trail(self):
        wrong = self.add("87", days_ago=2, notes="staff only note").json()["id"]
        self.staff.post(f"/api/tracking/weights/{wrong}/correct/", {"weight_kg": "78", "note": "typo"}, format="json")
        self.goal(start_weight="88", target_weight="75")
        data = self.client_.get("/api/tracking/my/weights/").json()
        self.assertEqual([r["weight_kg"] for r in data["records"]], ["78.00"])
        self.assertEqual((data["summary"]["current_weight"], data["summary"]["target_weight"]), ("78.00", "75.00"))
        self.assertEqual(set(data["records"][0]), {"id", "weight_kg", "recorded_at"})

    def test_customers_never_see_each_others_weights(self):
        self.add("80")
        other_profile, other = customer_client("other@example.com")
        data = other.get("/api/tracking/my/weights/").json()
        self.assertEqual((data["records"], data["summary"]["current_weight"]), ([], None))

    def test_customers_cannot_record_correct_or_set_goals(self):
        rec = self.add("80").json()["id"]
        body = {"weight_kg": "70"}
        self.assertEqual(self.client_.post(self.weights_url, body, format="json").status_code, 403)
        self.assertEqual(self.client_.get(self.weights_url).status_code, 403)
        self.assertEqual(self.client_.post(f"/api/tracking/weights/{rec}/correct/", {**body, "note": "x"}, format="json").status_code, 403)
        self.assertEqual(self.client_.post(self.goals_url, {"goal_type": "LIFESTYLE"}, format="json").status_code, 403)
        self.assertEqual(WeightRecord.objects.count(), 1)

    def test_staff_cannot_use_the_customer_view_and_anonymous_is_refused(self):
        self.assertEqual(self.staff.get("/api/tracking/my/weights/").status_code, 403)
        for url in (self.weights_url, self.goals_url, "/api/tracking/my/weights/"):
            self.assertIn(APIClient().get(url).status_code, (401, 403))

    def test_suspended_customer_is_refused(self):
        _, suspended = customer_client("s@example.com", "SUSPENDED")
        self.assertEqual(suspended.get("/api/tracking/my/weights/").status_code, 403)