"""
Shakes and Afresh. One report here touches several products, so it is all-or-nothing.

How it reuses what exists: every product's share of a meal is stored as a DoseLog "line"
(schedule empty, meal_log and customer_product filled). The existing _fifo_deduct and
_reverse_consumption already work per DoseLog, so the ledger rules stay exactly the same.
"""
from datetime import datetime, timedelta
from decimal import Decimal

from django.db import transaction
from django.utils import timezone

from inventory.models import CustomerProduct
from . import alerts
from .models import DoseLog, MealLog, MealSchedule
from .services import REPORT_WINDOW_DAYS, DoseNotFound, DoseRuleError, ScheduleRuleError, _fifo_deduct, _reverse_consumption

from . import recipes

FLEXIBLE = {kind: (flex_type, Decimal(total)) for kind, (flex_type, total) in recipes.FLEXIBLE.items()}
FIXED = {kind: {t: Decimal(n) for t, n in fixed.items()} for kind, fixed in recipes.FIXED.items()}


def create_meal_schedule(customer_id, kind, time_slot, scheduled_time, effective_from=None, effective_until=None,
                         usually_at_centre=False):
    from customers.models import CustomerProfile
    today = timezone.localdate()
    effective_from = effective_from or today
    if effective_from < today:
        raise ScheduleRuleError("A schedule cannot start in the past.")
    if effective_until is not None and effective_until < effective_from:
        raise ScheduleRuleError("The end date cannot be before the start date.")
    with transaction.atomic():
        profile = CustomerProfile.objects.select_for_update().filter(pk=customer_id, approval_status="APPROVED").first()
        if profile is None:
            raise ScheduleRuleError("Approved customer not found.")
        for other in MealSchedule.objects.filter(customer=profile, kind=kind, time_slot=time_slot):
            if (effective_until is None or other.effective_from <= effective_until) and (
                other.effective_until is None or other.effective_until >= effective_from
            ):
                raise ScheduleRuleError("This customer already has that meal at that time. End it first.")
        return MealSchedule.objects.create(
            customer=profile, kind=kind, time_slot=time_slot, scheduled_time=scheduled_time,
            effective_from=effective_from, effective_until=effective_until, usually_at_centre=usually_at_centre,
        )


def _wanted_lines(schedule, picks, people, assignments_by_id):
    """Turns the customer's flexible choices plus the fixed ingredients into {assignment_id: total scoops}."""
    flex_type, flex_total = FLEXIBLE[schedule.kind]
    wanted = {}
    chosen = Decimal(0)
    for pick in picks:
        assignment = assignments_by_id.get(str(pick["customer_product"]))
        amount = Decimal(str(pick["quantity"]))
        if assignment is None or assignment.product.product_type != flex_type:
            raise DoseRuleError("One of the chosen products cannot be used for this meal.")
        if amount <= 0 or amount != amount.to_integral_value():
            raise DoseRuleError("Each amount must be a whole number of scoops.")
        if assignment.pk in wanted:
            raise DoseRuleError("Each product can only be chosen once; change its amount instead.")
        wanted[assignment.pk] = amount * people
        chosen += amount
    if chosen != flex_total:
        raise DoseRuleError(f"Choose exactly {flex_total.normalize()} scoops in total.")
    for product_type, per_person in FIXED[schedule.kind].items():
        owned = [a for a in assignments_by_id.values() if a.product.product_type == product_type]
        if owned:                                                       # not owned (say, no Shakemate): nothing to take
            wanted[owned[0].pk] = per_person * people
    return wanted


def report_meal(schedule_id, consumption_date, new_status, user, source, picks=None, people_count=None,
                customer_profile=None, reason=""):
    """Reports (or changes) a shake or Afresh. Returns (meal_log, changed). Everything succeeds or nothing does."""
    today = timezone.localdate()
    by_customer = source == "CUSTOMER"
    if new_status not in (DoseLog.Status.CONSUMED, DoseLog.Status.SKIPPED):
        raise DoseRuleError("A meal can only be reported as consumed or skipped.")

    first_look = MealSchedule.objects.filter(pk=schedule_id).first()
    if first_look is None or (by_customer and first_look.customer_id != customer_profile.pk):
        raise DoseNotFound()

    with transaction.atomic():
        # Lock every assignment of this customer in id order (a fixed order cannot deadlock), then the schedule
        assignments = list(
            CustomerProduct.objects.select_for_update().select_related("product")
            .filter(customer_id=first_look.customer_id, status=CustomerProduct.Status.ACTIVE).order_by("pk")
        )
        by_id = {str(a.pk): a for a in assignments}
        schedule = MealSchedule.objects.select_for_update().get(pk=schedule_id)

        if consumption_date > today:
            raise DoseRuleError("A dose cannot be reported before its day.")
        if by_customer and consumption_date < today - timedelta(days=REPORT_WINDOW_DAYS):
            raise DoseRuleError("You can only report today's or yesterday's doses. Please ask the staff to correct older ones.")
        if consumption_date < schedule.effective_from or (
            schedule.effective_until is not None and consumption_date > schedule.effective_until
        ):
            raise DoseRuleError("No dose was scheduled on that day.")

        meal, _ = MealLog.objects.get_or_create(schedule=schedule, consumption_date=consumption_date)
        old_lines = {line.customer_product_id: line for line in meal.lines.select_for_update()}
        people = people_count or (meal.people_count if meal.status != "PENDING" else 1)

        wanted = {}
        if new_status == DoseLog.Status.CONSUMED:
            wanted = _wanted_lines(schedule, picks or [], people, by_id)
            current = {pk: line.quantity for pk, line in old_lines.items() if line.status == "CONSUMED"}
            if meal.status == "CONSUMED" and current == wanted:
                return meal, False                                      # the same report again: nothing to do
        elif meal.status == new_status:
            return meal, False

        now = timezone.now()
        for line in old_lines.values():                                 # give back everything the old report took
            if line.status == "CONSUMED":
                _reverse_consumption(line, user)
                line.status, line.shortfall_quantity, line.consumed_at = "SKIPPED", 0, None
                line.last_reported_at = now
                line.save()

        shortfall = Decimal(0)
        if new_status == DoseLog.Status.CONSUMED:
            scheduled_at = timezone.make_aware(datetime.combine(consumption_date, schedule.scheduled_time))
            for assignment_pk, total in wanted.items():
                assignment = next(a for a in assignments if a.pk == assignment_pk)
                line = old_lines.get(assignment_pk)
                if line is None:
                    line = DoseLog(meal_log=meal, customer_product=assignment, consumption_date=consumption_date,
                                   quantity=total, unit=assignment.product.consumption_unit, first_reported_at=now)
                line.quantity, line.people_count = total, people
                line.status, line.consumed_at, line.last_reported_at = "CONSUMED", min(now, scheduled_at), now
                line.first_reported_at = line.first_reported_at or now
                line.shortfall_quantity = 0
                line.save()
                line.shortfall_quantity = _fifo_deduct(line, assignment, user)
                line.save(update_fields=["shortfall_quantity", "updated_at"])
                shortfall += line.shortfall_quantity

        meal.status, meal.people_count, meal.shortfall_quantity = new_status, people, shortfall
        meal.first_reported_at = meal.first_reported_at or now
        meal.last_reported_at = now
        meal.save()
        for assignment in assignments:
            alerts.check_customer_product(assignment.pk)                # stock may have crossed the line
    return meal, True