
import uuid

from django.conf import settings
from django.db import models
from django.db.models import Q


class CustomerProfile(models.Model):

    class ApprovalStatus(models.TextChoices):
        PENDING = "PENDING", "Pending"
        APPROVED = "APPROVED", "Approved"
        REJECTED = "REJECTED", "Rejected"
        SUSPENDED = "SUSPENDED", "Suspended"

    class CoachingMode(models.TextChoices):
        ONLINE = "ONLINE", "Online"
        OFFLINE = "OFFLINE", "Offline"
        HYBRID = "HYBRID", "Hybrid"

    id = models.UUIDField(
        primary_key=True,
        default=uuid.uuid4,
        editable=False
    )

    user = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="customer_profile"
    )

    phone = models.CharField(max_length=20)

    date_joined = models.DateField(auto_now_add=True)

    coaching_mode = models.CharField(
        max_length=10,
        choices=CoachingMode.choices,
        default=CoachingMode.OFFLINE
    )

    approval_status = models.CharField(
        max_length=20,
        choices=ApprovalStatus.choices,
        default=ApprovalStatus.PENDING
    )

    approved_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="approved_customers"
    )

    approved_at = models.DateTimeField(
        null=True,
        blank=True
    )

    class Meta:
        constraints = [
            models.CheckConstraint(
                condition=(
                    Q(
                        approval_status="APPROVED",
                        approved_by__isnull=False,
                        approved_at__isnull=False
                    )
                    |
                    (
                        ~Q(approval_status="APPROVED")
                        & Q(approved_by__isnull=True)
                        & Q(approved_at__isnull=True)
                    )
                ),
                name="customer_approval_fields_consistent"
            )
        ]

    def __str__(self):
        return self.user.email


class WellnessGoal(models.Model):

    class GoalType(models.TextChoices):
        WEIGHT_LOSS = "WEIGHT_LOSS", "Weight Loss"
        WEIGHT_GAIN = "WEIGHT_GAIN", "Weight Gain"
        MAINTENANCE = "MAINTENANCE", "Weight Maintenance"
        LIFESTYLE = "LIFESTYLE", "Lifestyle Improvement"

    class Status(models.TextChoices):
        ACTIVE = "ACTIVE", "Active"
        COMPLETED = "COMPLETED", "Completed"
        CANCELLED = "CANCELLED", "Cancelled"

    id = models.UUIDField(
        primary_key=True,
        default=uuid.uuid4,
        editable=False
    )

    customer = models.ForeignKey(
        CustomerProfile,
        on_delete=models.CASCADE,
        related_name="goals"
    )

    goal_type = models.CharField(
        max_length=20,
        choices=GoalType.choices
    )

    target_weight = models.DecimalField(
        max_digits=6,
        decimal_places=2,
        null=True,
        blank=True
    )

    start_date = models.DateField()
    target_date = models.DateField(null=True, blank=True)

    status = models.CharField(
        max_length=20,
        choices=Status.choices,
        default=Status.ACTIVE
    )

    class Meta:
        constraints = [
            models.CheckConstraint(
                condition=(
                    Q(target_weight__isnull=True)
                    | Q(target_weight__gt=0)
                ),
                name="goal_target_weight_positive"
            ),
            models.CheckConstraint(
                condition=(
                    Q(target_date__isnull=True)
                    | Q(target_date__gte=models.F("start_date"))
                ),
                name="goal_target_date_valid"
            )
        ]

    def __str__(self):
        return f"{self.customer} - {self.goal_type}"
