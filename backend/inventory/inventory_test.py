from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.test import TestCase

from accounts.testing import mfa_client
from customers.models import CustomerProfile
from .models import CustomerProduct, Product, ProductPackage

User = get_user_model()
PW = "S0me-long-pass-123"
URL = "/api/inventory/products/"
TUB = {"name": "Protein Mix", "brand": "Acme", "packaging_unit": "tub", "consumption_unit": "scoop"}


class ProductApiTests(TestCase):
    def setUp(self):
        cache.clear()
        User.objects.create_user("staff@example.com", PW, role="STAFF")
        self.staff = mfa_client("staff@example.com", PW)         # logged in through both steps

    def make(self, **override):
        return self.staff.post(URL, {**TUB, **override}, format="json")

    def test_staff_can_create_and_list(self):
        self.assertEqual(self.make().status_code, 201)
        rows = self.staff.get(URL).json()
        self.assertEqual([r["name"] for r in rows], ["Protein Mix"])

    def test_blank_and_missing_fields_rejected(self):
        self.assertEqual(self.make(name="   ").status_code, 400)
        self.assertEqual(self.staff.post(URL, {"name": "X"}, format="json").status_code, 400)
        self.assertEqual(Product.objects.count(), 0)

    def test_duplicate_name_and_brand_ignores_case_and_spaces(self):
        self.make()
        self.assertEqual(self.make(name="  protein mix ", brand="ACME").status_code, 409)
        self.assertEqual(self.make(brand="Other").status_code, 201)      # same name, different brand is fine

    def test_edit_and_retire(self):
        pid = self.make().json()["id"]
        res = self.staff.patch(f"{URL}{pid}/", {"description": "Vanilla", "is_active": False}, format="json")
        self.assertEqual(res.status_code, 200)
        self.assertFalse(res.json()["is_active"])
        self.assertEqual(self.staff.get(URL + "?active=true").json(), [])
        self.assertEqual(len(self.staff.get(URL).json()), 1)             # still there for history

    def test_rename_cannot_clash_but_can_keep_own_name(self):
        self.make()
        other = self.make(name="Fibre").json()["id"]
        self.assertEqual(self.staff.patch(f"{URL}{other}/", {"name": "protein mix"}, format="json").status_code, 409)
        self.assertEqual(self.staff.patch(f"{URL}{other}/", {"name": "Fibre"}, format="json").status_code, 200)

    def test_units_locked_once_a_package_exists(self):
        pid = self.make().json()["id"]
        product = Product.objects.get(pk=pid)
        self.assertEqual(self.staff.patch(f"{URL}{pid}/", {"consumption_unit": "spoon"}, format="json").status_code, 200)
        staff_user = User.objects.get(email="staff@example.com")
        customer = User.objects.create_customer("c@example.com", PW)
        profile = CustomerProfile.objects.create(user=customer)
        assignment = CustomerProduct.objects.create(customer=profile, product=product, assigned_by=staff_user)
        ProductPackage.objects.create(
            customer_product=assignment, packaging_unit="tub", consumption_unit="spoon",
            original_quantity=30, remaining_quantity=30, purchase_date="2026-12-01", recorded_by=staff_user,
        )
        self.assertEqual(self.staff.patch(f"{URL}{pid}/", {"consumption_unit": "scoop"}, format="json").status_code, 409)
        self.assertEqual(self.staff.patch(f"{URL}{pid}/", {"consumption_unit": "spoon"}, format="json").status_code, 200)  # unchanged value is fine
        self.assertEqual(self.staff.patch(f"{URL}{pid}/", {"description": "ok"}, format="json").status_code, 200)

    def test_unknown_product_is_404(self):
        self.assertEqual(self.staff.get(URL + "11111111-1111-1111-1111-111111111111/").status_code, 404)


class ProductAccessTests(TestCase):
    def setUp(self):
        cache.clear()

    def test_anonymous_refused(self):
        from rest_framework.test import APIClient
        self.assertIn(APIClient().get(URL).status_code, (401, 403))

    def test_customer_refused(self):
        from customers.tests import registered_client
        _, client = registered_client()
        self.assertEqual(client.get(URL).status_code, 403)
        self.assertEqual(client.post(URL, TUB, format="json").status_code, 403)

    def test_technical_admin_refused(self):
        User.objects.create_superuser("admin@example.com", PW)
        admin = mfa_client("admin@example.com", PW)
        self.assertEqual(admin.get(URL).status_code, 403)

    def test_staff_without_second_step_refused(self):
        from rest_framework.test import APIClient
        from accounts.testing import add_device
        user = User.objects.create_user("s2@example.com", PW, role="STAFF")
        add_device(user)
        client = APIClient()
        client.post("/api/auth/login/", {"email": "s2@example.com", "password": PW}, format="json")
        self.assertEqual(client.get(URL).status_code, 403)             # password alone is not enough