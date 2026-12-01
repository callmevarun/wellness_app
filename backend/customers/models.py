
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

    id = models.UUIDField(
        primary_key=True,
        default=uuid.uuid4,
        editable=False
    )

    user = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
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

    def __str__(self):
        return self.user.email


class CustomerStatusHistory(models.Model):

    class Source(models.TextChoices):
        CUSTOMER = "CUSTOMER", "Customer"
        STAFF = "STAFF", "Staff"
        SYSTEM = "SYSTEM", "System"

    id = models.UUIDField(
        primary_key=True,
        default=uuid.uuid4,
        editable=False
    )

    customer = models.ForeignKey(
        CustomerProfile,
        on_delete=models.PROTECT,
        related_name="status_history"
    )

    old_status = models.CharField(
        max_length=20,
        choices=CustomerProfile.ApprovalStatus.choices,
        null=True,
        blank=True
    )

    new_status = models.CharField(
        max_length=20,
        choices=CustomerProfile.ApprovalStatus.choices
    )

    source = models.CharField(
        max_length=10,
        choices=Source.choices
    )

    changed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="customer_status_changes"
    )

    changed_at = models.DateTimeField(auto_now_add=True)

    reason = models.TextField(blank=True)

    class Meta:
        indexes = [
            models.Index(
                fields=["customer", "-changed_at"],
                name="cust_status_history_idx"
            )
        ]

    def __str__(self):
        return (
            f"{self.customer} - "
            f"{self.old_status or 'NEW'} -> {self.new_status}"
        )


class CoachingModeChangeRequest(models.Model):

    class Status(models.TextChoices):
        PENDING = "PENDING", "Pending"
        APPROVED = "APPROVED", "Approved"
        REJECTED = "REJECTED", "Rejected"

    id = models.UUIDField(
        primary_key=True,
        default=uuid.uuid4,
        editable=False
    )

    customer = models.ForeignKey(
        CustomerProfile,
        on_delete=models.PROTECT,
        related_name="coaching_mode_requests"
    )

    requested_mode = models.CharField(
        max_length=10,
        choices=CustomerProfile.CoachingMode.choices
    )

    status = models.CharField(
        max_length=10,
        choices=Status.choices,
        default=Status.PENDING
    )

    requested_at = models.DateTimeField(auto_now_add=True)

    reviewed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="reviewed_coaching_requests"
    )

    reviewed_at = models.DateTimeField(
        null=True,
        blank=True
    )

    reason = models.TextField(blank=True)

    staff_note = models.TextField(blank=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["customer"],
                condition=Q(status="PENDING"),
                name="one_pending_mode_request"
            ),
            models.CheckConstraint(
                condition=(
                    (
                        Q(status="PENDING")
                        & Q(reviewed_by__isnull=True)
                        & Q(reviewed_at__isnull=True)
                    )
                    |
                    (
                        Q(status__in=["APPROVED", "REJECTED"])
                        & Q(reviewed_by__isnull=False)
                        & Q(reviewed_at__isnull=False)
                    )
                ),
                name="mode_request_review_consistent"
            )
        ]

        indexes = [
            models.Index(
                fields=["customer", "-requested_at"],
                name="mode_request_history_idx"
            )
        ]

    def __str__(self):
        return (
            f"{self.customer} - "
            f"{self.requested_mode} - {self.status}"
        )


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
        on_delete=models.PROTECT,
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

    target_date = models.DateField(
        null=True,
        blank=True
    )

    status = models.CharField(
        max_length=20,
        choices=Status.choices,
        default=Status.ACTIVE
    )

    created_at = models.DateTimeField(auto_now_add=True)

    updated_at = models.DateTimeField(auto_now=True)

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
