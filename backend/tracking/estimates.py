"""Stock estimates. Kept free of other tracking imports so both the profile page and the alerts can use it."""
from decimal import Decimal, ROUND_DOWN

from inventory.models import CustomerProduct


def schedule_is_current(schedule, today):
    return schedule.effective_from <= today and (schedule.effective_until is None or schedule.effective_until >= today)


def daily_usage(assignment, today):
    """Units used per day by the schedules running today: each dose x the people sharing the kit."""
    return sum(
        (s.quantity_per_dose * assignment.people_sharing for s in assignment.schedules.all() if schedule_is_current(s, today)),
        Decimal("0"),
    )


def days_left(assignment, stock, today):
    """
    How many days the stock should last, to one decimal place, or None when it cannot be said.
    Only an active product counts (a paused one is not being used), and only schedules running today.
    """
    if assignment.status != CustomerProduct.Status.ACTIVE:
        return None
    usage = daily_usage(assignment, today)
    if usage <= 0:
        return None                                     # nothing scheduled, so no estimate
    return (stock / usage).quantize(Decimal("0.1"), rounding=ROUND_DOWN)   # round down: better to warn early than late