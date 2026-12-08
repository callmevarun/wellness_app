import re

from django.contrib.auth import get_user_model
from django.core import mail
from django.core.cache import cache
from django.test import TestCase
from rest_framework.test import APIClient

from notifications.models import Notification
from accounts import services as account_services
from .models import CustomerProfile

User = get_user_model()
PW = "S0me-long-pass-123"
URL = "/api/customers/me/"


def make_staff(email="staff@example.com"):
    return User.objects.create_user(email, PW, role="STAFF")


def registered_client(email="cust@example.com", verified=True):
    """A customer who registered the normal way and is logged in."""
    user = account_services.register_customer(email, PW)
    if verified:
        account_services.verify_email_token(account_services.make_verification_token(user))
    client = APIClient()
    client.post("/api/auth/login/", {"email": email, "password": PW}, format="json")
    return user, client


FULL = {"first_name": "Asha", "last_name": "Kumar", "phone": "+91 98765 43210"}


class MyDetailsTests(TestCase):
    def setUp(self):
        cache.clear()
        self.staff = make_staff()

    def test_anonymous_refused(self):
        self.assertIn(APIClient().get(URL).status_code, (401, 403))

    def test_pending_customer_can_read_and_update(self):
        user, client = registered_client()
        self.assertEqual(client.get(URL).data["details_complete"], False)
        res = client.patch(URL, FULL, format="json")
        self.assertEqual(res.status_code, 200)
        self.assertEqual(res.data["phone"], "+919876543210")          # spaces removed
        self.assertTrue(res.data["details_complete"])

    def test_cannot_change_protected_fields(self):
        user, client = registered_client()
        client.patch(URL, {**FULL, "approval_status": "APPROVED", "role": "STAFF",
                           "email": "evil@example.com", "coaching_mode": "ONLINE"}, format="json")
        user.refresh_from_db()
        user.customer_profile.refresh_from_db()
        self.assertEqual(user.email, "cust@example.com")
        self.assertEqual(user.role, "CUSTOMER")
        self.assertEqual(user.customer_profile.approval_status, "PENDING")
        self.assertEqual(user.customer_profile.coaching_mode, "OFFLINE")

    def test_invalid_phone_rejected(self):
        user, client = registered_client()
        for bad in ["abc", "123", "12345678901234567890"]:
            self.assertEqual(client.patch(URL, {"phone": bad}, format="json").status_code, 400, bad)

    def test_blank_name_rejected(self):
        user, client = registered_client()
        self.assertEqual(client.patch(URL, {"first_name": "   "}, format="json").status_code, 400)

    def test_staff_cannot_use_customer_endpoint(self):
        client = APIClient()
        client.post("/api/auth/login/", {"email": "staff@example.com", "password": PW}, format="json")
        self.assertEqual(client.get(URL).status_code, 403)

    def test_rejected_and_suspended_customers_refused(self):
        for status in ("REJECTED", "SUSPENDED"):
            user, client = registered_client(f"{status.lower()}@example.com")
            CustomerProfile.objects.filter(user=user).update(approval_status=status)
            self.assertEqual(client.get(URL).status_code, 403, status)

    def test_two_customers_never_see_each_other(self):
        _, client_a = registered_client("a@example.com")
        _, client_b = registered_client("b@example.com")
        client_a.patch(URL, FULL, format="json")
        self.assertEqual(client_b.get(URL).data["first_name"], "")


