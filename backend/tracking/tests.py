from datetime import timedelta

from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.test import TestCase
from django.utils import timezone
from rest_framework.test import APIClient

from accounts.testing import mfa_client
from customers.models import CustomerProfile
from inventory.models import CustomerProduct, Product
from .models import ConsumptionSchedule, DoseLog

User = get_user_model()
PW = "S0me-long-pass-123"


class ScheduleTests(TestCase):
    def setUp(self):
        cache.clear()
        self.staff_user = User.objects.create_user("staff@example.com", PW, role="STAFF")
        self.staff = mfa_client("staff@example.com", PW)
        product = Product.objects.create(name="Mix", brand="Acme", packaging_unit="tub", consumption_unit="scoop")
        profile = CustomerProfile.objects.create(user=User.objects.create_customer("c@example.com", PW))
        profile.approval_status = "APPROVED"
        profile.save()
        self.assignment = CustomerProduct.objects.create(customer=profile, product=product, assigned_by=self.staff_user)
        self.url = f"/api/tracking/customer-products/{self.assignment.pk}/schedules/"
        self.today = timezone.localdate()

    def add(self, **extra):
        body = {"time_slot": "MORNING", "scheduled_time": "08:00", "quantity_per_dose": "2", **extra}
        return self.staff.post(self.url, body, format="json")

    def test_create_and_list(self):
        res = self.add()
        self.assertEqual(res.status_code, 201)
        self.assertEqual((res.json()["unit"], res.json()["effective_from"]), ("scoop", str(self.today)))
        self.assertEqual(len(self.staff.get(self.url).json()), 1)

    def test_two_slots_same_product_allowed_same_slot_overlap_refused(self):
        self.assertEqual(self.add().status_code, 201)
        self.assertEqual(self.add(time_slot="NIGHT", scheduled_time="21:00").status_code, 201)
        self.assertEqual(self.add().status_code, 409)

    def test_non_overlapping_dates_for_same_slot_allowed(self):
        self.add(effective_until=str(self.today + timedelta(days=9)))
        later = str(self.today + timedelta(days=10))
        self.assertEqual(self.add(effective_from=later, quantity_per_dose="3").status_code, 201)
        clash = str(self.today + timedelta(days=9))
        self.assertEqual(self.add(effective_from=clash).status_code, 409)

    def test_validation(self):
        for bad in ({"quantity_per_dose": "0"}, {"quantity_per_dose": "-1"}, {"time_slot": "NOON"},
                    {"scheduled_time": "25:00"}, {"quantity_per_dose": "1.234"}):
            self.assertEqual(self.add(**bad).status_code, 400, bad)
        self.assertEqual(self.add(effective_from=str(self.today - timedelta(days=1))).status_code, 409)
        self.assertEqual(self.add(effective_until=str(self.today - timedelta(days=1))).status_code, 409)
        self.assertEqual(ConsumptionSchedule.objects.count(), 0)

    def test_only_active_products_get_schedules(self):
        self.assignment.status = "PAUSED"
        self.assignment.save()
        self.assertEqual(self.add().status_code, 409)

    def test_end_then_new_schedule_can_start_after(self):
        sid = self.add().json()["id"]
        end = self.staff.post(f"/api/tracking/schedules/{sid}/end/", {}, format="json")
        self.assertEqual((end.status_code, end.json()["effective_until"]), (200, str(self.today)))
        tomorrow = str(self.today + timedelta(days=1))
        self.assertEqual(self.add(effective_from=tomorrow, quantity_per_dose="3").status_code, 201)

    def test_end_cannot_extend_or_cut_off_logged_days(self):
        sid = self.add(effective_until=str(self.today + timedelta(days=5))).json()["id"]
        too_late = str(self.today + timedelta(days=9))
        self.assertEqual(self.staff.post(f"/api/tracking/schedules/{sid}/end/", {"effective_until": too_late}, format="json").status_code, 409)
        schedule = ConsumptionSchedule.objects.get(pk=sid)
        DoseLog.objects.create(schedule=schedule, consumption_date=self.today + timedelta(days=3), quantity=2, unit="scoop")
        early = str(self.today + timedelta(days=1))
        self.assertEqual(self.staff.post(f"/api/tracking/schedules/{sid}/end/", {"effective_until": early}, format="json").status_code, 409)

    def test_delete_only_when_nothing_depends_on_it(self):
        sid = self.add().json()["id"]
        DoseLog.objects.create(schedule_id=sid, consumption_date=self.today, quantity=2, unit="scoop")
        self.assertEqual(self.staff.delete(f"/api/tracking/schedules/{sid}/").status_code, 409)
        other = self.add(time_slot="NIGHT", scheduled_time="21:00").json()["id"]
        self.assertEqual(self.staff.delete(f"/api/tracking/schedules/{other}/").status_code, 204)
        self.assertFalse(ConsumptionSchedule.objects.filter(pk=other).exists())

    def test_unknown_ids_are_404_or_409(self):
        import uuid
        self.assertEqual(self.staff.get(f"/api/tracking/customer-products/{uuid.uuid4()}/schedules/").status_code, 404)
        self.assertEqual(self.staff.delete(f"/api/tracking/schedules/{uuid.uuid4()}/").status_code, 409)

    def test_customer_and_anonymous_refused(self):
        from customers.tests import registered_client
        _, client = registered_client("other@example.com")
        self.assertEqual(client.get(self.url).status_code, 403)
        self.assertEqual(client.post(self.url, {}, format="json").status_code, 403)
        self.assertIn(APIClient().get(self.url).status_code, (401, 403))