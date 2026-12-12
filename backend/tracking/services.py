from datetime import datetime, timedelta

from django.db import transaction
from django.utils import timezone

from customers.models import CustomerProfile, WellnessGoal
from inventory.models import CustomerProduct, ProductPackage, StockTransaction
from . import alerts
from .models import ConsumptionSchedule, DoseLog, DoseLogHistory, WeightRecord


class ScheduleRuleError(Exception):
    """A schedule change is not allowed; the message says why."""


def _overlaps(assignment, time_slot, start, end, exclude_pk=None):
    """True if another schedule for the same product and slot covers any day in start..end (end None = forever)."""
    others = ConsumptionSchedule.objects.filter(customer_product=assignment, time_slot=time_slot)
    if exclude_pk is not None:
        others = others.exclude(pk=exclude_pk)
    for other in others:
        starts_before_we_end = end is None or other.effective_from <= end      # it begins before our range finishes
        ends_after_we_start = other.effective_until is None or other.effective_until >= start   # and finishes after ours begins
        if starts_before_we_end and ends_after_we_start:
            return True
    return False


def create_schedule(customer_product_id, time_slot, scheduled_time, quantity_per_dose,
                    effective_from=None, effective_until=None):
    today = timezone.localdate()                      # today in Asia/Kolkata, not the server's clock
    effective_from = effective_from or today
    if effective_from < today:
        raise ScheduleRuleError("A schedule cannot start in the past.")
    if effective_until is not None and effective_until < effective_from:
        raise ScheduleRuleError("The end date cannot be before the start date.")

    with transaction.atomic():
        assignment = CustomerProduct.objects.select_for_update().filter(pk=customer_product_id).first()   # lock: creations take turns
        if assignment is None:
            raise ScheduleRuleError("Customer product not found.")
        if assignment.status != CustomerProduct.Status.ACTIVE:
            raise ScheduleRuleError("Schedules can only be added to an active product.")
        if _overlaps(assignment, time_slot, effective_from, effective_until):
            raise ScheduleRuleError("This product already has a schedule for that time slot on those dates. End it first.")
        return ConsumptionSchedule.objects.create(
            customer_product=assignment, time_slot=time_slot, scheduled_time=scheduled_time,
            quantity_per_dose=quantity_per_dose, effective_from=effective_from, effective_until=effective_until,
        )


def end_schedule(schedule_id, effective_until=None):
    """Stops a schedule after the given day (default today). History stays; no new doses are expected after it."""
    today = timezone.localdate()
    effective_until = effective_until or today
    with transaction.atomic():
        schedule = (
            ConsumptionSchedule.objects.select_for_update().select_related("customer_product")
            .filter(pk=schedule_id).first()
        )
        if schedule is None:
            raise ScheduleRuleError("Schedule not found.")
        if effective_until < schedule.effective_from:
            raise ScheduleRuleError("It cannot end before it starts. If it never ran, delete it instead.")
        if schedule.effective_until is not None and schedule.effective_until < today:
            raise ScheduleRuleError("This schedule has already ended.")
        if schedule.effective_until is not None and effective_until > schedule.effective_until:
            raise ScheduleRuleError("Ending can only bring the end date earlier, never extend it.")
        # Do not cut off days that already have a dose record
        latest = schedule.dose_logs.order_by("-consumption_date").values_list("consumption_date", flat=True).first()
        if latest is not None and effective_until < latest:
            raise ScheduleRuleError("Doses are already recorded after that date.")
        schedule.effective_until = effective_until
        schedule.save(update_fields=["effective_until"])
        return schedule


def delete_schedule(schedule_id):
    """Only a schedule nothing depends on can be removed (a mistake caught early)."""
    with transaction.atomic():
        schedule = ConsumptionSchedule.objects.select_for_update().filter(pk=schedule_id).first()
        if schedule is None:
            raise ScheduleRuleError("Schedule not found.")
        if schedule.dose_logs.exists():
            raise ScheduleRuleError("This schedule has dose records, so it can only be ended, not deleted.")
        schedule.delete()


# --------------------------------------------------
# REPORTING A DOSE
# --------------------------------------------------

class DoseRuleError(Exception):
    """A dose report is not allowed; the message says why. Becomes a 409."""


class DoseNotFound(Exception):
    """The schedule does not exist or is not this customer's. Becomes a 404 (we never confirm other people's ids)."""