class StaffAlertTests(TestCase):
    def setUp(self):
        cache.clear()
        self.staff = make_staff()

    def alerts(self):
        return Notification.objects.filter(notification_type="CUSTOMER_REGISTRATION")

    def test_registration_alone_sends_no_alert(self):
        registered_client()
        self.assertEqual(self.alerts().count(), 0)

    def test_partial_details_send_no_alert(self):
        _, client = registered_client()
        client.patch(URL, {"first_name": "Asha", "last_name": "Kumar"}, format="json")
        self.assertEqual(self.alerts().count(), 0)

    def test_complete_details_alert_staff_once(self):
        _, client = registered_client()
        client.patch(URL, FULL, format="json")
        self.assertEqual(self.alerts().count(), 1)
        alert = self.alerts().get()
        self.assertEqual(alert.user, self.staff)
        self.assertIn("Asha Kumar", alert.message)
        client.patch(URL, {"first_name": "Asha"}, format="json")      # edit again
        self.assertEqual(self.alerts().count(), 1)                    # still one

    def test_every_staff_account_gets_one(self):
        make_staff("second@example.com")
        _, client = registered_client()
        client.patch(URL, FULL, format="json")
        self.assertEqual(self.alerts().count(), 2)

    def test_unverified_email_waits_then_verification_triggers_alert(self):
        user, client = registered_client(verified=False)
        client.patch(URL, FULL, format="json")
        self.assertEqual(self.alerts().count(), 0)                    # details done, email not verified
        token = re.search(r"token=(\S+)", mail.outbox[0].body).group(1)
        account_services.verify_email_token(token)
        self.assertEqual(self.alerts().count(), 1)

    def test_no_alert_if_customer_is_no_longer_pending(self):
        user, client = registered_client()
        CustomerProfile.objects.filter(user=user).update(approval_status="APPROVED")
        client.patch(URL, FULL, format="json")
        self.assertEqual(self.alerts().count(), 0)

    def test_inactive_staff_not_alerted(self):
        User.objects.filter(pk=self.staff.pk).update(is_active=False)
        _, client = registered_client()
        client.patch(URL, FULL, format="json")
        self.assertEqual(self.alerts().count(), 0)
