from decimal import Decimal

from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.test import TestCase
from django.utils import timezone

from accounts.testing import mfa_client
from tracking.models import ConsumptionSchedule
from tracking.test_doses import customer_client
from . import services
from .models import CustomerProduct, Product

User = get_user_model()
PW = "S0me-long-pass-123"


class StaffStockViewTests(TestCase):
    """The staff product list carries the same "days left" the customer sees, plus the fields the customer card gained."""

    def setUp(self):
        cache.clear()
        self.staff_user = User.objects.create_user("staff@example.com", PW, role="STAFF")
        self.staff = mfa_client("staff@example.com", PW)
        self.product = Product.objects.create(name="Mix", brand="Acme", packaging_unit="tub", consumption_unit="scoop")
        self.profile, self.client_ = customer_client("c@example.com")
        self.assignment = CustomerProduct.objects.create(customer=self.profile, product=self.product, assigned_by=self.staff_user)
        self.url = f"/api/inventory/customers/{self.profile.pk}/products/"

    def _buy_and_schedule(self):
        services.record_purchase(self.assignment.pk, Decimal("10"), timezone.localdate(), self.staff_user, package_count=2)
        ConsumptionSchedule.objects.create(
            customer_product=self.assignment, time_slot="MORNING", scheduled_time="08:00",
            quantity_per_dose=Decimal("3"), effective_from=timezone.localdate(),
        )

    def test_days_left_is_present_and_empty_when_nothing_is_scheduled(self):
        row = self.staff.get(self.url).json()[0]
        self.assertIn("days_left", row)
        self.assertIsNone(row["days_left"])
        self.assertIsNone(row["days_left_pooled_label"])

    def test_staff_and_customer_see_the_same_days_left(self):
        self._buy_and_schedule()
        staff_row = self.staff.get(self.url).json()[0]
        customer_card = self.client_.get("/api/inventory/my/stock/").json()[0]
        self.assertIsNotNone(staff_row["days_left"])
        self.assertEqual(staff_row["days_left"], customer_card["days_left"])
        self.assertEqual(staff_row["low_stock_threshold_days"], customer_card["low_stock_threshold_days"])

    def test_a_finished_product_has_no_days_left(self):
        self._buy_and_schedule()
        CustomerProduct.objects.filter(pk=self.assignment.pk).update(status="COMPLETED", ended_at=timezone.now())
        row = self.staff.get(self.url).json()[0]
        self.assertEqual((row["status"], row["days_left"]), ("COMPLETED", None))

    def test_customer_stock_card_now_says_status_and_threshold(self):
        services.record_purchase(self.assignment.pk, Decimal("10"), timezone.localdate(), self.staff_user)
        card = self.client_.get("/api/inventory/my/stock/").json()[0]
        self.assertEqual((card["status"], card["low_stock_threshold_days"]), ("ACTIVE", 4))   # 4 is the model default
        CustomerProduct.objects.filter(pk=self.assignment.pk).update(status="PAUSED")
        self.assertEqual(self.client_.get("/api/inventory/my/stock/").json()[0]["status"], "PAUSED")

    def test_unknown_customer_is_still_a_clean_404(self):
        import uuid
        self.assertEqual(self.staff.get(f"/api/inventory/customers/{uuid.uuid4()}/products/").status_code, 404)

    def test_only_staff_can_read_the_list(self):
        self.assertEqual(self.client_.get(self.url).status_code, 403)