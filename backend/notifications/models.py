import uuid

from django.conf import settings
from django.db import models
from django.db.models import Q


class Notification(models.Model):
    """
    An in-app message for one user. Notifications are pointers, not records of
    truth: the underlying event lives in its own table, so old notifications
    can be deleted later. One event for two people (for example low stock for
    the STAFF account and for the customer) means two rows. The service layer
    creates a notification inside the same database transaction as its event.
    """

    class NotificationType(models.TextChoices):
        CUSTOMER_REGISTRATION = "CUSTOMER_REGISTRATION", "Customer Registration"        # to staff
        CUSTOMER_STATUS = "CUSTOMER_STATUS", "Customer Status Update"                   # to customer
        COACHING_MODE_REQUEST = "COACHING_MODE_REQUEST", "Coaching Mode Request"        # to staff
        COACHING_MODE_DECISION = "COACHING_MODE_DECISION", "Coaching Mode Decision"     # NEW: to customer
        LOW_STOCK = "LOW_STOCK", "Low Stock"                                            # to staff and customer
        DOSE_CORRECTED = "DOSE_CORRECTED", "Dose Corrected"                             # CHANGED: replaces DOSE_UPDATE; to customer
        GENERAL = "GENERAL", "General"
        # REMOVED: ATTENDANCE_UNCONFIRMED (attendance is not tracked)

    # NEW: what related_object_id points at, so it can't be a typo
    class RelatedObjectType(models.TextChoices):
        CUSTOMER_PROFILE = "CUSTOMER_PROFILE", "Customer Profile"
        COACHING_MODE_REQUEST = "COACHING_MODE_REQUEST", "Coaching Mode Request"
        CUSTOMER_PRODUCT = "CUSTOMER_PRODUCT", "Customer Product"
        DOSE_LOG = "DOSE_LOG", "Dose Log"

    id = models.UUIDField(
        primary_key=True,
        default=uuid.uuid4,
        editable=False
    )

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="notifications"
    )

    title = models.CharField(max_length=200)

    message = models.TextField()

    notification_type = models.CharField(
        max_length=30,
        choices=NotificationType.choices
    )

    related_object_type = models.CharField(
        max_length=50,
        choices=RelatedObjectType.choices,  # CHANGED: was free text
        blank=True
    )

    related_object_id = models.UUIDField(
        null=True,
        blank=True
    )

    # NEW: stops the same alert being created twice. For LOW_STOCK it is built from
    # the customer product and its newest package, so a new package starts a new
    # alert cycle. Empty for notification types that don't need it.
    dedup_key = models.CharField(
        max_length=100,
        blank=True
    )

    is_read = models.BooleanField(default=False)

    read_at = models.DateTimeField(
        null=True,
        blank=True
    )

    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]
        constraints = [
            models.CheckConstraint(
                condition=(
                    Q(is_read=True, read_at__isnull=False)
                    | Q(is_read=False, read_at__isnull=True)
                ),
                name="notification_read_state_valid"
            ),
            # NEW: the pointer has both parts or neither
            models.CheckConstraint(
                condition=(
                    Q(related_object_type="", related_object_id__isnull=True)
                    | (~Q(related_object_type="") & Q(related_object_id__isnull=False))
                ),
                name="notification_related_object_consistent"
            ),
            # NEW: low-stock alerts must carry a dedup key
            models.CheckConstraint(
                condition=~Q(notification_type="LOW_STOCK") | ~Q(dedup_key=""),
                name="low_stock_requires_dedup_key"
            ),
            # NEW: one notification per user per dedup key (different users may share a key)
            models.UniqueConstraint(
                fields=["user", "dedup_key"],
                condition=~Q(dedup_key=""),
                name="unique_user_dedup_key"
            ),
        ]
        indexes = [
            models.Index(
                fields=["user", "is_read", "-created_at"],
                name="notification_user_read_idx"
            )
        ]

    def __str__(self):
        return self.title