REPORT_WINDOW_DAYS = 1      # a customer may report today and 1 day back: "the last 2 days including today"


def _fifo_deduct(dose, assignment, user):
    """Takes dose.quantity from the oldest packages first. Returns the amount that stock could NOT cover."""
    need = dose.quantity
    packages = (
        ProductPackage.objects.select_for_update()                     # lock the packages we are about to change
        .filter(customer_product=assignment, remaining_quantity__gt=0)
        .order_by("purchase_date", "created_at", "id")                 # oldest purchase first; id breaks exact ties
    )
    for package in packages:
        if need <= 0:
            break
        take = min(package.remaining_quantity, need)                   # all of this package, or just what is still needed
        StockTransaction.objects.create(                               # the ledger row: negative means stock removed
            package=package, dose_log=dose, transaction_type=StockTransaction.TransactionType.CONSUMPTION,
            quantity=-take, created_by=user,
        )
        package.remaining_quantity -= take                             # keep the cached balance in step, same transaction
        package.status = (
            ProductPackage.Status.EMPTY if package.remaining_quantity == 0 else ProductPackage.Status.OPENED
        )
        package.save(update_fields=["remaining_quantity", "status", "updated_at"])
        need -= take
    return need                                                        # more than 0 means a shortfall


def _reverse_consumption(dose, user):
    """Cancels this dose's earlier deductions by adding mirror-image rows. Nothing old is edited."""
    rows = (
        StockTransaction.objects.select_for_update(of=("self",))
        .filter(dose_log=dose, transaction_type=StockTransaction.TransactionType.CONSUMPTION, reversed_by__isnull=True)
        .order_by("created_at", "id")
    )
    for row in rows:
        package = ProductPackage.objects.select_for_update().get(pk=row.package_id)
        give_back = -row.quantity                                      # the consumption was negative; reversal is positive
        if package.remaining_quantity + give_back > package.original_quantity:
            # Possible after a staff correction raised the balance: refuse clearly instead of crashing on the database rule
            raise DoseRuleError(
                "This change would put more in a package than it started with. "
                "Ask the staff to correct the package balance first."
            )
        StockTransaction.objects.create(
            package=package, dose_log=dose, transaction_type=StockTransaction.TransactionType.REVERSAL,
            quantity=give_back, reversal_of=row, created_by=user, reason="Dose report changed",
        )
        package.remaining_quantity += give_back
        package.status = (
            ProductPackage.Status.OPENED if package.remaining_quantity > 0 else ProductPackage.Status.EMPTY
        )
        package.save(update_fields=["remaining_quantity", "status", "updated_at"])


