from unittest.mock import patch

from django.core import mail
from django.core.cache import cache
from django.test import override_settings
from rest_framework.test import APITestCase

from . import google_signin
from .models import User


class GoogleLoginTests(APITestCase):
    def setUp(self):
        cache.clear()                                      # forget throttle counts from other tests

    def sign_in(self, email="new@gmail.com", **extra):     # fake Google's answer: tests never go online
        claims = {"sub": "g-1", "email": email, "email_verified": True, "given_name": "Asha", **extra}
        with patch.object(google_signin, "verify_credential", return_value=claims):
            return self.client.post("/api/auth/google/", {"credential": "x"}, format="json")

    def test_new_gmail_account_is_pending_and_verified(self):
        self.assertEqual(self.sign_in().data["access_state"], "PENDING")
        user = User.objects.get()
        self.assertTrue(user.email_verified)
        self.assertFalse(user.has_usable_password())

    def test_new_other_domain_must_verify_email(self):
        with self.captureOnCommitCallbacks(execute=True):
            response = self.sign_in("a@yahoo.com")
        self.assertEqual(response.data["access_state"], "EMAIL_UNVERIFIED")
        self.assertEqual(len(mail.outbox), 1)

    def test_same_sub_signs_in_again(self):
        self.sign_in()
        self.assertEqual(self.sign_in("changed@gmail.com").status_code, 200)
        self.assertEqual(User.objects.count(), 1)

    def test_linking_unverified_account_disables_password(self):
        user = User.objects.create_customer("new@gmail.com", "Str0ng-pass!23")
        self.sign_in()
        user.refresh_from_db()
        self.assertEqual(user.google_sub, "g-1")
        self.assertFalse(user.has_usable_password())

    def test_linking_verified_account_keeps_password(self):
        user = User.objects.create_customer("a@firm.com", "Str0ng-pass!23", email_verified=True)
        self.sign_in("a@firm.com", hd="firm.com")
        user.refresh_from_db()
        self.assertEqual(user.google_sub, "g-1")
        self.assertTrue(user.has_usable_password())

    def test_refusals_change_nothing(self):
        User.objects.create_customer("a@yahoo.com", "Str0ng-pass!23")
        User.objects.create_user("boss@gmail.com", "Str0ng-pass!23", role=User.Role.STAFF)
        User.objects.create_customer("off@gmail.com", "Str0ng-pass!23", is_active=False)
        User.objects.create_customer("taken@gmail.com", "Str0ng-pass!23", google_sub="other")
        for email in ["a@yahoo.com", "boss@gmail.com", "off@gmail.com", "taken@gmail.com"]:
            self.assertEqual(self.sign_in(email).status_code, 403, email)
        self.assertFalse(User.objects.filter(google_sub="g-1").exists())

    def test_unverified_google_email_is_refused(self):
        self.assertEqual(self.sign_in(email_verified=False).status_code, 403)

    @override_settings(GOOGLE_CLIENT_ID="")
    def test_off_without_client_id(self):
        response = self.client.post("/api/auth/google/", {"credential": "x"}, format="json")
        self.assertEqual(response.status_code, 503)

    @override_settings(GOOGLE_CLIENT_ID="test-client")
    def test_bad_token_and_network_failure(self):
        from google.auth import exceptions
        for error, status in [(ValueError(), 400), (exceptions.TransportError(), 503)]:
            with patch.object(google_signin.id_token, "verify_oauth2_token", side_effect=error):
                response = self.client.post("/api/auth/google/", {"credential": "x"}, format="json")
            self.assertEqual(response.status_code, status)