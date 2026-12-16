from datetime import timedelta
from decimal import Decimal

from django.test import TestCase
from django.utils import timezone

from customers.models import CustomerProfile
from inventory import services as inventory_services
from inventory.models import CustomerProduct, Product, ProductPackage, StockTransaction
from django.contrib.auth import get_user_model
from django.db.models import Sum

from . import meals
from .models import DoseLog, MealLog
from .services import DoseNotFound, DoseRuleError, ScheduleRuleError

User = get_user_model()
PW = "S0me-long-pass-123"


class MealBase(TestCase):
    def setUp(self):
        self.today = timezone.localdate()
        self.staff = User.objects.create_user("staff@example.com", PW, role="STAFF")
        user = User.objects.create_customer("c@example.com", PW, email_verified=True)
        self.profile = CustomerProfile.objects.create(user=user, phone="9999999999", approval_status="APPROVED")
        self.f1_van = self.own("Formula 1 Vanilla", "FORMULA_1", 60)
        self.f1_choc = self.own("Formula 1 Chocolate", "FORMULA_1", 60)
        self.protein = self.own("Protein", "PROTEIN", 66)
        self.mate = self.own("Shakemate", "SHAKEMATE", 36)
        self.peach = self.own("Afresh Peach", "AFRESH", 50)
        self.ginger = self.own("Afresh Ginger", "AFRESH", 50)
        self.shake = meals.create_meal_schedule(self.profile.pk, "SHAKE", "NIGHT", "21:00")
        self.afresh = meals.create_meal_schedule(self.profile.pk, "AFRESH", "MORNING", "08:00")

    def own(self, name, kind, size):
        product = Product.objects.create(name=name, brand="H", packaging_unit="tub", consumption_unit="scoop", product_type=kind)
        assignment = CustomerProduct.objects.create(customer=self.profile, product=product, assigned_by=self.staff)
        inventory_services.record_purchase(assignment.pk, Decimal(size), self.today, self.staff, package_count=1)
        return assignment

    def report(self, schedule, picks, status="CONSUMED", day=None, people=None):
        return meals.report_meal(schedule.pk, day or self.today, status, self.profile.user, "CUSTOMER", picks=picks,
                                 people_count=people, customer_profile=self.profile)

    def left(self, assignment):
        return ProductPackage.objects.get(customer_product=assignment).remaining_quantity

    def assert_ledger_matches_balances(self):
        for package in ProductPackage.objects.all():
            total = package.stock_transactions.aggregate(s=Sum("quantity"))["s"] or 0
            self.assertEqual(total, package.remaining_quantity, package.pk)

    def pick(self, assignment, amount):
        return {"customer_product": str(assignment.pk), "quantity": amount}