def set_dose_status(schedule_id, consumption_date, new_status, user, source, reason="", customer_profile=None,
                    people_count=None):
    """
    The one function behind every dose report and correction.
    source is "CUSTOMER" or "STAFF". Returns (dose_log, changed).
    people_count is how many people took this dose from the shared kit; None means
    "use the product's default" when a count is needed, and "no change" otherwise.
    """
    today = timezone.localdate()
    by_customer = source == DoseLogHistory.Source.CUSTOMER

    first_look = ConsumptionSchedule.objects.filter(pk=schedule_id).select_related("customer_product").first()
    if first_look is None or (by_customer and first_look.customer_product.customer_id != customer_profile.pk):
        raise DoseNotFound()                                           # same answer for "missing" and "not yours"

    with transaction.atomic():
        # Same lock order everywhere (product row, then schedule, then packages), so nothing can deadlock
        assignment = CustomerProduct.objects.select_for_update().select_related("product").get(pk=first_look.customer_product_id)
        schedule = ConsumptionSchedule.objects.select_for_update().get(pk=schedule_id)

        if consumption_date > today:
            raise DoseRuleError("A dose cannot be reported before its day.")
        if by_customer:
            if consumption_date < today - timedelta(days=REPORT_WINDOW_DAYS):
                raise DoseRuleError("You can only report today's or yesterday's doses. Please ask the staff to correct older ones.")
            if assignment.status != CustomerProduct.Status.ACTIVE:
                raise DoseRuleError("This product is not active right now.")
        if consumption_date < schedule.effective_from or (
            schedule.effective_until is not None and consumption_date > schedule.effective_until
        ):
            raise DoseRuleError("No dose was scheduled on that day.")

        per_person = schedule.quantity_per_dose
        people = people_count if people_count is not None else assignment.people_sharing   # who shared it, this time
        dose, _ = DoseLog.objects.get_or_create(                       # the row appears the first time anyone reports it
            schedule=schedule, consumption_date=consumption_date,
            defaults={"quantity": per_person * people, "people_count": people, "unit": assignment.product.consumption_unit},
        )
        if dose.status == new_status and (
            new_status != DoseLog.Status.CONSUMED or people_count is None or people_count == dose.people_count
        ):
            return dose, False                                         # repeat of the same report: nothing to do
        if by_customer and dose.verified_at is not None:
            raise DoseRuleError("Staff have already verified this dose. Please ask them to correct it.")

        old_status = dose.status
        if old_status == new_status and not reason:                    # CONSUMED again, only the head-count changed
            reason = f"People count changed from {dose.people_count} to {people}."
        now = timezone.now()
        if old_status == DoseLog.Status.CONSUMED:                      # leaving CONSUMED gives the stock back
            _reverse_consumption(dose, user)
            dose.shortfall_quantity = 0
            dose.consumed_at = None
        if new_status == DoseLog.Status.CONSUMED:                      # entering CONSUMED takes stock out
            dose.people_count = people
            dose.quantity = per_person * people                        # the total to take: each person's amount x people
            dose.shortfall_quantity = _fifo_deduct(dose, assignment, user)
            scheduled_at = timezone.make_aware(datetime.combine(consumption_date, schedule.scheduled_time))
            dose.consumed_at = min(now, scheduled_at)                  # best estimate; never in the future

        dose.status = new_status
        dose.first_reported_at = dose.first_reported_at or now
        dose.last_reported_at = now
        dose.verified_by = None                                        # a changed dose is no longer what staff verified
        dose.verified_at = None
        dose.save()

        DoseLogHistory.objects.create(
            dose_log=dose,
            action=DoseLogHistory.Action.REPORT if old_status == DoseLog.Status.PENDING else DoseLogHistory.Action.CORRECT,
            old_status=old_status, new_status=new_status, source=source, changed_by=user, reason=reason,
        )
        alerts.check_customer_product(assignment.pk)   # stock may just have crossed the line; same transaction as the dose
    return dose, True


def customer_dose_list(profile):
    """Every dose a customer may still report: today and yesterday, from their active products' schedules."""
    today = timezone.localdate()
    days = [today, today - timedelta(days=REPORT_WINDOW_DAYS)]
    schedules = list(
        ConsumptionSchedule.objects.filter(
            customer_product__customer=profile, customer_product__status=CustomerProduct.Status.ACTIVE,
        ).select_related("customer_product__product")
    )
    logs = {
        (d.schedule_id, d.consumption_date): d
        for d in DoseLog.objects.filter(schedule__in=schedules, consumption_date__in=days)
    }
    rows = []
    for day in days:
        for schedule in sorted(schedules, key=lambda s: s.scheduled_time):
            covers = schedule.effective_from <= day and (schedule.effective_until is None or schedule.effective_until >= day)
            if covers:
                rows.append((schedule, day, logs.get((schedule.pk, day))))   # None means nothing reported yet (PENDING)
    return rows


# --------------------------------------------------
# WEIGHTS (append-only: a mistake is fixed by adding a correcting record)
# --------------------------------------------------

class WeightRuleError(Exception):
    """A weight or goal change is not allowed; the message says why. Becomes a 409."""


def _approved_profile(customer_id, lock=False):
    query = CustomerProfile.objects.select_for_update() if lock else CustomerProfile.objects
    profile = query.filter(pk=customer_id).first()
    if profile is None:
        raise WeightRuleError("Customer not found.")
    if profile.approval_status != CustomerProfile.ApprovalStatus.APPROVED:
        raise WeightRuleError("Weights and goals can only be recorded for approved customers.")
    return profile


def record_weight(customer_id, weight_kg, staff_user, recorded_at=None, notes=""):
    now = timezone.now()
    recorded_at = recorded_at or now.replace(second=0, microsecond=0)   # default: now, to the minute
    if recorded_at > now:
        raise WeightRuleError("A weight cannot be recorded for a time that has not happened yet.")
    with transaction.atomic():
        profile = _approved_profile(customer_id, lock=True)            # lock: two staff clicks on one customer take turns
        duplicate = WeightRecord.objects.filter(
            customer=profile, weight_kg=weight_kg, recorded_at=recorded_at, corrected_by__isnull=True,
        ).exists()
        if duplicate:                                                  # a double click: same weight, same minute
            raise WeightRuleError("This weight was already recorded for that time.")
        return WeightRecord.objects.create(
            customer=profile, weight_kg=weight_kg, recorded_at=recorded_at, recorded_by=staff_user, notes=notes,
        )


