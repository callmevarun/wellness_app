import re
from io import StringIO
from unittest import mock

from django.conf import settings
from django.contrib.auth import get_user_model
from django.core import mail, signing
from django.core.management import call_command
from django.core.management.base import CommandError
from django.core.cache import cache
from django.db import IntegrityError, transaction
from django.test import TestCase, override_settings
from rest_framework.test import APIClient

from customers.models import CustomerProfile, CustomerStatusHistory
from . import services
from .access import AccessState, get_access_state
from .testing import add_device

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

    def test_staff_and_admin_need_mfa(self):
        staff = User.objects.create_user("s@x.com", PW, role="STAFF")
        admin = User.objects.create_superuser("t@x.com", PW)
        self.assertEqual(get_access_state(staff), AccessState.MFA_NOT_SET_UP)
        self.assertEqual(get_access_state(admin), AccessState.MFA_NOT_SET_UP)
        add_device(staff)
        add_device(admin)
        self.assertEqual(get_access_state(staff), AccessState.MFA_REQUIRED)   # a device exists, but this session has not passed the code step
        self.assertEqual(get_access_state(admin), AccessState.MFA_REQUIRED)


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


class LogoutAndCsrfTests(TestCase):
    def setUp(self):
        cache.clear()

    def test_logout_ends_the_session(self):
        make_customer("a@x.com", True, "APPROVED")
        client = APIClient()
        client.post("/api/auth/login/", {"email": "a@x.com", "password": PW}, format="json")
        self.assertEqual(client.get("/api/auth/me/").status_code, 200)
        self.assertEqual(client.post("/api/auth/logout/").status_code, 200)
        self.assertIn(client.get("/api/auth/me/").status_code, (401, 403))

    def test_pending_customer_can_log_out(self):
        make_customer("p@x.com", True, "PENDING")
        client = APIClient()
        client.post("/api/auth/login/", {"email": "p@x.com", "password": PW}, format="json")
        self.assertEqual(client.post("/api/auth/logout/").status_code, 200)

    def test_logout_requires_login(self):
        self.assertIn(APIClient().post("/api/auth/logout/").status_code, (401, 403))

    def test_csrf_endpoint_sets_cookie(self):
        client = APIClient()
        self.assertEqual(client.get("/api/auth/csrf/").status_code, 200)
        self.assertIn("csrftoken", client.cookies)

    def test_logout_enforces_csrf_for_logged_in_users(self):
        make_customer("c@x.com", True, "APPROVED")
        client = APIClient(enforce_csrf_checks=True)
        client.get("/api/auth/csrf/")                                                # login now needs a token too
        client.post("/api/auth/login/", {"email": "c@x.com", "password": PW}, format="json",
                    HTTP_X_CSRFTOKEN=client.cookies["csrftoken"].value)
        self.assertEqual(client.post("/api/auth/logout/").status_code, 403)          # no token: refused
        client.get("/api/auth/csrf/")                                                # fetch a fresh token after login
        token = client.cookies["csrftoken"].value
        self.assertEqual(client.post("/api/auth/logout/", HTTP_X_CSRFTOKEN=token).status_code, 200)


class CreateStaffCommandTests(TestCase):
    def run_command(self, *passwords, **options):
        options.setdefault("email", "mom@example.com")
        with mock.patch("getpass.getpass", side_effect=list(passwords)):
            call_command("create_staff", stdout=StringIO(), **options)

    def test_creates_staff_who_can_log_in(self):
        cache.clear()
        self.run_command(PW, PW)
        user = User.objects.get(email="mom@example.com")
        self.assertEqual((user.role, user.is_staff, user.is_superuser, user.email_verified), ("STAFF", False, False, True))
        res = APIClient().post("/api/auth/login/", {"email": "mom@example.com", "password": PW}, format="json")
        self.assertEqual(res.data["access_state"], "MFA_NOT_SET_UP")        # cannot get in until a phone is enrolled

    def test_weak_password_refused(self):
        for bad in ["short", "12345678", "password"]:
            with self.assertRaises(CommandError):
                self.run_command(bad, bad)
        self.assertEqual(User.objects.count(), 0)

    def test_mismatched_passwords_refused(self):
        with self.assertRaises(CommandError):
            self.run_command(PW, PW + "x")
        self.assertEqual(User.objects.count(), 0)

    def test_second_staff_needs_the_flag(self):
        self.run_command(PW, PW)
        with self.assertRaises(CommandError):
            self.run_command(PW, PW, email="dad@example.com")
        self.assertEqual(User.objects.filter(role="STAFF").count(), 1)
        self.run_command(PW, PW, email="dad@example.com", allow_additional=True)
        self.assertEqual(User.objects.filter(role="STAFF").count(), 2)

    def test_duplicate_and_invalid_email_refused(self):
        make_customer("taken@example.com")
        with self.assertRaises(CommandError):
            self.run_command(PW, PW, email="TAKEN@example.com")
        with self.assertRaises(CommandError):
            self.run_command(PW, PW, email="not-an-email")


