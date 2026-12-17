import re

from django.contrib.auth import get_user_model
from django.db import transaction
from django.utils import timezone

from notifications.models import Notification
from .models import CustomerProfile, CustomerStatusHistory

User = get_user_model()

PHONE_PATTERN = re.compile(r"^\+?\d{7,15}$")      # optional +, then 7 to 15 digits


def normalize_phone(raw):
    """Removes spaces, dashes and brackets; raises ValueError if what is left is not a phone number."""
    cleaned = re.sub(r"[\s\-()]", "", raw or "")
    if not PHONE_PATTERN.match(cleaned):
        raise ValueError("Enter a valid phone number (digits only, optionally starting with +).")
    return cleaned


def is_profile_complete(profile):
    """The details staff need to judge a registration: a full name and a phone number."""
    user = profile.user
    return bool(user.first_name.strip() and user.last_name.strip() and profile.phone.strip())


def notify_staff_if_ready(profile):
    """
    Alerts every staff account that a customer is ready for review. Ready means:
    still PENDING, email verified, details complete. Safe to call as often as you
    like: the dedup key means each staff account gets this alert once per customer.
    """
    user = profile.user
    if (
        profile.approval_status != CustomerProfile.ApprovalStatus.PENDING
        or not user.email_verified
        or not is_profile_complete(profile)
    ):
        return 0

    created = 0
    for staff in User.objects.filter(role=User.Role.STAFF, is_active=True):
        _, was_created = Notification.objects.get_or_create(
            user=staff,
            dedup_key=f"CUSTOMER_REGISTRATION:{profile.pk}",       # one alert per staff account per customer
            defaults={
                "title": "New customer awaiting approval",
                "message": f"{user.first_name} {user.last_name} ({user.email}) has completed their details.",
                "notification_type": Notification.NotificationType.CUSTOMER_REGISTRATION,
                "related_object_type": Notification.RelatedObjectType.CUSTOMER_PROFILE,
                "related_object_id": profile.pk,
            },
        )
        created += was_created
    return created


UNSET = object()            # "the field was not sent", which is different from "sent as null (clear it)"


def age_on(born, today):
    """Whole years between a date of birth and a day."""
    return today.year - born.year - ((today.month, today.day) < (born.month, born.day))


def update_my_details(profile, first_name=None, last_name=None, phone=None, date_of_birth=UNSET, height_cm=UNSET):
    """Applies only the fields that were sent, then checks whether the profile is now ready for review."""
    with transaction.atomic():                                      # details and alert together, or neither
        profile = CustomerProfile.objects.select_for_update().select_related("user").get(pk=profile.pk)
        user = profile.user
        if first_name is not None:
            user.first_name = first_name.strip()
        if last_name is not None:
            user.last_name = last_name.strip()
        user.save(update_fields=["first_name", "last_name"])
        if phone is not None:
            profile.phone = normalize_phone(phone)
            profile.save(update_fields=["phone", "updated_at"])
        changed = []
        if date_of_birth is not UNSET:
            profile.date_of_birth = date_of_birth
            changed.append("date_of_birth")
        if height_cm is not UNSET:
            profile.height_cm = height_cm
            changed.append("height_cm")
        if changed:
            profile.save(update_fields=changed + ["updated_at"])
        notify_staff_if_ready(profile)
    return profile


# --------------------------------------------------
# STAFF DECISIONS: approve, reject, suspend, reinstate
# --------------------------------------------------

_S = CustomerProfile.ApprovalStatus

# Which moves are allowed. Anything not listed (for example APPROVED -> APPROVED) is refused.
ALLOWED_TRANSITIONS = {
    _S.PENDING: {_S.APPROVED, _S.REJECTED},
    _S.APPROVED: {_S.SUSPENDED},
    _S.SUSPENDED: {_S.APPROVED},      # reinstating
    _S.REJECTED: {_S.APPROVED},       # staff changed their mind
}

# What the customer is told. The staff's reason is deliberately NOT included:
# it is an internal note, kept in the history for staff only.
CUSTOMER_MESSAGES = {
    _S.APPROVED: ("Your account is approved", "Your account has been approved. You can now use the app."),
    _S.REJECTED: ("Your registration was not approved", "Your registration was not approved. Please contact the centre."),
    _S.SUSPENDED: ("Your account is suspended", "Your account has been suspended. Please contact the centre."),
}


class StatusChangeNotAllowed(Exception):
    """The requested status change is not valid right now; the message says why."""


def change_customer_status(profile_id, new_status, staff_user, reason=""):
    """
    Changes a customer's status, writes the history row and notifies the customer,
    all inside one transaction: either everything happens or nothing does.
    """
    with transaction.atomic():
        # Lock this profile's row so two staff clicks at the same moment cannot both succeed
        profile = (
            CustomerProfile.objects.select_for_update(of=("self",))
            .select_related("user")
            .get(pk=profile_id)
        )
        old_status = profile.approval_status

        if new_status not in ALLOWED_TRANSITIONS.get(old_status, set()):
            raise StatusChangeNotAllowed(f"A customer who is {old_status} cannot be changed to {new_status}.")

        if new_status == _S.APPROVED:
            if not profile.user.email_verified:
                raise StatusChangeNotAllowed("This customer has not verified their email yet.")
            if not is_profile_complete(profile):
                raise StatusChangeNotAllowed("This customer has not completed their details yet.")

        profile.approval_status = new_status
        profile.save(update_fields=["approval_status", "updated_at"])

        CustomerStatusHistory.objects.create(
            customer=profile,
            old_status=old_status,
            new_status=new_status,
            source=CustomerStatusHistory.Source.STAFF,
            changed_by=staff_user,
            reason=reason.strip(),
        )

        title, message = CUSTOMER_MESSAGES[new_status]
        Notification.objects.create(
            user=profile.user,
            title=title,
            message=message,
            notification_type=Notification.NotificationType.CUSTOMER_STATUS,
            related_object_type=Notification.RelatedObjectType.CUSTOMER_PROFILE,
            related_object_id=profile.pk,
        )

        # The "awaiting approval" alert has been dealt with: mark it read for every staff account
        Notification.objects.filter(
            notification_type=Notification.NotificationType.CUSTOMER_REGISTRATION,
            related_object_id=profile.pk,
            is_read=False,
        ).update(is_read=True, read_at=timezone.now())
    return profile