import uuid
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.test import TestCase
from django.utils import timezone

from accounts.testing import mfa_client
from customers.models import CustomerProfile
from tracking.test_doses import customer_client
from . import services
from .models import CustomerProduct, Product

User = get_user_model()
PW = "S0me-long-pass-123"


class SharingAndStockTests(TestCase):
    def setUp(self):
        cache.clear()
        self.staff_user = User.objects.create_user("staff@example.com", PW, role="STAFF")
        self.staff = mfa_client("staff@example.com", PW)
        self.product = Product.objects.create(name="Mix", brand="Acme", packaging_unit="tub", consumption_unit="scoop")
        self.profile, self.client_ = customer_client("c@example.com")
        self.assignment = CustomerProduct.objects.create(customer=self.profile, product=self.product, assigned_by=self.staff_user)
        self.sharing_url = f"/api/inventory/my/products/{self.assignment.pk}/sharing/"

    def test_assigning_can_set_the_sharing_number_and_defaults_to_one(self):
        other_product = Product.objects.create(name="Fibre", brand="Acme", packaging_unit="tub", consumption_unit="scoop")
        url = f"/api/inventory/customers/{self.profile.pk}/products/"
        res = self.staff.post(url, {"product_id": str(other_product.pk), "people_sharing": 3}, format="json")
        self.assertEqual((res.status_code, res.json()["people_sharing"]), (201, 3))
        self.assertEqual(CustomerProduct.objects.get(product=self.product).people_sharing, 1)

    def test_invalid_numbers_are_rejected_everywhere(self):
        for bad in (0, 11, -2, "x"):
            self.assertEqual(self.client_.patch(self.sharing_url, {"people_sharing": bad}, format="json").status_code, 400, bad)
            self.assertEqual(self.staff.patch(f"/api/inventory/customer-products/{self.assignment.pk}/",
                                              {"people_sharing": bad}, format="json").status_code, 400, bad)

    def test_customer_sets_their_own_default(self):
        res = self.client_.patch(self.sharing_url, {"people_sharing": 2}, format="json")
        self.assertEqual((res.status_code, res.json()["people_sharing"]), (200, 2))
        self.assertEqual(CustomerProduct.objects.get().people_sharing, 2)

    def test_staff_sets_it_too(self):
        res = self.staff.patch(f"/api/inventory/customer-products/{self.assignment.pk}/", {"people_sharing": 4}, format="json")
        self.assertEqual((res.status_code, res.json()["people_sharing"]), (200, 4))

    def test_customer_cannot_touch_someone_elses_product(self):
        _, other = customer_client("other@example.com")
        self.assertEqual(other.patch(self.sharing_url, {"people_sharing": 2}, format="json").status_code, 404)
        missing = f"/api/inventory/my/products/{uuid.uuid4()}/sharing/"
        self.assertEqual(self.client_.patch(missing, {"people_sharing": 2}, format="json").status_code, 404)
        self.assertEqual(CustomerProduct.objects.get().people_sharing, 1)

    def test_completed_course_cannot_change_sharing(self):
        CustomerProduct.objects.update(status="COMPLETED", ended_at=timezone.now())
        self.assertEqual(self.client_.patch(self.sharing_url, {"people_sharing": 2}, format="json").status_code, 409)

    def test_roles_are_kept_apart(self):
        self.assertEqual(self.staff.patch(self.sharing_url, {"people_sharing": 2}, format="json").status_code, 403)
        url = f"/api/inventory/customer-products/{self.assignment.pk}/"
        self.assertEqual(self.client_.patch(url, {"people_sharing": 2}, format="json").status_code, 403)
        self.assertEqual(self.staff.get("/api/inventory/my/stock/").status_code, 403)

    def test_stock_screen_shows_closed_and_open_packages(self):
        services.record_purchase(self.assignment.pk, Decimal("10"), timezone.localdate(), self.staff_user, package_count=2)
        card = self.client_.get("/api/inventory/my/stock/").json()[0]
        self.assertEqual((card["product"], card["closed_count"], card["open_count"], card["total_remaining"]),
                         ("Mix", 2, 0, "20.00"))
        self.assertEqual([p["state"] for p in card["packages"]], ["CLOSED", "CLOSED"])
        # one dose opens the older tub automatically
        from tracking.models import ConsumptionSchedule
        schedule = ConsumptionSchedule.objects.create(
            customer_product=self.assignment, time_slot="MORNING", scheduled_time="08:00",
            quantity_per_dose=Decimal("3"), effective_from=timezone.localdate(),
        )
        body = {"schedule_id": str(schedule.pk), "consumption_date": str(timezone.localdate()), "status": "CONSUMED"}
        self.client_.post("/api/tracking/my/doses/", body, format="json")
        card = self.client_.get("/api/inventory/my/stock/").json()[0]
        self.assertEqual((card["closed_count"], card["open_count"], card["total_remaining"]), (1, 1, "17.00"))
        self.assertEqual([p["state"] for p in card["packages"]], ["OPEN", "CLOSED"])
        self.assertEqual(card["packages"][0]["remaining_quantity"], "7.00")

    def test_stock_screen_hides_empty_completed_and_other_customers_products(self):
        services.record_purchase(self.assignment.pk, Decimal("1"), timezone.localdate(), self.staff_user)
        other_profile, _ = customer_client("other@example.com")
        other = CustomerProduct.objects.create(customer=other_profile, product=self.product, assigned_by=self.staff_user)
        services.record_purchase(other.pk, Decimal("5"), timezone.localdate(), self.staff_user)
        cards = self.client_.get("/api/inventory/my/stock/").json()
        self.assertEqual([c["total_remaining"] for c in cards], ["1.00"])
        CustomerProduct.objects.filter(pk=self.assignment.pk).update(status="COMPLETED", ended_at=timezone.now())
        self.assertEqual(self.client_.get("/api/inventory/my/stock/").json(), [])