def correct_weight(record_id, weight_kg, note, staff_user, recorded_at=None):
    """Adds a new record that replaces a wrong one. The wrong one stays, marked as corrected."""
    now = timezone.now()
    with transaction.atomic():
        original = WeightRecord.objects.select_for_update().filter(pk=record_id).first()
        if original is None:
            raise WeightRuleError("Weight record not found.")
        if WeightRecord.objects.filter(corrects=original).exists():
            raise WeightRuleError("This record was already corrected. Correct the newer record instead.")
        when = recorded_at or original.recorded_at                     # a correction keeps the original time unless told
        if when > now:
            raise WeightRuleError("A weight cannot be recorded for a time that has not happened yet.")
        return WeightRecord.objects.create(
            customer_id=original.customer_id, weight_kg=weight_kg, recorded_at=when,
            recorded_by=staff_user, corrects=original, notes=note,
        )


def effective_weights(profile):
    """Records nobody has corrected, oldest first. This is the customer's real weight history."""
    return WeightRecord.objects.filter(customer=profile, corrected_by__isnull=True).order_by("recorded_at", "created_at")


def active_weight_goal(profile):
    return WellnessGoal.objects.filter(customer=profile, status=WellnessGoal.Status.ACTIVE).exclude(
        goal_type=WellnessGoal.GoalType.LIFESTYLE).first()


def weight_summary(profile):
    """Starting, current and target weight (the numbers mom wants on the profile page)."""
    records = list(effective_weights(profile))
    goal = active_weight_goal(profile)
    first = records[0] if records else None
    latest = records[-1] if records else None
    starting = goal.start_weight if goal and goal.start_weight is not None else (first.weight_kg if first else None)
    current = latest.weight_kg if latest else None
    return {
        "starting_weight": starting,
        "current_weight": current,
        "target_weight": goal.target_weight if goal else None,
        "change_since_start": (current - starting) if current is not None and starting is not None else None,
        "goal_type": goal.goal_type if goal else None,
        "goal_start_date": goal.start_date if goal else None,
        "goal_target_date": goal.target_date if goal else None,
    }


# --------------------------------------------------
# GOALS
# --------------------------------------------------

def create_goal(customer_id, goal_type, staff_user, start_weight=None, target_weight=None,
                start_date=None, target_date=None):
    today = timezone.localdate()
    start_date = start_date or today
    if target_date is not None and target_date < start_date:
        raise WeightRuleError("The target date cannot be before the start date.")
    with transaction.atomic():
        profile = _approved_profile(customer_id, lock=True)
        weighted = goal_type != WellnessGoal.GoalType.LIFESTYLE        # lifestyle goals may have no weights at all
        if weighted:
            if target_weight is None:
                raise WeightRuleError("A weight goal needs a target weight.")
            if start_weight is None:                                   # default: the customer's latest real weight
                latest = effective_weights(profile).last()
                if latest is None:
                    raise WeightRuleError("Record a weight first, or enter the starting weight.")
                start_weight = latest.weight_kg
            if goal_type == WellnessGoal.GoalType.WEIGHT_LOSS and not target_weight < start_weight:
                raise WeightRuleError("A weight-loss target must be below the starting weight.")
            if goal_type == WellnessGoal.GoalType.WEIGHT_GAIN and not target_weight > start_weight:
                raise WeightRuleError("A weight-gain target must be above the starting weight.")
            if active_weight_goal(profile) is not None:
                raise WeightRuleError("This customer already has an active weight goal. Complete or cancel it first.")
        return WellnessGoal.objects.create(
            customer=profile, goal_type=goal_type, start_weight=start_weight, target_weight=target_weight,
            start_date=start_date, target_date=target_date,
        )


def finish_goal(goal_id, new_status):
    with transaction.atomic():
        goal = WellnessGoal.objects.select_for_update().filter(pk=goal_id).first()
        if goal is None:
            raise WeightRuleError("Goal not found.")
        if goal.status != WellnessGoal.Status.ACTIVE:
            raise WeightRuleError("Only an active goal can be completed or cancelled.")
        goal.status = new_status
        goal.save(update_fields=["status", "updated_at"])
        return goal