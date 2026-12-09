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


import uuid
from datetime import timedelta
from decimal import Decimal

from django.utils import timezone

from customers.models import CustomerProfile as Profile
from .models import StockTransaction


class PurchaseFlowTests(TestCase):
    def setUp(self):
        cache.clear()
        self.staff_user = User.objects.create_user("staff@example.com", PW, role="STAFF")
        self.staff = mfa_client("staff@example.com", PW)
        self.product = Product.objects.create(name="Mix", brand="Acme", packaging_unit="tub", consumption_unit="scoop")
        self.profile = Profile.objects.create(user=User.objects.create_customer("c@example.com", PW))
        self.profile.approval_status = "APPROVED"
        self.profile.save()
        self.assign_url = f"/api/inventory/customers/{self.profile.pk}/products/"

    def assign(self, **extra):
        return self.staff.post(self.assign_url, {"product_id": str(self.product.pk), **extra}, format="json")

    def buy(self, assignment_id, quantity="30", **extra):
        body = {"units_per_package": quantity, "purchase_date": str(timezone.localdate()), **extra}
        return self.staff.post(f"/api/inventory/customer-products/{assignment_id}/purchases/", body, format="json")

    def test_assign_then_buy_writes_package_and_ledger_row(self):
        aid = self.assign().json()["id"]
        res = self.buy(aid, "30")
        self.assertEqual(res.status_code, 201)
        package = ProductPackage.objects.get()
        self.assertEqual((package.remaining_quantity, package.status), (Decimal("30.00"), "UNOPENED"))
        self.assertEqual((package.packaging_unit, package.consumption_unit), ("tub", "scoop"))
        row = StockTransaction.objects.get()
        self.assertEqual((row.transaction_type, row.quantity, row.created_by), ("PURCHASE", Decimal("30.00"), self.staff_user))
        shown = self.staff.get(self.assign_url).json()[0]
        self.assertEqual(shown["stock_in_hand"], "30.00")

    def test_stock_adds_up_across_packages(self):
        aid = self.assign().json()["id"]
        self.buy(aid, "30")
        self.buy(aid, "12.5")
        self.assertEqual(self.staff.get(self.assign_url).json()[0]["stock_in_hand"], "42.50")

    def test_cannot_assign_to_unapproved_customer(self):
        self.profile.approval_status = "PENDING"
        self.profile.save()
        self.assertEqual(self.assign().status_code, 409)

    def test_cannot_assign_retired_or_unknown_product(self):
        self.product.is_active = False
        self.product.save()
        self.assertEqual(self.assign().status_code, 409)
        res = self.staff.post(self.assign_url, {"product_id": str(uuid.uuid4())}, format="json")
        self.assertEqual(res.status_code, 409)

    def test_duplicate_open_assignment_refused_but_allowed_after_completion(self):
        aid = self.assign().json()["id"]
        self.assertEqual(self.assign().status_code, 409)
        CustomerProduct.objects.filter(pk=aid).update(status="COMPLETED", ended_at=timezone.now())
        self.assertEqual(self.assign().status_code, 201)

    def test_bad_quantities_and_dates_rejected(self):
        aid = self.assign().json()["id"]
        for bad in ("0", "-5", "abc", "1.234", "99999999999"):
            self.assertEqual(self.buy(aid, bad).status_code, 400, bad)
        tomorrow = str(timezone.localdate() + timedelta(days=1))
        self.assertEqual(self.buy(aid, "30", purchase_date=tomorrow).status_code, 409)
        self.assertEqual(ProductPackage.objects.count(), 0)
        self.assertEqual(StockTransaction.objects.count(), 0)

    def test_completed_course_refuses_purchases(self):
        aid = self.assign().json()["id"]
        CustomerProduct.objects.filter(pk=aid).update(status="COMPLETED", ended_at=timezone.now())
        self.assertEqual(self.buy(aid).status_code, 409)

    def test_repeat_with_same_key_writes_nothing_new(self):
        aid = self.assign().json()["id"]
        key = str(uuid.uuid4())
        first = self.buy(aid, "30", idempotency_key=key)
        second = self.buy(aid, "30", idempotency_key=key)
        self.assertEqual((first.status_code, second.status_code), (201, 200))
        self.assertEqual(first.json()[0]["id"], second.json()[0]["id"])
        self.assertEqual(ProductPackage.objects.count(), 1)
        self.assertEqual(self.buy(aid, "99", idempotency_key=key).status_code, 409)   # same key, different purchase

    def test_catalogue_edit_does_not_rewrite_package_units(self):
        aid = self.assign().json()["id"]
        self.buy(aid)
        self.product.name = "Renamed"
        self.product.save()
        self.assertEqual(ProductPackage.objects.get().consumption_unit, "scoop")

    def test_customer_and_anonymous_refused(self):
        from customers.tests import registered_client
        from rest_framework.test import APIClient
        _, client = registered_client("other@example.com")
        self.assertEqual(client.get(self.assign_url).status_code, 403)
        self.assertEqual(client.post(self.assign_url, {"product_id": str(self.product.pk)}, format="json").status_code, 403)
        self.assertIn(APIClient().get(self.assign_url).status_code, (401, 403))

    def test_unknown_customer_is_404(self):
        self.assertEqual(self.staff.get(f"/api/inventory/customers/{uuid.uuid4()}/products/").status_code, 404)

    def test_several_packages_in_one_purchase(self):
        aid = self.assign().json()["id"]
        res = self.buy(aid, "30", package_count=3)
        self.assertEqual(res.status_code, 201)
        self.assertEqual(len(res.json()), 3)
        self.assertEqual(ProductPackage.objects.count(), 3)
        self.assertEqual(StockTransaction.objects.count(), 3)             # one ledger row per package
        self.assertEqual(self.staff.get(self.assign_url).json()[0]["stock_in_hand"], "90.00")

    def test_repeat_of_multi_package_purchase_writes_nothing_new(self):
        aid = self.assign().json()["id"]
        key = str(uuid.uuid4())
        first = self.buy(aid, "30", package_count=2, idempotency_key=key)
        second = self.buy(aid, "30", package_count=2, idempotency_key=key)
        self.assertEqual((first.status_code, second.status_code), (201, 200))
        self.assertEqual(sorted(p["id"] for p in first.json()), sorted(p["id"] for p in second.json()))
        self.assertEqual(ProductPackage.objects.count(), 2)
        self.assertEqual(self.buy(aid, "30", package_count=3, idempotency_key=key).status_code, 409)

    def test_bad_package_counts_rejected(self):
        aid = self.assign().json()["id"]
        for bad in (0, -1, 21, "x"):
            self.assertEqual(self.buy(aid, "30", package_count=bad).status_code, 400, bad)
        self.assertEqual(ProductPackage.objects.count(), 0)