class PasswordResetTests(TestCase):
    NEW_PW = "Brand-new-pass-456"

    def setUp(self):
        cache.clear()
        self.client = APIClient()

    def ask(self, email):
        return self.client.post("/api/auth/password-reset/", {"email": email}, format="json")

    def link_parts(self):
        body = mail.outbox[-1].body
        return re.search(r"uid=([^&\s]+)&token=(\S+)", body).groups()

    def confirm(self, uid, token, password=None):
        return self.client.post(
            "/api/auth/password-reset/confirm/",
            {"uid": uid, "token": token, "password": password or self.NEW_PW},
            format="json",
        )

    def login(self, email, password):
        return APIClient().post("/api/auth/login/", {"email": email, "password": password}, format="json")

    def test_reset_works_for_customer_staff_and_tech_admin(self):
        make_customer("cust@example.com", True, "APPROVED")
        User.objects.create_user("staff@example.com", PW, role="STAFF")
        User.objects.create_superuser("admin@example.com", PW)
        for email in ["cust@example.com", "staff@example.com", "admin@example.com"]:
            cache.clear()
            mail.outbox.clear()
            self.ask(email)
            self.assertEqual(len(mail.outbox), 1, email)
            uid, token = self.link_parts()
            self.assertEqual(self.confirm(uid, token).status_code, 200, email)
            self.assertEqual(self.login(email, self.NEW_PW).status_code, 200, email)
            self.assertEqual(self.login(email, PW).status_code, 401, email)
        self.assertEqual(User.objects.get(email="staff@example.com").role, "STAFF")           # roles untouched
        self.assertEqual(User.objects.get(email="admin@example.com").role, "TECH_ADMIN")

    def test_same_answer_for_unknown_email_and_no_email_sent(self):
        make_customer("known@example.com", True, "APPROVED")
        known = self.ask("known@example.com")
        mail.outbox.clear()
        unknown = self.ask("nobody@example.com")
        self.assertEqual((known.status_code, known.data), (unknown.status_code, unknown.data))
        self.assertEqual(len(mail.outbox), 0)

    def test_inactive_account_gets_no_email(self):
        user = make_customer("off@example.com", True, "APPROVED")
        User.objects.filter(pk=user.pk).update(is_active=False)
        self.ask("off@example.com")
        self.assertEqual(len(mail.outbox), 0)

    def test_link_works_only_once(self):
        make_customer("once@example.com", True, "APPROVED")
        self.ask("once@example.com")
        uid, token = self.link_parts()
        self.assertEqual(self.confirm(uid, token).status_code, 200)
        self.assertEqual(self.confirm(uid, token, "Another-pass-789").status_code, 400)

    def test_weak_password_rejected_but_link_stays_valid(self):
        make_customer("weak@example.com", True, "APPROVED")
        self.ask("weak@example.com")
        uid, token = self.link_parts()
        self.assertEqual(self.confirm(uid, token, "12345678").status_code, 400)
        self.assertEqual(self.confirm(uid, token).status_code, 200)

    def test_new_password_must_differ_from_old(self):
        make_customer("same@example.com", True, "APPROVED")
        self.ask("same@example.com")
        uid, token = self.link_parts()
        self.assertEqual(self.confirm(uid, token, PW).status_code, 400)

    def test_expired_link_rejected(self):
        make_customer("late@example.com", True, "APPROVED")
        self.ask("late@example.com")
        uid, token = self.link_parts()
        with override_settings(PASSWORD_RESET_TIMEOUT=-1):
            self.assertEqual(self.confirm(uid, token).status_code, 400)

    def test_tampered_or_mismatched_links_rejected(self):
        a = make_customer("a@example.com", True, "APPROVED")
        make_customer("b@example.com", True, "APPROVED")
        self.ask("a@example.com")
        uid_a, token_a = self.link_parts()
        self.ask("b@example.com")
        uid_b, token_b = self.link_parts()
        self.assertEqual(self.confirm(uid_a, token_a + "x").status_code, 400)       # altered token
        self.assertEqual(self.confirm(uid_a, token_b).status_code, 400)             # b's token on a's account
        self.assertEqual(self.confirm("garbage", token_a).status_code, 400)         # nonsense uid
        self.assertEqual(self.login("a@example.com", PW).status_code, 200)          # a is untouched

    def test_reset_signs_out_existing_sessions(self):
        make_customer("sess@example.com", True, "APPROVED")
        thief = APIClient()
        thief.post("/api/auth/login/", {"email": "sess@example.com", "password": PW}, format="json")
        self.assertEqual(thief.get("/api/auth/me/").status_code, 200)
        self.ask("sess@example.com")
        uid, token = self.link_parts()
        self.confirm(uid, token)
        self.assertIn(thief.get("/api/auth/me/").status_code, (401, 403))

    def test_confirmation_email_sent_and_state_unchanged(self):
        user = make_customer("pend@example.com", True, "PENDING")
        self.ask("pend@example.com")
        uid, token = self.link_parts()
        self.confirm(uid, token)
        self.assertEqual(mail.outbox[-1].subject, "Your password was changed")
        user.refresh_from_db()
        user.customer_profile.refresh_from_db()
        self.assertEqual(user.customer_profile.approval_status, "PENDING")          # a reset approves nobody
        self.assertTrue(user.email_verified)

    def test_per_address_limit_and_per_ip_throttle(self):
        make_customer("spam@example.com", True, "APPROVED")
        for _ in range(5):
            self.assertEqual(self.ask("spam@example.com").status_code, 202)
        self.assertEqual(len(mail.outbox), 3)                                       # only 3 emails ever sent
        self.assertEqual(self.ask("spam@example.com").status_code, 429)             # the 6th request from this IP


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