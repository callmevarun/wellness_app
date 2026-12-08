import re
from django.conf import settings
from django.contrib.auth import get_user_model
from django.core import mail, signing
from django.core.cache import cache
from django.db import IntegrityError, transaction
from django.test import TestCase
from rest_framework.test import APIClient

from customers.models import CustomerProfile, CustomerStatusHistory
from . import services
from .access import AccessState, get_access_state

User = get_user_model()
PW = "S0me-long-pass-123"


def make_customer(email="c@example.com", verified=True, status=None):
    user = User.objects.create_customer(email, PW, email_verified=verified)
    if status:
        CustomerProfile.objects.create(user=user, phone="9999999999", approval_status=status)
    return user


class AccessStateTests(TestCase):
    def test_states(self):
        cases = [
            (make_customer("a@x.com", True, "APPROVED"), AccessState.OK),
            (make_customer("b@x.com", True, "PENDING"), AccessState.PENDING),
            (make_customer("c@x.com", True, "REJECTED"), AccessState.REJECTED),
            (make_customer("d@x.com", True, "SUSPENDED"), AccessState.SUSPENDED),
            (make_customer("e@x.com", False, "APPROVED"), AccessState.EMAIL_UNVERIFIED),
            (make_customer("f@x.com", True, None), AccessState.PENDING),
        ]
        for user, expected in cases:
            self.assertEqual(get_access_state(user), expected, user.email)

    def test_staff_and_admin_ok(self):
        staff = User.objects.create_user("s@x.com", PW, role="STAFF")
        admin = User.objects.create_superuser("t@x.com", PW)
        self.assertEqual(get_access_state(staff), AccessState.OK)
        self.assertEqual(get_access_state(admin), AccessState.OK)


class RegistrationTests(TestCase):
    def setUp(self):
        cache.clear()                    # throttle counters live in the cache; start every test clean
        self.client = APIClient()

    def register(self, email="new@example.com", password=PW, **extra):
        return self.client.post("/api/auth/register/", {"email": email, "password": password, **extra}, format="json")

    def token_from_outbox(self):
        return re.search(r"token=(\S+)", mail.outbox[-1].body).group(1)

    def test_register_creates_user_profile_and_history(self):
        res = self.register()
        self.assertEqual(res.status_code, 202)
        user = User.objects.get(email="new@example.com")
        self.assertEqual(user.role, "CUSTOMER")
        self.assertFalse(user.email_verified)
        self.assertEqual(user.customer_profile.approval_status, "PENDING")
        self.assertEqual(CustomerStatusHistory.objects.filter(customer=user.customer_profile).count(), 1)
        self.assertEqual(len(mail.outbox), 1)

    def test_role_in_request_is_ignored(self):
        self.register(role="STAFF", is_staff=True, is_superuser=True)
        user = User.objects.get(email="new@example.com")
        self.assertEqual((user.role, user.is_staff, user.is_superuser), ("CUSTOMER", False, False))

    def test_duplicate_email_gives_same_answer_and_no_second_user(self):
        first = self.register()
        second = self.register(email="NEW@example.com")      # same email, different case
        self.assertEqual((first.status_code, first.data), (second.status_code, second.data))
        self.assertEqual(User.objects.count(), 1)
        self.assertIn("already have an account", mail.outbox[-1].subject)

    def test_weak_password_rejected_and_nothing_created(self):
        for bad in ["short", "12345678", "password"]:
            self.assertEqual(self.register(password=bad).status_code, 400, bad)
        self.assertEqual(User.objects.count(), 0)

    def test_password_similar_to_email_rejected(self):
        self.assertEqual(self.register(email="varunselvam@example.com", password="varunselvam").status_code, 400)

    def test_verify_email_flow(self):
        self.register()
        token = self.token_from_outbox()
        res = self.client.post("/api/auth/verify-email/", {"token": token}, format="json")
        self.assertEqual(res.status_code, 200)
        user = User.objects.get(email="new@example.com")
        self.assertTrue(user.email_verified)
        self.assertEqual(get_access_state(user), AccessState.PENDING)   # verified, but still awaiting approval

    def test_bad_token_rejected(self):
        res = self.client.post("/api/auth/verify-email/", {"token": "garbage"}, format="json")
        self.assertEqual(res.status_code, 400)

    def test_expired_token_rejected(self):
        self.register()
        with self.assertRaises(services.InvalidToken):
            services.verify_email_token(self.token_from_outbox(), max_age=-1)

    def test_token_invalid_after_email_changes(self):
        self.register()
        token = self.token_from_outbox()
        User.objects.filter(email="new@example.com").update(email="other@example.com")
        with self.assertRaises(services.InvalidToken):
            services.verify_email_token(token)

    def test_token_for_another_purpose_rejected(self):
        self.register()
        user = User.objects.get(email="new@example.com")
        forged = signing.dumps({"uid": str(user.pk), "email": user.email}, salt="some.other.salt")
        with self.assertRaises(services.InvalidToken):
            services.verify_email_token(forged)

    def test_resend_is_generic_and_only_sends_when_needed(self):
        self.register()
        mail.outbox.clear()
        unknown = self.client.post("/api/auth/resend-verification/", {"email": "nobody@example.com"}, format="json")
        self.assertEqual(len(mail.outbox), 0)
        known = self.client.post("/api/auth/resend-verification/", {"email": "new@example.com"}, format="json")
        self.assertEqual(len(mail.outbox), 1)
        self.assertEqual(unknown.data, known.data)
        services.verify_email_token(self.token_from_outbox())
        mail.outbox.clear()
        self.client.post("/api/auth/resend-verification/", {"email": "new@example.com"}, format="json")
        self.assertEqual(len(mail.outbox), 0)                           # already verified

    def test_registration_is_throttled(self):
        for i in range(5):
            self.assertEqual(self.register(email=f"u{i}@example.com").status_code, 202)
        self.assertEqual(self.register(email="u6@example.com").status_code, 429)

    def test_registered_user_can_log_in_but_is_pending(self):
        self.register()
        res = self.client.post("/api/auth/login/", {"email": "NEW@example.com ", "password": PW}, format="json")
        self.assertEqual(res.status_code, 200)
        self.assertEqual(res.data["access_state"], "EMAIL_UNVERIFIED")


