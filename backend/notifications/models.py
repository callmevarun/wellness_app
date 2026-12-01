
import uuid

from django.conf import settings
from django.db import models
from django.db.models import Q


class Notification(models.Model):

    class NotificationType(models.TextChoices):
        CUSTOMER_REGISTRATION = (
            "CUSTOMER_REGISTRATION",
            "Customer Registration"
        )
        CUSTOMER_STATUS = (
            "CUSTOMER_STATUS",
            "Customer Status Update"
        )
        ATTENDANCE_UNCONFIRMED = (
            "ATTENDANCE_UNCONFIRMED",
            "Attendance Unconfirmed"
        )
        COACHING_MODE_REQUEST = (
            "COACHING_MODE_REQUEST",
            "Coaching Mode Request"
        )
        LOW_STOCK = "LOW_STOCK", "Low Stock"
        DOSE_UPDATE = "DOSE_UPDATE", "Dose Update"
        GENERAL = "GENERAL", "General"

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
        blank=True
    )

    related_object_id = models.UUIDField(
        null=True,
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
            )
        ]

        indexes = [
            models.Index(
                fields=["user", "is_read", "-created_at"],
                name="notification_user_read_idx"
            )
        ]

    def __str__(self):
        return self.title
