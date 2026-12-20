from decimal import Decimal

from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.db import connection
from django.test import TestCase
from django.test.utils import CaptureQueriesContext

from accounts.testing import mfa_client
from inventory.models import CustomerProduct, Product
from tracking.test_doses import customer_client
from .models import Notification

User = get_user_model()
PW = "S0me-long-pass-123"
URL = "/api/notifications/"


class CustomerLinkTests(TestCase):
    """Each alert says which customer it is about, so staff can open that customer straight from an alert."""

    def setUp(self):
        cache.clear()
        self.staff_user = User.objects.create_user("staff@example.com", PW, role="STAFF")
        self.staff = mfa_client("staff@example.com", PW)
        self.profile, self.client_ = customer_client("c@example.com")
        product = Product.objects.create(name="Mix", brand="Acme", packaging_unit="tub", consumption_unit="scoop")
        self.assignment = CustomerProduct.objects.create(customer=self.profile, product=product, assigned_by=self.staff_user)

    def make(self, user, kind, related_type="", related_id=None, dedup=""):
        return Notification.objects.create(
            user=user, title=kind, message="body", notification_type=kind,
            related_object_type=related_type, related_object_id=related_id, dedup_key=dedup,
        )

    def test_a_registration_alert_points_at_the_customer_profile(self):
        self.make(self.staff_user, "CUSTOMER_REGISTRATION", "CUSTOMER_PROFILE", self.profile.pk)
        row = self.staff.get(URL).json()[0]
        self.assertEqual(row["customer_id"], str(self.profile.pk))

    def test_a_low_stock_alert_for_staff_finds_the_customer_through_the_product(self):
        self.make(self.staff_user, "LOW_STOCK", "CUSTOMER_PRODUCT", self.assignment.pk, dedup="low:1")
        row = self.staff.get(URL).json()[0]
        self.assertEqual((row["related_object_type"], row["customer_id"]), ("CUSTOMER_PRODUCT", str(self.profile.pk)))

    def test_an_alert_with_no_related_object_has_no_customer(self):
        self.make(self.staff_user, "GENERAL")
        self.assertIsNone(self.staff.get(URL).json()[0]["customer_id"])

    def test_a_customers_own_low_stock_alert_names_themselves(self):
        self.make(self.profile.user, "LOW_STOCK", "CUSTOMER_PRODUCT", self.assignment.pk, dedup="low:2")
        self.assertEqual(self.client_.get(URL).json()[0]["customer_id"], str(self.profile.pk))

    def test_marking_one_read_keeps_the_customer_in_the_reply(self):
        n = self.make(self.staff_user, "LOW_STOCK", "CUSTOMER_PRODUCT", self.assignment.pk, dedup="low:3")
        reply = self.staff.post(f"{URL}{n.pk}/read/").json()
        self.assertTrue(reply["is_read"])
        self.assertEqual(reply["customer_id"], str(self.profile.pk))

    def test_the_number_of_queries_does_not_grow_with_the_number_of_alerts(self):
        def queries_for_one_page():
            with CaptureQueriesContext(connection) as ctx:
                self.staff.get(URL)
            return len(ctx)

        self.make(self.staff_user, "LOW_STOCK", "CUSTOMER_PRODUCT", self.assignment.pk, dedup="low:one")
        with_one = queries_for_one_page()
        for i in range(8):
            self.make(self.staff_user, "LOW_STOCK", "CUSTOMER_PRODUCT", self.assignment.pk, dedup=f"low:more{i}")
        self.assertEqual(queries_for_one_page(), with_one)       # 9 alerts cost the same as 1: the lookup is done in bulk