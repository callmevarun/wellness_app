import uuid

from django.conf import settings
from django.db import models
from django.db.models import F, Q  # NEW: F lets a constraint compare two columns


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

    # Body details the customer fills in after approval. Both are optional.
    # Date of birth rather than age, so the age stays correct as time passes.
    date_of_birth = models.DateField(null=True, blank=True)
    height_cm = models.DecimalField(max_digits=4, decimal_places=1, null=True, blank=True)

    # REMOVED: date_joined (User.date_joined already records registration)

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

    created_at = models.DateTimeField(auto_now_add=True)  # NEW: set once, when the row is created
    updated_at = models.DateTimeField(auto_now=True)      # NEW: refreshed on every save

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
        constraints = [
            # NEW: SYSTEM changes have no user, STAFF changes must name one, CUSTOMER may either
            models.CheckConstraint(
                condition=(
                    Q(source="SYSTEM", changed_by__isnull=True)
                    | Q(source="STAFF", changed_by__isnull=False)
                    | Q(source="CUSTOMER")
                ),
                name="status_history_source_consistent"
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

    class Source(models.TextChoices):  # NEW: who started this change
        CUSTOMER = "CUSTOMER", "Customer"
        STAFF = "STAFF", "Staff"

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

    # NEW: the mode the customer had when this row was created
    previous_mode = models.CharField(
        max_length=10,
        choices=CustomerProfile.CoachingMode.choices
    )

    requested_mode = models.CharField(
        max_length=10,
        choices=CustomerProfile.CoachingMode.choices
    )

    # NEW: CUSTOMER = a normal request; STAFF = a direct change by staff (stored as already approved)
    source = models.CharField(
        max_length=10,
        choices=Source.choices,
        default=Source.CUSTOMER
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

    customer_reason = models.TextField(blank=True)  # RENAMED from "reason": written by the customer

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
            ),
            # NEW: a change must actually change something
            models.CheckConstraint(
                condition=~Q(previous_mode=F("requested_mode")),
                name="mode_request_changes_mode"
            ),
            # NEW: a direct staff change is only valid as an already-approved row
            models.CheckConstraint(
                condition=Q(source="CUSTOMER") | Q(source="STAFF", status="APPROVED"),
                name="mode_request_staff_source_approved"
            ),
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
            f"{self.previous_mode} -> {self.requested_mode} - {self.status}"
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

    # NEW: weight (kg) entered when the goal is created; a snapshot that never changes later
    start_weight = models.DecimalField(
        max_digits=6,
        decimal_places=2,
        null=True,
        blank=True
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
            ),
            # NEW: start weight, when present, must be positive
            models.CheckConstraint(
                condition=Q(start_weight__isnull=True) | Q(start_weight__gt=0),
                name="goal_start_weight_positive"
            ),
            # NEW: every weight goal needs both weights; only lifestyle goals may omit them
            models.CheckConstraint(
                condition=(
                    Q(goal_type="LIFESTYLE")
                    | (Q(start_weight__isnull=False) & Q(target_weight__isnull=False))
                ),
                name="goal_weight_goals_need_weights"
            ),
            # NEW: loss must aim below the start weight, gain above it
            models.CheckConstraint(
                condition=(
                    Q(goal_type="WEIGHT_LOSS", target_weight__lt=F("start_weight"))
                    | Q(goal_type="WEIGHT_GAIN", target_weight__gt=F("start_weight"))
                    | Q(goal_type__in=["MAINTENANCE", "LIFESTYLE"])
                ),
                name="goal_direction_matches_type"
            ),
            # NEW: at most one ACTIVE weight goal per customer (lifestyle goals unrestricted)
            models.UniqueConstraint(
                fields=["customer"],
                condition=Q(status="ACTIVE") & ~Q(goal_type="LIFESTYLE"),
                name="one_active_weight_goal"
            ),
        ]

    def __str__(self):
        return f"{self.customer} - {self.goal_type}"