from decimal import Decimal

from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.test import TestCase

from accounts.testing import mfa_client
from .models import Product

User = get_user_model()
PW = "S0me-long-pass-123"
URL = "/api/inventory/products/"
BASE = {"name": "Formula 1 Vanilla", "brand": "", "packaging_unit": "tub", "consumption_unit": "scoop"}


class ProductTypeTests(TestCase):
    def setUp(self):
        cache.clear()
        User.objects.create_user("staff@example.com", PW, role="STAFF")
        self.staff = mfa_client("staff@example.com", PW)

    def test_type_and_pack_size_are_saved_and_returned(self):
        res = self.staff.post(URL, {**BASE, "product_type": "FORMULA_1", "default_units_per_package": "60"}, format="json")
        self.assertEqual(res.status_code, 201)
        self.assertEqual(res.json()["product_type"], "FORMULA_1")
        self.assertEqual(res.json()["default_units_per_package"], "60.00")
        self.assertEqual(Product.objects.get().default_units_per_package, Decimal("60"))

    def test_omitting_both_keeps_old_behaviour(self):
        res = self.staff.post(URL, BASE, format="json")
        self.assertEqual(res.status_code, 201)
        self.assertEqual(res.json()["product_type"], "OTHER")
        self.assertIsNone(res.json()["default_units_per_package"])

    def test_bad_type_and_bad_pack_size_rejected(self):
        self.assertEqual(self.staff.post(URL, {**BASE, "product_type": "SHAKE"}, format="json").status_code, 400)
        self.assertEqual(self.staff.post(URL, {**BASE, "default_units_per_package": "0"}, format="json").status_code, 400)
        self.assertEqual(self.staff.post(URL, {**BASE, "default_units_per_package": "-5"}, format="json").status_code, 400)
        self.assertEqual(Product.objects.count(), 0)

    def test_patch_changes_and_clears_them(self):
        pid = self.staff.post(URL, BASE, format="json").json()["id"]
        res = self.staff.patch(f"{URL}{pid}/", {"product_type": "PROTEIN", "default_units_per_package": "66"}, format="json")
        self.assertEqual(res.json()["product_type"], "PROTEIN")
        res = self.staff.patch(f"{URL}{pid}/", {"default_units_per_package": None}, format="json")
        self.assertIsNone(res.json()["default_units_per_package"])