class ShakeTests(MealBase):
    def test_split_shake_takes_from_each_product(self):
        self.report(self.shake, [self.pick(self.f1_van, 2), self.pick(self.f1_choc, 1)])
        self.assertEqual(
            [self.left(a) for a in (self.f1_van, self.f1_choc, self.protein, self.mate)],
            [Decimal("58"), Decimal("59"), Decimal("65"), Decimal("34")],
        )
        self.assertEqual(MealLog.objects.get().status, "CONSUMED")
        self.assert_ledger_matches_balances()

    def test_one_flavour_three_scoops(self):
        self.report(self.shake, [self.pick(self.f1_van, 3)])
        self.assertEqual(self.left(self.f1_van), Decimal("57"))

    def test_missing_shakemate_is_fine(self):
        self.mate.status = "COMPLETED"
        self.mate.ended_at = timezone.now()   # the database requires a finished product to say when
        self.mate.save()
        self.report(self.shake, [self.pick(self.f1_van, 3)])
        self.assertEqual(self.left(self.protein), Decimal("65"))
        self.assertEqual(self.left(self.mate), Decimal("36"))

    def test_wrong_total_or_product_changes_nothing(self):
        for picks in ([self.pick(self.f1_van, 2)], [self.pick(self.f1_van, 4)], [self.pick(self.peach, 3)],
                      [self.pick(self.f1_van, 1.5), self.pick(self.f1_choc, 1.5)],
                      [self.pick(self.f1_van, 2), self.pick(self.f1_van, 1)]):
            with self.assertRaises(DoseRuleError):
                self.report(self.shake, picks)
        self.assertEqual(self.left(self.f1_van), Decimal("60"))
        self.assertEqual(StockTransaction.objects.filter(transaction_type="CONSUMPTION").count(), 0)

    def test_changing_the_report_gives_back_and_retakes(self):
        self.report(self.shake, [self.pick(self.f1_van, 3)])
        self.report(self.shake, [self.pick(self.f1_choc, 3)])
        self.assertEqual((self.left(self.f1_van), self.left(self.f1_choc)), (Decimal("60"), Decimal("57")))
        self.assertEqual((self.left(self.protein), self.left(self.mate)), (Decimal("65"), Decimal("34")))
        self.assert_ledger_matches_balances()

    def test_skipping_gives_everything_back(self):
        self.report(self.shake, [self.pick(self.f1_van, 3)])
        self.report(self.shake, None, status="SKIPPED")
        self.assertEqual([self.left(a) for a in (self.f1_van, self.protein, self.mate)], [Decimal(60), Decimal(66), Decimal(36)])
        self.assertEqual(MealLog.objects.get().status, "SKIPPED")
        self.assert_ledger_matches_balances()

    def test_same_report_twice_is_a_no_op(self):
        self.report(self.shake, [self.pick(self.f1_van, 3)])
        _, changed = self.report(self.shake, [self.pick(self.f1_van, 3)])
        self.assertFalse(changed)
        self.assertEqual(self.left(self.f1_van), Decimal("57"))

    def test_shared_kit_multiplies_every_line(self):
        self.report(self.shake, [self.pick(self.f1_van, 2), self.pick(self.f1_choc, 1)], people=2)
        self.assertEqual(
            [self.left(a) for a in (self.f1_van, self.f1_choc, self.protein, self.mate)],
            [Decimal("56"), Decimal("58"), Decimal("64"), Decimal("32")],
        )

    def test_shortfall_is_flagged_but_dose_accepted(self):
        low = self.own("Formula 1 Mint", "FORMULA_1", 2)
        self.report(self.shake, [self.pick(low, 3)])
        meal = MealLog.objects.get()
        self.assertEqual((meal.status, meal.shortfall_quantity), ("CONSUMED", Decimal("1")))
        self.assertEqual(self.left(low), Decimal("0"))

    def test_window_and_ownership(self):
        with self.assertRaises(DoseRuleError):
            self.report(self.shake, [self.pick(self.f1_van, 3)], day=self.today - timedelta(days=2))
        other = CustomerProfile.objects.create(
            user=User.objects.create_customer("o@example.com", PW, email_verified=True), phone="8", approval_status="APPROVED")
        with self.assertRaises(DoseNotFound):
            meals.report_meal(self.shake.pk, self.today, "SKIPPED", other.user, "CUSTOMER", customer_profile=other)


class AfreshTests(MealBase):
    def test_two_scoops_of_one_flavour(self):
        self.report(self.afresh, [self.pick(self.peach, 2)])
        self.assertEqual((self.left(self.peach), self.left(self.ginger)), (Decimal("48"), Decimal("50")))

    def test_one_scoop_of_each_of_two(self):
        self.report(self.afresh, [self.pick(self.peach, 1), self.pick(self.ginger, 1)])
        self.assertEqual((self.left(self.peach), self.left(self.ginger)), (Decimal("49"), Decimal("49")))
        self.assertEqual(DoseLog.objects.filter(meal_log__isnull=False).count(), 2)
        self.assert_ledger_matches_balances()

    def test_afresh_needs_exactly_two(self):
        with self.assertRaises(DoseRuleError):
            self.report(self.afresh, [self.pick(self.peach, 1)])


class ScheduleTests(MealBase):
    def test_overlapping_meal_schedule_refused(self):
        with self.assertRaises(ScheduleRuleError):
            meals.create_meal_schedule(self.profile.pk, "SHAKE", "NIGHT", "22:00")
        meals.create_meal_schedule(self.profile.pk, "SHAKE", "MORNING", "08:00")   # another slot is fine