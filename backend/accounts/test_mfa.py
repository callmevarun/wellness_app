from io import StringIO
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.core.cache import cache
from django.test import TestCase
from django_otp.plugins.otp_static.models import StaticDevice
from django_otp.plugins.otp_totp.models import TOTPDevice
from rest_framework.test import APIClient

from .testing import current_code, mfa_client

PW = "Str0ng-passphrase-42"


class MfaTests(TestCase):
    def setUp(self):
        cache.clear()                                                # reset throttle counters
        self.user = get_user_model().objects.create_user("s@example.com", PW, role="STAFF")

    def password_login(self):
        client = APIClient()
        res = client.post("/api/auth/login/", {"email": "s@example.com", "password": PW}, format="json")
        return client, res

    def test_password_alone_gives_no_staff_access(self):
        TOTPDevice.objects.create(user=self.user, name="p")
        client, res = self.password_login()
        self.assertEqual(res.json()["access_state"], "MFA_REQUIRED")
        self.assertEqual(client.get("/api/customers/").status_code, 403)

    def test_code_unlocks_access(self):
        self.assertEqual(mfa_client("s@example.com", PW).get("/api/customers/").status_code, 200)

    def test_recovery_code_works_once(self):
        TOTPDevice.objects.create(user=self.user, name="p")
        StaticDevice.objects.create(user=self.user, name="r").token_set.create(token="abcd2345")
        client, _ = self.password_login()
        res = client.post("/api/auth/mfa/verify/", {"code": "ABCD2345"}, format="json")
        self.assertEqual(res.json()["recovery_codes_remaining"], 0)
        client, _ = self.password_login()
        client.logout()
        client, _ = self.password_login()
        res = client.post("/api/auth/mfa/verify/", {"code": "abcd2345"}, format="json")
        self.assertEqual(res.status_code, 400)

    def test_enroll_command_adds_phone_and_ten_codes(self):
        def type_code(prompt):                                       # plays the human reading the phone
            return current_code(TOTPDevice.objects.get(user=self.user))
        with patch("builtins.input", type_code):
            call_command("enroll_totp", email="s@example.com", stdout=StringIO())
        self.assertTrue(TOTPDevice.objects.get(user=self.user).confirmed)
        self.assertEqual(StaticDevice.objects.get(user=self.user).token_set.count(), 10)