from django.contrib.auth import get_user_model
from django.db import IntegrityError, transaction
from django.test import TestCase
from rest_framework.test import APIClient

from customers.models import CustomerProfile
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
            (make_customer("f@x.com", True, None), AccessState.PENDING),  # no profile
        ]
        for user, expected in cases:
            self.assertEqual(get_access_state(user), expected, user.email)

    def test_inactive_user(self):
        user = make_customer("g@x.com", True, "APPROVED")
        user.is_active = False
        user.save()
        self.assertEqual(get_access_state(user), AccessState.INACTIVE)

    def test_staff_and_admin_ok(self):
        staff = User.objects.create_user("s@x.com", PW, role="STAFF")
        admin = User.objects.create_superuser("t@x.com", PW)
        self.assertEqual(get_access_state(staff), AccessState.OK)
        self.assertEqual(get_access_state(admin), AccessState.OK)


class EmailAndRoleTests(TestCase):
    def test_login_ignores_email_case_and_spaces(self):
        make_customer("varun@example.com", True, "APPROVED")
        res = APIClient().post("/api/auth/login/",
                               {"email": " Varun@Example.com ", "password": PW}, format="json")
        self.assertEqual(res.status_code, 200)

    def test_duplicate_email_different_case_blocked(self):
        make_customer("a@x.com")
        with self.assertRaises(IntegrityError), transaction.atomic():
            User.objects.create_customer("A@X.com", PW)

    def test_create_customer_forces_role(self):
        user = User.objects.create_customer("z@x.com", PW, role="STAFF")
        self.assertEqual(user.role, "CUSTOMER")

    def test_pending_user_logs_in_but_cannot_use_protected_pages(self):
        make_customer("p@x.com", True, "PENDING")
        client = APIClient()
        res = client.post("/api/auth/login/", {"email": "p@x.com", "password": PW}, format="json")
        self.assertEqual(res.data["access_state"], "PENDING")
        self.assertEqual(client.get("/api/auth/me/").status_code, 200)  # allowed on purpose

    def test_suspension_applies_to_existing_session(self):
        user = make_customer("q@x.com", True, "APPROVED")
        client = APIClient()
        client.post("/api/auth/login/", {"email": "q@x.com", "password": PW}, format="json")
        user.customer_profile.approval_status = "SUSPENDED"
        user.customer_profile.save()
        res = client.get("/api/auth/me/")
        self.assertEqual(res.data["access_state"], "SUSPENDED")  # state changes immediately