class LoginTests(TestCase):
    def setUp(self):
        cache.clear()

    def test_login_ignores_email_case_and_spaces(self):
        make_customer("varun@example.com", True, "APPROVED")
        res = APIClient().post("/api/auth/login/", {"email": " Varun@Example.com ", "password": PW}, format="json")
        self.assertEqual(res.status_code, 200)

    def test_login_is_throttled(self):
        client = APIClient()
        for _ in range(10):
            client.post("/api/auth/login/", {"email": "x@y.com", "password": "wrong-password"}, format="json")
        self.assertEqual(client.post("/api/auth/login/", {"email": "x@y.com", "password": "wrong-password"}, format="json").status_code, 429)

    def test_duplicate_email_different_case_blocked(self):
        make_customer("a@x.com")
        with self.assertRaises(IntegrityError), transaction.atomic():
            User.objects.create_customer("A@X.com", PW)

    def test_create_customer_forces_role(self):
        self.assertEqual(User.objects.create_customer("z@x.com", PW, role="STAFF").role, "CUSTOMER")

    def test_pending_user_me_endpoint(self):
        make_customer("p@x.com", True, "PENDING")
        client = APIClient()
        res = client.post("/api/auth/login/", {"email": "p@x.com", "password": PW}, format="json")
        self.assertEqual(res.data["access_state"], "PENDING")
        self.assertEqual(client.get("/api/auth/me/").status_code, 200)

    def test_suspension_applies_to_existing_session(self):
        user = make_customer("q@x.com", True, "APPROVED")
        client = APIClient()
        client.post("/api/auth/login/", {"email": "q@x.com", "password": PW}, format="json")
        user.customer_profile.approval_status = "SUSPENDED"
        user.customer_profile.save()
        self.assertEqual(client.get("/api/auth/me/").data["access_state"], "SUSPENDED")

class SettingsGuardTests(TestCase):
    def test_default_permission_is_approved_access(self):
        self.assertEqual(
            settings.REST_FRAMEWORK["DEFAULT_PERMISSION_CLASSES"],      # exactly one entry, and the right one
            ["accounts.permissions.HasApprovedAccess"],
        )

    def test_only_session_authentication_is_allowed(self):
        self.assertEqual(
            settings.REST_FRAMEWORK["DEFAULT_AUTHENTICATION_CLASSES"],  # no Basic authentication
            ["rest_framework.authentication.SessionAuthentication"],
        )