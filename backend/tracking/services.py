from django.db import transaction
from django.utils import timezone

from inventory.models import CustomerProduct
from .models import ConsumptionSchedule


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