class StaffDecisionTests(TestCase):
    def setUp(self):
        cache.clear()
        self.staff_user = make_staff()
        self.staff = APIClient()
        self.staff.post("/api/auth/login/", {"email": "staff@example.com", "password": PW}, format="json")

    def ready_customer(self, email="ready@example.com"):
        user, client = registered_client(email)
        client.patch(URL, FULL, format="json")
        return user, client

    def set_status(self, user, status, reason="", client=None):
        return (client or self.staff).post(
            f"/api/customers/{user.customer_profile.pk}/status/", {"status": status, "reason": reason}, format="json"
        )

    def test_approve_full_effect(self):
        user, _ = self.ready_customer()
        self.assertEqual(Notification.objects.filter(user=self.staff_user, is_read=False).count(), 1)
        res = self.set_status(user, "APPROVED")
        self.assertEqual(res.status_code, 200)
        user.customer_profile.refresh_from_db()
        self.assertEqual(user.customer_profile.approval_status, "APPROVED")
        row = user.customer_profile.status_history.order_by("-changed_at").first()
        self.assertEqual((row.old_status, row.new_status, row.source, row.changed_by), ("PENDING", "APPROVED", "STAFF", self.staff_user))
        self.assertEqual(Notification.objects.filter(user=user, notification_type="CUSTOMER_STATUS").count(), 1)
        self.assertEqual(Notification.objects.filter(user=self.staff_user, is_read=False).count(), 0)   # staff alert cleared
        from accounts.access import get_access_state
        user.refresh_from_db()
        self.assertEqual(get_access_state(user).value, "OK")

    def test_cannot_approve_unverified_or_incomplete(self):
        unverified, client = registered_client("unv@example.com", verified=False)
        client.patch(URL, FULL, format="json")
        self.assertEqual(self.set_status(unverified, "APPROVED").status_code, 409)
        incomplete, _ = registered_client("inc@example.com")
        self.assertEqual(self.set_status(incomplete, "APPROVED").status_code, 409)
        for user in (unverified, incomplete):
            user.customer_profile.refresh_from_db()
            self.assertEqual(user.customer_profile.approval_status, "PENDING")
            self.assertEqual(user.customer_profile.status_history.count(), 1)      # only the registration row

    def test_approving_twice_is_refused_and_writes_nothing(self):
        user, _ = self.ready_customer()
        self.set_status(user, "APPROVED")
        self.assertEqual(self.set_status(user, "APPROVED").status_code, 409)
        self.assertEqual(user.customer_profile.status_history.count(), 2)
        self.assertEqual(Notification.objects.filter(user=user, notification_type="CUSTOMER_STATUS").count(), 1)

    def test_reject_needs_reason_and_keeps_it_private(self):
        user, _ = self.ready_customer()
        self.assertEqual(self.set_status(user, "REJECTED").status_code, 400)
        self.assertEqual(self.set_status(user, "REJECTED", "   ").status_code, 400)
        res = self.set_status(user, "REJECTED", "Not a client of ours")
        self.assertEqual(res.status_code, 200)
        note = Notification.objects.get(user=user, notification_type="CUSTOMER_STATUS")
        self.assertNotIn("Not a client", note.message)                             # the customer never sees the reason
        newest = user.customer_profile.status_history.order_by("-changed_at").first()   # newest row, explicitly
        self.assertEqual(newest.reason, "Not a client of ours")
    def test_suspend_and_reinstate(self):
        user, _ = self.ready_customer()
        self.assertEqual(self.set_status(user, "SUSPENDED", "x").status_code, 409)   # cannot suspend a pending customer
        self.set_status(user, "APPROVED")
        self.assertEqual(self.set_status(user, "SUSPENDED", "Unpaid").status_code, 200)
        user.customer_profile.refresh_from_db()
        self.assertEqual(user.customer_profile.approval_status, "SUSPENDED")
        self.assertEqual(self.set_status(user, "APPROVED").status_code, 200)

    def test_rejected_customer_can_be_approved_later(self):
        user, _ = self.ready_customer()
        self.set_status(user, "REJECTED", "Not now")
        self.assertEqual(self.set_status(user, "APPROVED").status_code, 200)

    def test_nobody_can_be_moved_back_to_pending(self):
        user, _ = self.ready_customer()
        self.assertEqual(self.set_status(user, "PENDING").status_code, 400)
        self.assertEqual(self.set_status(user, "NONSENSE").status_code, 400)

    def test_customers_cannot_decide_anything(self):
        user, client = self.ready_customer()
        other, _ = self.ready_customer("other@example.com")
        self.assertEqual(self.set_status(user, "APPROVED", client=client).status_code, 403)     # not even their own
        self.assertEqual(self.set_status(other, "APPROVED", client=client).status_code, 403)
        self.assertEqual(client.get("/api/customers/").status_code, 403)
        self.assertEqual(client.get(f"/api/customers/{other.customer_profile.pk}/").status_code, 403)

    def test_technical_admin_cannot_decide(self):
        User.objects.create_superuser("admin@example.com", PW)
        admin = APIClient()
        admin.post("/api/auth/login/", {"email": "admin@example.com", "password": PW}, format="json")
        user, _ = self.ready_customer()
        self.assertEqual(self.set_status(user, "APPROVED", client=admin).status_code, 403)
        self.assertEqual(admin.get("/api/customers/").status_code, 403)

    def test_anonymous_refused(self):
        user, _ = self.ready_customer()
        self.assertIn(self.set_status(user, "APPROVED", client=APIClient()).status_code, (401, 403))

    def test_list_filter_and_detail(self):
        ready, _ = self.ready_customer()
        registered_client("waiting@example.com")
        self.set_status(ready, "APPROVED")
        pending = self.staff.get("/api/customers/?status=PENDING").data
        self.assertEqual([row["email"] for row in pending], ["waiting@example.com"])
        self.assertEqual(self.staff.get("/api/customers/?status=BOGUS").status_code, 400)
        self.assertEqual(len(self.staff.get("/api/customers/").data), 2)
        detail = self.staff.get(f"/api/customers/{ready.customer_profile.pk}/").data
        self.assertEqual([row["new_status"] for row in detail["status_history"]], ["APPROVED", "PENDING"])
        self.assertNotIn("password", str(detail))

    def test_unknown_customer_is_404(self):
        import uuid
        self.assertEqual(self.staff.get(f"/api/customers/{uuid.uuid4()}/").status_code, 404)
        self.assertEqual(self.staff.post(f"/api/customers/{uuid.uuid4()}/status/", {"status": "APPROVED"}, format="json").status_code, 404)