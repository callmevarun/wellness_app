"""Builds the staff profile page: everything about one customer in a single response."""
from datetime import timedelta
from decimal import Decimal, ROUND_DOWN

from django.utils import timezone

from customers.models import WellnessGoal
from customers.serializers import detail_payload
from inventory.models import CustomerProduct
from inventory.serializers import assignment_payload
from . import services
from .models import DoseLog
from .serializers import goal_payload, schedule_payload, staff_dose_payload, weight_payload, weight_summary_payload

DOSE_DAYS = 14          # how many days of doses the page shows
RECENT_WEIGHTS = 5      # how many recent weights the page shows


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


def attention_flags(assignment, stock, days, today, has_shortfall):
    """Short codes telling staff what needs a look. An empty list means all is well."""
    flags = []
    if assignment.status == CustomerProduct.Status.ACTIVE:
        if stock <= 0:
            flags.append("OUT_OF_STOCK")
        elif days is not None and days <= assignment.low_stock_threshold_days:
            flags.append("LOW_STOCK")
        schedules = list(assignment.schedules.all())
        # no running schedule and none due to start: nothing will ever be reported for this product
        if not any(schedule_is_current(s, today) or s.effective_from > today for s in schedules):
            flags.append("NO_SCHEDULE")
    if has_shortfall:
        flags.append("SHORTFALL")                       # a recent dose was reported with more than the recorded stock
    return flags


def build_profile(profile):
    today = timezone.localdate()
    since = today - timedelta(days=DOSE_DAYS - 1)

    doses = list(
        DoseLog.objects.filter(schedule__customer_product__customer=profile, consumption_date__gte=since)
        .select_related("schedule__customer_product__product")
        .order_by("-consumption_date", "-schedule__scheduled_time")
    )
    shortfall_products = {d.schedule.customer_product_id for d in doses if d.shortfall_quantity > 0}

    assignments = (
        CustomerProduct.objects.filter(customer=profile)
        .exclude(status=CustomerProduct.Status.COMPLETED)
        .select_related("product")
        .prefetch_related("schedules", "packages")
        .order_by("product__name")
    )
    products, attention = [], []
    for assignment in assignments:
        packages = [p for p in assignment.packages.all() if p.remaining_quantity > 0]
        stock = sum((p.remaining_quantity for p in packages), Decimal("0"))
        days = days_left(assignment, stock, today)
        flags = attention_flags(assignment, stock, days, today, assignment.pk in shortfall_products)
        block = assignment_payload(assignment, with_packages=True)
        block.update({
            "closed_count": sum(1 for p in packages if p.status == "UNOPENED"),
            "open_count": sum(1 for p in packages if p.status == "OPENED"),
            "days_left": None if days is None else str(days),
            "schedules": [
                schedule_payload(s) for s in sorted(assignment.schedules.all(), key=lambda s: (s.scheduled_time, s.effective_from))
                if s.effective_until is None or s.effective_until >= today        # hide schedules that ended
            ],
            "attention": flags,
        })
        products.append(block)
        if flags:
            attention.append({"customer_product": str(assignment.pk), "product": assignment.product.name, "flags": flags})

    recent_weights = list(services.effective_weights(profile).order_by("-recorded_at", "-created_at")[:RECENT_WEIGHTS])
    goals = WellnessGoal.objects.filter(customer=profile, status=WellnessGoal.Status.ACTIVE).order_by("-created_at")
    return {
        "customer": detail_payload(profile),            # details, approval status and the full status history with reasons
        "needs_attention": attention,
        "weights": {
            "summary": weight_summary_payload(services.weight_summary(profile)),
            "recent": [weight_payload(r, staff_view=True) for r in recent_weights],
        },
        "goals": [goal_payload(g) for g in goals],
        "products": products,
        "recent_doses": [staff_dose_payload(d) for d in doses],
    }