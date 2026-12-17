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


def meal_days_left(schedules, assignments, product_type, today):
    """
    Days the customer's stock of one product TYPE should last, pooled over all its flavours.
    schedules: the customer's MealSchedules; assignments: their active products of this type.
    Returns (days or None, total stock). People sharing counts the same way as for single products.
    """
    from . import recipes                               # local import keeps this module light
    stock = sum((p.remaining_quantity for a in assignments for p in a.packages.all()), Decimal("0"))
    if not assignments:
        return None, stock
    people = max(a.people_sharing for a in assignments)
    usage = sum(
        (Decimal(recipes.per_person(s.kind, product_type)) * people for s in schedules if schedule_is_current(s, today) and not s.usually_at_centre),
        Decimal("0"),
    )
    if usage <= 0:
        return None, stock
    return (stock / usage).quantize(Decimal("0.1"), rounding=ROUND_DOWN), stock