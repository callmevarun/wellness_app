from datetime import timedelta
from decimal import Decimal

from .models import DoseLog, DoseLogHistory
from inventory.models import ProductPackage, StockTransaction
from .test_doses import DoseBase, MY


class SharedDoseTests(DoseBase):
    """The schedule says 2 scoops per person; these tests share the kit between people."""

    def share(self, people):
        self.assignment.people_sharing = people
        self.assignment.save()

    def report_with(self, people_count=None, day=None, status="CONSUMED", client=None):
        body = {"schedule_id": str(self.schedule.pk), "consumption_date": str(day or self.today), "status": status}
        if people_count is not None:
            body["people_count"] = people_count
        return (client or self.client_).post(MY, body, format="json")

    def test_default_sharing_multiplies_the_dose_but_not_the_stock(self):
        self.stock(units=10, count=1)                    # one physical tub of 10 scoops
        self.share(2)
        self.assertEqual(self.report_with().status_code, 200)
        dose = DoseLog.objects.get()
        self.assertEqual((dose.people_count, dose.quantity), (2, Decimal("4.00")))      # 2 scoops x 2 people
        self.assertEqual(self.remaining(), [Decimal("6.00")])                           # 10 - 4
        self.assertEqual(ProductPackage.objects.count(), 1)                             # still one tub: stock is physical
        self.assert_ledger_matches_balances()

    def test_customer_can_override_the_default_for_one_report(self):
        self.stock(units=10, count=1)
        self.share(3)
        self.report_with(people_count=1)                 # only she took it today
        self.assertEqual(self.remaining(), [Decimal("8.00")])
        self.assertEqual(DoseLog.objects.get().people_count, 1)

    def test_people_count_must_be_between_1_and_10(self):
        for bad in (0, -1, 11, "x"):
            self.assertEqual(self.report_with(people_count=bad).status_code, 400, bad)
        self.assertEqual(DoseLog.objects.count(), 0)

    def test_changing_the_head_count_redoes_the_deduction(self):
        self.stock(units=10, count=1)
        self.report_with(people_count=2)                 # 4 scoops
        res = self.report_with(people_count=1)           # it was only one person after all
        self.assertEqual((res.status_code, res.json()["changed"]), (200, True))
        self.assertEqual(self.remaining(), [Decimal("8.00")])
        self.assertEqual(StockTransaction.objects.filter(transaction_type="REVERSAL").count(), 1)
        history = DoseLogHistory.objects.order_by("changed_at")
        self.assertEqual([h.action for h in history], ["REPORT", "CORRECT"])
        self.assertIn("from 2 to 1", history[1].reason)
        self.assert_ledger_matches_balances()

    def test_repeating_with_the_same_count_or_no_count_changes_nothing(self):
        self.stock(units=10, count=1)
        self.share(2)
        self.report_with()
        self.share(3)                                    # the default changes later...
        self.assertFalse(self.report_with().json()["changed"])                 # ...a repeat with no count keeps the old one
        self.assertFalse(self.report_with(people_count=2).json()["changed"])
        self.assertEqual(DoseLog.objects.get().people_count, 2)
        self.assertEqual(self.remaining(), [Decimal("6.00")])

    def test_old_doses_keep_their_count_when_the_default_changes(self):
        self.stock(units=20, count=1)
        self.share(2)
        self.report_with(day=self.today - timedelta(days=1))
        self.share(1)
        self.report_with()
        counts = list(DoseLog.objects.order_by("consumption_date").values_list("people_count", "quantity"))
        self.assertEqual(counts, [(2, Decimal("4.00")), (1, Decimal("2.00"))])

    def test_shortfall_larger_than_one_persons_dose_is_stored_without_error(self):
        # Regression: the shortfall rule once compared against the per-person amount (2) and a shortfall of 3 broke it
        self.stock(units=1, count=1)
        self.share(2)
        self.assertEqual(self.report_with().status_code, 200)
        dose = DoseLog.objects.get()
        self.assertEqual((dose.quantity, dose.shortfall_quantity), (Decimal("4.00"), Decimal("3.00")))
        self.assertEqual(self.remaining(), [Decimal("0.00")])
        self.assert_ledger_matches_balances()

    def test_skipped_ignores_the_count_and_a_later_consumed_uses_it(self):
        self.stock(units=10, count=1)
        self.report_with(people_count=3, status="SKIPPED")
        self.assertEqual(self.remaining(), [Decimal("10.00")])
        self.assertFalse(self.report_with(people_count=5, status="SKIPPED").json()["changed"])
        self.report_with(people_count=2)
        self.assertEqual(self.remaining(), [Decimal("6.00")])

    def test_reversal_gives_back_the_whole_shared_amount(self):
        self.stock(units=10, count=1)
        self.share(3)
        self.report_with()
        self.report_with(status="SKIPPED")
        self.assertEqual(self.remaining(), [Decimal("10.00")])
        self.assert_ledger_matches_balances()

    def test_staff_correction_can_set_the_count(self):
        self.stock(units=10, count=1)
        old = self.today - timedelta(days=4)
        body = {"schedule_id": str(self.schedule.pk), "consumption_date": str(old), "status": "CONSUMED",
                "reason": "Customer told us", "people_count": 2}
        res = self.staff.post("/api/tracking/doses/correct/", body, format="json")
        self.assertEqual((res.status_code, res.json()["people_count"], res.json()["quantity"]), (200, 2, "4.00"))
        self.assertEqual(self.remaining(), [Decimal("6.00")])

    def test_customer_list_shows_default_count_and_total(self):
        self.share(2)
        row = self.client_.get(MY).json()[0]
        self.assertEqual((row["quantity"], row["people_sharing"], row["people_count"], row["total_quantity"]),
                         ("2.00", 2, 2, "4.00"))
        self.report_with(people_count=1)
        row = self.client_.get(MY).json()[0]
        self.assertEqual((row["people_count"], row["total_quantity"]), (1, "2.00"))

    def test_first_dose_opens_the_package_automatically(self):
        self.stock(units=3, count=2)
        self.assertEqual({p.status for p in ProductPackage.objects.all()}, {"UNOPENED"})
        self.report_with()
        states = [p.status for p in ProductPackage.objects.order_by("created_at")]
        self.assertEqual(states, ["OPENED", "UNOPENED"])         # the older tub opened, the other stays sealed