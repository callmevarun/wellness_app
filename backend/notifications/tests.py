import uuid

from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.test import TestCase
from rest_framework.test import APIClient

from accounts.testing import add_device, mfa_client
from tracking.test_doses import customer_client
from .models import Notification

User = get_user_model()
PW = "S0me-long-pass-123"
URL = "/api/notifications/"


def note(user, title="Hello", read=False, **extra):
    return Notification.objects.create(user=user, title=title, message="body", notification_type="GENERAL", **extra)


class InboxTests(TestCase):
    def setUp(self):
        cache.clear()
        self.staff_user = User.objects.create_user("staff@example.com", PW, role="STAFF")
        self.staff = mfa_client("staff@example.com", PW)
        self.profile, self.client_ = customer_client("c@example.com")
        self.me = self.profile.user

    def test_each_person_sees_only_their_own_newest_first(self):
        first, second = note(self.me, "first"), note(self.me, "second")
        note(self.staff_user, "staff only")
        titles = [n["title"] for n in self.client_.get(URL).json()]
        self.assertEqual(titles, ["second", "first"])
        self.assertEqual([n["title"] for n in self.staff.get(URL).json()], ["staff only"])

    def test_unread_filter_limit_and_count(self):
        for i in range(5):
            note(self.me, f"n{i}")
        first = Notification.objects.filter(user=self.me).last()
        self.client_.post(f"{URL}{first.pk}/read/")
        self.assertEqual(len(self.client_.get(URL + "?unread=true").json()), 4)
        self.assertEqual(len(self.client_.get(URL + "?limit=2").json()), 2)
        self.assertEqual(len(self.client_.get(URL + "?limit=abc").json()), 5)       # nonsense falls back to the default
        self.assertEqual(self.client_.get(URL + "unread-count/").json(), {"unread": 4})

    def test_marking_read_sets_the_time_once_and_is_repeatable(self):
        n = note(self.me)
        first = self.client_.post(f"{URL}{n.pk}/read/").json()
        self.assertTrue(first["is_read"])
        again = self.client_.post(f"{URL}{n.pk}/read/").json()
        self.assertEqual(again["read_at"], first["read_at"])

    def test_cannot_read_someone_elses_or_a_missing_notification(self):
        theirs = note(self.staff_user)
        self.assertEqual(self.client_.post(f"{URL}{theirs.pk}/read/").status_code, 404)
        self.assertEqual(self.client_.post(f"{URL}{uuid.uuid4()}/read/").status_code, 404)
        theirs.refresh_from_db()
        self.assertFalse(theirs.is_read)

    def test_read_all_only_touches_my_own(self):
        note(self.me), note(self.me)
        other = note(self.staff_user)
        self.assertEqual(self.client_.post(URL + "read-all/").json(), {"marked": 2})
        self.assertEqual(self.client_.get(URL + "unread-count/").json(), {"unread": 0})
        other.refresh_from_db()
        self.assertFalse(other.is_read)
        self.assertEqual(self.client_.post(URL + "read-all/").json(), {"marked": 0})

    def test_the_payload_shape(self):
        note(self.me, related_object_type="CUSTOMER_PRODUCT", related_object_id=uuid.uuid4())
        row = self.client_.get(URL).json()[0]
        self.assertEqual(set(row), {"id", "title", "message", "notification_type", "related_object_type",
                                    "related_object_id", "customer_id", "is_read", "read_at", "created_at"})
        self.assertEqual(row["related_object_type"], "CUSTOMER_PRODUCT")


class AccessTests(TestCase):
    def setUp(self):
        cache.clear()

    def test_customers_who_are_pending_rejected_or_suspended_can_read_their_decision(self):
        for status in ("PENDING", "REJECTED", "SUSPENDED", "APPROVED"):
            profile, client = customer_client(f"{status.lower()}@example.com", status)
            note(profile.user, f"about {status}")
            rows = client.get(URL)
            self.assertEqual((status, rows.status_code), (status, 200))
            self.assertEqual(rows.json()[0]["title"], f"about {status}")

    def test_unverified_customers_are_refused(self):
        user = User.objects.create_customer("u@example.com", PW, email_verified=False)
        client = APIClient()
        client.force_login(user)
        self.assertEqual(client.get(URL).status_code, 403)

    def test_staff_need_the_phone_code(self):
        user = User.objects.create_user("s@example.com", PW, role="STAFF")
        add_device(user)
        client = APIClient()
        client.post("/api/auth/login/", {"email": "s@example.com", "password": PW}, format="json")
        self.assertEqual(client.get(URL).status_code, 403)

    def test_technical_admins_and_anonymous_visitors_are_refused(self):
        User.objects.create_superuser("admin@example.com", PW)
        self.assertEqual(mfa_client("admin@example.com", PW).get(URL).status_code, 403)
        for url in (URL, URL + "unread-count/"):
            self.assertIn(APIClient().get(url).status_code, (401, 403))
        self.assertIn(APIClient().post(URL + "read-all/").status_code, (401, 403))