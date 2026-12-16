"""Low-stock alerts: one notification for the customer and one for each staff user, once per purchase cycle."""
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.utils import timezone

from customers.models import CustomerProfile
from inventory.models import CustomerProduct
from notifications.models import Notification
from . import recipes
from .estimates import days_left, meal_days_left

User = get_user_model()


def _days_text(days):
    whole = int(days)                                   # the estimate is already rounded down
    if whole == 0:
        return "less than a day"
    return f"about {whole} day" + ("" if whole == 1 else "s")


def _customer_name(profile):
    user = profile.user
    return f"{user.first_name} {user.last_name}".strip() or user.email


def _alert_due(assignment, today):
    """Returns (days, stock, newest_package) when an alert is due, otherwise None."""
    if assignment.status != CustomerProduct.Status.ACTIVE:
        return None                                     # a paused or finished product is not being used
    if assignment.customer.approval_status != CustomerProfile.ApprovalStatus.APPROVED:
        return None                                     # no alerts for customers who are not approved
    packages = list(assignment.packages.all())
    if not packages:
        return None                                     # never bought, so nothing to reorder
    stock = sum((p.remaining_quantity for p in packages), Decimal("0"))
    days = days_left(assignment, stock, today)
    if days is None or days > assignment.low_stock_threshold_days:
        return None                                     # no schedule, or plenty left
    newest = max(packages, key=lambda p: (p.purchase_date, p.created_at, p.pk))
    return days, stock, newest


def _check(assignment, today):
    due = _alert_due(assignment, today)
    if due is None:
        return 0
    days, stock, newest = due
    key = f"low_stock:{assignment.pk}:{newest.pk}"      # a new package starts a new cycle, so it can alert again
    return _send(assignment, key, assignment.product.name, days, stock)


def _send(assignment, key, product, days, stock):
    """Notifies the customer and every staff user once per key. `assignment` is the one the alert points to."""
    out = stock <= 0
    profile = assignment.customer

    recipients = []
    if profile.user.is_active:
        recipients.append((
            profile.user,
            f"{product} has run out" if out else f"Time to reorder {product}",
            f"Your {product} has run out. Please contact us to reorder." if out
            else f"Your {product} should last {_days_text(days)} more. Please contact us to reorder soon.",
        ))
    staff_title = f"{_customer_name(profile)}: {product} " + ("has run out" if out else "is running low")
    staff_message = (
        f"{_customer_name(profile)}'s {product} has run out." if out
        else f"{_customer_name(profile)}'s {product} should last {_days_text(days)}."
    )
    for staff in User.objects.filter(role=User.Role.STAFF, is_active=True):
        recipients.append((staff, staff_title, staff_message))

    created = 0
    for user, title, message in recipients:
        _, was_created = Notification.objects.get_or_create(     # the unique (user, key) rule makes a repeat harmless
            user=user, dedup_key=key,
            defaults={
                "title": title, "message": message,
                "notification_type": Notification.NotificationType.LOW_STOCK,
                "related_object_type": Notification.RelatedObjectType.CUSTOMER_PRODUCT,
                "related_object_id": assignment.pk,
            },
        )
        created += was_created
    return created


def _check_pools(profile, today):
    """Shakes and Afresh use several flavours, so their stock is judged per product TYPE across all flavours."""
    from .models import MealSchedule
    if profile.approval_status != CustomerProfile.ApprovalStatus.APPROVED:
        return 0
    schedules = list(MealSchedule.objects.filter(customer=profile))
    if not schedules:
        return 0
    assignments = list(
        CustomerProduct.objects.filter(
            customer=profile, status=CustomerProduct.Status.ACTIVE, product__product_type__in=recipes.pooled_types(),
        ).select_related("product", "customer__user").prefetch_related("packages")
    )
    created = 0
    for product_type in recipes.pooled_types():
        group = [a for a in assignments if a.product.product_type == product_type]
        packages = [p for a in group for p in a.packages.all()]
        if not packages:
            continue                                     # never bought, so nothing to reorder
        days, stock = meal_days_left(schedules, group, product_type, today)
        newest = max(packages, key=lambda p: (p.purchase_date, p.created_at, p.pk))
        rep = next(a for a in group if a.pk == newest.customer_product_id)
        if days is None or days > rep.low_stock_threshold_days:
            continue
        key = f"meal_low_stock:{profile.pk}:{product_type}:{newest.pk}"
        created += _send(rep, key, recipes.LABELS[product_type], days, stock)
    return created


def _load(queryset):
    return queryset.select_related("product", "customer__user").prefetch_related("schedules", "packages")


def check_customer_product(customer_product_id):
    """The immediate check, run inside the same transaction as the dose or purchase that may have caused it."""
    assignment = _load(CustomerProduct.objects).filter(pk=customer_product_id).first()
    if assignment is None:
        return 0
    today = timezone.localdate()
    return _check(assignment, today) + _check_pools(assignment.customer, today)


def check_all():
    """The scheduled sweep over every active product of every approved customer. Safe to run any number of times."""
    today = timezone.localdate()
    assignments = _load(CustomerProduct.objects.filter(
        status=CustomerProduct.Status.ACTIVE, customer__approval_status=CustomerProfile.ApprovalStatus.APPROVED,
    ))
    created = sum(_check(a, today) for a in assignments)
    for profile in CustomerProfile.objects.filter(approval_status=CustomerProfile.ApprovalStatus.APPROVED).select_related("user"):
        created += _check_pools(profile, today)
    return created