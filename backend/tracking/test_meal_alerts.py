from datetime import timedelta
from decimal import Decimal

from notifications.models import Notification
from . import alerts, estimates, meals
from .models import MealSchedule
from .test_meals import MealBase


class PooledEstimateTests(MealBase):
    def test_days_left_pools_all_flavours(self):
        schedules = list(MealSchedule.objects.filter(customer=self.profile))
        group = [self.f1_van, self.f1_choc]
        for a in group:
            a.refresh_from_db()
        days, stock = estimates.meal_days_left(schedules, group, "FORMULA_1", self.today)
        self.assertEqual((stock, days), (Decimal("120"), Decimal("40.0")))      # 120 scoops at 3 a day
        days, _ = estimates.meal_days_left(schedules, [self.mate], "SHAKEMATE", self.today)
        self.assertEqual(days, Decimal("18.0"))                                  # 36 scoops at 2 a day
        days, _ = estimates.meal_days_left(schedules, [self.peach, self.ginger], "AFRESH", self.today)
        self.assertEqual(days, Decimal("50.0"))                                  # 100 scoops at 2 a day

    def test_people_sharing_shortens_it(self):
        self.mate.people_sharing = 2
        self.mate.save()
        schedules = list(MealSchedule.objects.filter(customer=self.profile))
        days, _ = estimates.meal_days_left(schedules, [self.mate], "SHAKEMATE", self.today)
        self.assertEqual(days, Decimal("9.0"))


class PooledAlertTests(MealBase):
    def drain(self, assignment, leave):
        package = assignment.packages.get()
        package.remaining_quantity = leave
        package.status = "EMPTY" if leave == 0 else "OPENED"       # the database insists status matches the amount
        package.save(update_fields=["remaining_quantity", "status"])

    def test_one_alert_for_the_type_not_one_per_flavour(self):
        self.drain(self.f1_van, Decimal("6"))
        self.drain(self.f1_choc, Decimal("6"))                 # 12 scoops at 3 a day = 4 days: at the threshold
        alerts.check_all()
        titles = list(Notification.objects.values_list("title", flat=True))
        self.assertTrue(any("Formula 1" in t for t in titles))
        self.assertEqual(Notification.objects.filter(title__contains="Formula 1").count(), 2)   # customer + staff, once
        alerts.check_all()
        self.assertEqual(Notification.objects.filter(title__contains="Formula 1").count(), 2)   # a repeat is harmless

    def test_plenty_in_the_other_flavour_means_no_alert(self):
        self.drain(self.f1_van, Decimal("3"))                  # one tub nearly empty, the other full
        alerts.check_all()
        self.assertEqual(Notification.objects.filter(title__contains="Formula 1").count(), 0)

    def test_reporting_a_shake_triggers_the_check(self):
        self.drain(self.f1_van, Decimal("14"))
        self.drain(self.f1_choc, Decimal("0"))
        self.report(self.shake, [{"customer_product": str(self.f1_van.pk), "quantity": 3}])   # leaves 11 = 3.6 days
        self.assertGreater(Notification.objects.filter(title__contains="Formula 1").count(), 0)

    def test_no_alert_without_a_schedule(self):
        MealSchedule.objects.all().update(effective_from=self.today - timedelta(days=5), effective_until=self.today - timedelta(days=1))   # ended
        self.drain(self.f1_van, Decimal("1"))
        self.drain(self.f1_choc, Decimal("1"))
        alerts.check_all()
        self.assertEqual(Notification.objects.filter(title__contains="Formula 1").count(), 0)


class CentreMealTests(MealBase):
    def test_a_centre_meal_is_left_out_of_days_left(self):
        MealSchedule.objects.all().delete()
        meals.create_meal_schedule(self.profile.pk, "SHAKE", "MORNING", "08:00", usually_at_centre=True)
        meals.create_meal_schedule(self.profile.pk, "SHAKE", "NIGHT", "21:00")
        schedules = list(MealSchedule.objects.filter(customer=self.profile))
        days, _ = estimates.meal_days_left(schedules, [self.f1_van], "FORMULA_1", self.today)
        self.assertEqual(days, Decimal("20.0"))               # 60 scoops, only the night shake (3) counts

    def test_a_centre_meal_can_still_be_reported_at_home(self):
        MealSchedule.objects.all().delete()
        morning = meals.create_meal_schedule(self.profile.pk, "SHAKE", "MORNING", "08:00", usually_at_centre=True)
        self.report(morning, [{"customer_product": str(self.f1_van.pk), "quantity": 3}])
        self.assertEqual(self.left(self.f1_van), Decimal("57"))