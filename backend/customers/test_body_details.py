from datetime import date, timedelta
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.test import TestCase
from django.utils import timezone
from rest_framework.test import APIClient

from accounts.testing import mfa_client
from .models import CustomerProfile
from .services import age_on

User = get_user_model()
PW = "S0me-long-pass-123"


class BodyDetailsTests(TestCase):
    def setUp(self):
        cache.clear()
        user = User.objects.create_customer("c@example.com", PW, email_verified=True)
        self.profile = CustomerProfile.objects.create(user=user, phone="9999999999", approval_status="APPROVED")
        User.objects.create_user("staff@example.com", PW, role="STAFF")
        self.client_ = APIClient()
        self.client_.post("/api/auth/login/", {"email": "c@example.com", "password": PW}, format="json")

    def adult(self, years):
        return str(timezone.localdate().replace(year=timezone.localdate().year - years) - timedelta(days=3))

    def test_age_counts_whole_years(self):
        self.assertEqual(age_on(date(2000, 6, 15), date(2026, 6, 14)), 25)
        self.assertEqual(age_on(date(2000, 6, 15), date(2026, 6, 15)), 26)

    def test_customer_saves_and_reads_back(self):
        res = self.client_.patch("/api/customers/me/", {"date_of_birth": self.adult(30), "height_cm": "172.5"}, format="json")
        self.assertEqual(res.status_code, 200)
        self.assertEqual((res.json()["age"], res.json()["height_cm"]), (30, "172.5"))
        self.profile.refresh_from_db()
        self.assertEqual(self.profile.height_cm, Decimal("172.5"))

    def test_sending_only_height_leaves_date_of_birth_alone(self):
        self.client_.patch("/api/customers/me/", {"date_of_birth": self.adult(30)}, format="json")
        self.client_.patch("/api/customers/me/", {"height_cm": "160"}, format="json")
        self.profile.refresh_from_db()
        self.assertIsNotNone(self.profile.date_of_birth)

    def test_null_clears_a_value(self):
        self.client_.patch("/api/customers/me/", {"height_cm": "160"}, format="json")
        self.client_.patch("/api/customers/me/", {"height_cm": None}, format="json")
        self.profile.refresh_from_db()
        self.assertIsNone(self.profile.height_cm)

    def test_silly_values_are_refused(self):
        for body in ({"height_cm": "20"}, {"height_cm": "400"}, {"date_of_birth": str(timezone.localdate())},
                     {"date_of_birth": "1800-01-01"}, {"date_of_birth": self.adult(5)}):
            self.assertEqual(self.client_.patch("/api/customers/me/", body, format="json").status_code, 400, body)

    def test_details_complete_does_not_depend_on_them(self):
        self.assertIsNone(self.client_.get("/api/customers/me/").json()["date_of_birth"])
        self.assertFalse(self.client_.get("/api/customers/me/").json()["details_complete"])   # unchanged rule: name and phone

    def test_staff_sees_age_and_height_on_the_detail(self):
        self.client_.patch("/api/customers/me/", {"date_of_birth": self.adult(41), "height_cm": "180"}, format="json")
        res = mfa_client("staff@example.com", PW).get(f"/api/customers/{self.profile.pk}/").json()
        self.assertEqual((res["age"], res["height_cm"]), (41, "180.0"))