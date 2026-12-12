from datetime import timedelta
from decimal import Decimal
from io import StringIO

from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.utils import timezone

from inventory import services as inventory_services
from notifications.models import Notification
from .models import ConsumptionSchedule
from .test_doses import DoseBase

User = get_user_model()


class AlertBase(DoseBase):
    """DoseBase: one customer, one product, a schedule of 2 scoops a day, one staff user. Threshold is 4 days."""

    def alerts(self, **filters):
        return Notification.objects.filter(notification_type="LOW_STOCK", **filters)

    def sweep(self):
        return call_command("check_low_stock", stdout=StringIO())


class WhenAnAlertIsDue(AlertBase):
    def test_low_stock_alerts_both_the_customer_and_staff(self):
        self.stock(units=8, count=1)                       # 8 scoops / 2 a day = exactly 4.0 days
        self.assertEqual(self.alerts().count(), 2)         # created at purchase time already
        customer_alert = self.alerts(user=self.profile.user).get()
        staff_alert = self.alerts(user=self.staff_user).get()
        self.assertEqual(customer_alert.related_object_type, "CUSTOMER_PRODUCT")
        self.assertEqual(customer_alert.related_object_id, self.assignment.pk)
        self.assertIn("about 4 days", customer_alert.message)
        self.assertIn("Mix", customer_alert.title)
        self.assertIn("about 4 days", staff_alert.message)

    def test_plenty_of_stock_gives_no_alert(self):
        self.stock(units=9, count=1)                       # 4.5 days: above the threshold
        self.sweep()
        self.assertEqual(self.alerts().count(), 0)

    def test_the_command_finds_what_was_missed_and_reports_the_count(self):
        self.stock(units=20, count=1)
        self.assignment.people_sharing = 3                 # 6 a day now: 3.3 days, but nothing re-checked it yet
        self.assignment.save()
        self.assertEqual(self.alerts().count(), 0)
        out = StringIO()
        call_command("check_low_stock", stdout=out)
        self.assertIn("Created 2 low-stock notification(s).", out.getvalue())

    def test_running_again_creates_no_duplicates(self):
        self.stock(units=8, count=1)
        self.sweep()
        self.sweep()
        self.assertEqual(self.alerts().count(), 2)

    def test_a_dose_that_pushes_stock_over_the_line_alerts_immediately(self):
        self.stock(units=10, count=1)                      # 5.0 days
        self.assertEqual(self.alerts().count(), 0)
        self.report()                                      # takes 2: 8 left = 4.0 days
        self.assertEqual(self.alerts().count(), 2)

    def test_running_out_says_so(self):
        self.stock(units=2, count=1)
        self.report()                                      # nothing left
        names = self.alerts(user=self.profile.user)
        self.assertEqual(names.count(), 1)                 # created at purchase (1 day); the same cycle is not repeated
        self.assertEqual(self.alerts(user=self.staff_user).count(), 1)

    def test_out_of_stock_wording(self):
        from tracking import alerts
        self.stock(units=60, count=1)
        from inventory.models import ProductPackage
        ProductPackage.objects.update(remaining_quantity=0, status="EMPTY")
        self.assertEqual(alerts.check_customer_product(self.assignment.pk), 2)
        self.assertIn("has run out", self.alerts(user=self.profile.user).get().title)
        self.assertIn("has run out", self.alerts(user=self.staff_user).get().message)

    def test_sharing_counts_towards_the_estimate(self):
        self.assignment.people_sharing = 2
        self.assignment.save()
        self.stock(units=16, count=1)                      # 4 a day: 4.0 days
        self.assertEqual(self.alerts().count(), 2)

    def test_every_active_staff_user_is_told_but_not_inactive_ones(self):
        second = User.objects.create_user("staff2@example.com", "S0me-long-pass-123", role="STAFF")
        gone = User.objects.create_user("gone@example.com", "S0me-long-pass-123", role="STAFF")
        gone.is_active = False
        gone.save()
        self.stock(units=8, count=1)
        self.assertEqual(self.alerts(user=second).count(), 1)
        self.assertEqual(self.alerts(user=gone).count(), 0)
        self.assertEqual(self.alerts().count(), 3)         # customer + two active staff

    def test_staff_see_the_customers_name(self):
        self.profile.user.first_name, self.profile.user.last_name = "Asha", "Rao"
        self.profile.user.save()
        self.stock(units=8, count=1)
        self.assertIn("Asha Rao", self.alerts(user=self.staff_user).get().title)


class WhenNoAlertIsDue(AlertBase):
    def test_new_cycle_after_a_new_package_but_not_before(self):
        self.stock(units=4, count=1)                       # 2 days: alert
        self.assertEqual(self.alerts().count(), 2)
        inventory_services.record_purchase(self.assignment.pk, Decimal("2"), self.today, self.staff_user)
        self.assertEqual(self.alerts().count(), 4)         # 6 scoops = 3 days, still low; the newest package changed, so a fresh alert
        inventory_services.record_purchase(self.assignment.pk, Decimal("60"), self.today, self.staff_user)
        self.assertEqual(self.alerts().count(), 4)         # plenty now: nothing new

    def test_nothing_for_a_paused_product(self):
        self.stock(units=60, count=1)
        self.assignment.status = "PAUSED"
        self.assignment.save()
        from inventory.models import ProductPackage
        ProductPackage.objects.update(remaining_quantity=1, status="OPENED")   # a used package: the rule allows this state
        self.sweep()
        self.assertEqual(self.alerts().count(), 0)

    def test_nothing_for_a_customer_who_is_not_approved(self):
        self.stock(units=60, count=1)
        from inventory.models import ProductPackage
        ProductPackage.objects.update(remaining_quantity=1, status="OPENED")   # a used package: the rule allows this state
        self.profile.approval_status = "SUSPENDED"
        self.profile.save()
        self.sweep()
        self.assertEqual(self.alerts().count(), 0)

    def test_nothing_if_never_bought_or_nothing_scheduled(self):
        self.sweep()                                       # no packages at all
        self.assertEqual(self.alerts().count(), 0)
        self.stock(units=1, count=1)
        Notification.objects.all().delete()
        ConsumptionSchedule.objects.all().update(effective_until=self.today - timedelta(days=1))
        self.sweep()                                       # no running schedule: no estimate, so no alert
        self.assertEqual(self.alerts().count(), 0)

    def test_an_unchanged_repeat_report_does_not_recheck(self):
        self.stock(units=10, count=1)
        self.report()                                      # alerts created (4.0 days)
        Notification.objects.all().delete()
        self.report()                                      # same status again: nothing changed
        self.assertEqual(self.alerts().count(), 0)