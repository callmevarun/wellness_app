import uuid

from django.conf import settings
from django.db import models
from django.db.models import F, Q

from customers.models import CustomerProfile


class WeightRecord(models.Model):
    """
    Append-only: a mistake is fixed by adding a new record that points at the
    wrong one through `corrects`. The wrong record stays. A customer's current
    weight is their latest record that has not been corrected.
    """

    id = models.UUIDField(
        primary_key=True,
        default=uuid.uuid4,
        editable=False
    )

    customer = models.ForeignKey(
        CustomerProfile,
        on_delete=models.PROTECT,
        related_name="weight_records"
    )

    weight_kg = models.DecimalField(
        max_digits=6,
        decimal_places=2
    )

    # When the weight was measured (entered by staff; the service rejects future times)
    recorded_at = models.DateTimeField()

    recorded_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="weight_records_created"
    )

    # NEW: the record this one replaces; one-to-one so a record can be corrected only once
    corrects = models.OneToOneField(
        "self",
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="corrected_by"
    )

    notes = models.TextField(blank=True)

    # NEW: when the row was entered (recorded_at is when it was measured)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-recorded_at"]
        constraints = [
            # CHANGED: a sanity range that catches a misplaced decimal (700 instead of 70.0)
            models.CheckConstraint(
                condition=Q(weight_kg__gte=20) & Q(weight_kg__lte=400),
                name="weight_in_plausible_range"
            ),
            # NEW: a record cannot correct itself
            models.CheckConstraint(
                condition=~Q(corrects=F("id")),
                name="weight_cannot_correct_itself"
            ),
            # NEW: a correction must explain itself
            models.CheckConstraint(
                condition=Q(corrects__isnull=True) | ~Q(notes=""),
                name="weight_correction_needs_note"
            ),
        ]
        indexes = [
            models.Index(
                fields=["customer", "-recorded_at"],
                name="weight_customer_date_idx"
            )
        ]

    # NEW: append-only; refuse to modify an existing row
    def save(self, *args, **kwargs):
        if not self._state.adding:
            raise ValueError("Weight records are immutable; add a correcting record instead")
        super().save(*args, **kwargs)

    def __str__(self):
        return f"{self.customer} - {self.weight_kg} kg"


class ConsumptionSchedule(models.Model):
    """
    To change a dose, end this schedule (effective_until) and create a new one.
    A schedule is active when today falls inside its date range and its
    customer product is ACTIVE. The service layer rejects overlapping
    schedules for the same product and time.
    """

    class TimeSlot(models.TextChoices):
        MORNING = "MORNING", "Morning"
        AFTERNOON = "AFTERNOON", "Afternoon"
        EVENING = "EVENING", "Evening"
        NIGHT = "NIGHT", "Night"  # NEW: your mom said "morning or night"
        OTHER = "OTHER", "Other"

    id = models.UUIDField(
        primary_key=True,
        default=uuid.uuid4,
        editable=False
    )

    customer_product = models.ForeignKey(
        "inventory.CustomerProduct",
        on_delete=models.PROTECT,
        related_name="schedules"
    )

    time_slot = models.CharField(
        max_length=20,
        choices=TimeSlot.choices
    )

    scheduled_time = models.TimeField()

    quantity_per_dose = models.DecimalField(
        max_digits=10,
        decimal_places=2
    )

    effective_from = models.DateField()

    effective_until = models.DateField(
        null=True,
        blank=True
    )

    # REMOVED: is_active (it could disagree with effective_until)

    class Meta:
        constraints = [
            models.CheckConstraint(
                condition=Q(quantity_per_dose__gt=0),
                name="schedule_quantity_positive"
            ),
            models.CheckConstraint(
                condition=(
                    Q(effective_until__isnull=True)
                    | Q(effective_until__gte=models.F("effective_from"))
                ),
                name="valid_schedule_date_range"
            )
        ]

        indexes = [
            models.Index(
                fields=["customer_product", "effective_from"],
                name="schedule_product_date_idx"
            )
        ]

    def __str__(self):
        return f"{self.customer_product} - {self.time_slot}"


class DoseLog(models.Model):
    """
    One scheduled dose on one day. consumption_date is the day the dose belongs
    to (Asia/Kolkata), even if it is reported after midnight. Stock is deducted
    when the dose is reported CONSUMED; verification is a later check by staff.
    """

    class Status(models.TextChoices):
        PENDING = "PENDING", "Pending"            # not reported yet; never changed automatically
        CONSUMED = "CONSUMED", "Consumed"
        SKIPPED = "SKIPPED", "Skipped"            # CHANGED: replaces NOT_CONSUMED

    id = models.UUIDField(
        primary_key=True,
        default=uuid.uuid4,
        editable=False
    )

    # A normal dose has a schedule. A meal line (one product's share of a shake) has
    # meal_log and customer_product instead; the constraint below enforces one or the other.
    schedule = models.ForeignKey(
        ConsumptionSchedule,
        on_delete=models.PROTECT,
        related_name="dose_logs",
        null=True,
        blank=True,
    )

    meal_log = models.ForeignKey(
        "tracking.MealLog",
        on_delete=models.PROTECT,
        related_name="lines",
        null=True,
        blank=True,
    )

    customer_product = models.ForeignKey(
        "inventory.CustomerProduct",
        on_delete=models.PROTECT,
        related_name="meal_lines",
        null=True,
        blank=True,
    )

    consumption_date = models.DateField()

    # CHANGED: the TOTAL to take from stock for this dose
    # (scheduled amount per person x people_count).
    quantity = models.DecimalField(
        max_digits=10,
        decimal_places=2
    )

    # NEW: how many people took this dose from the shared kit
    people_count = models.PositiveSmallIntegerField(
        default=1
    )

    # Snapshot: preserves the original measurement unit.
    unit = models.CharField(max_length=50)

    status = models.CharField(
        max_length=20,
        choices=Status.choices,
        default=Status.PENDING
    )

    # NEW: the part of a consumed dose that recorded stock could not cover
    shortfall_quantity = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        default=0
    )

    consumed_at = models.DateTimeField(
        null=True,
        blank=True
    )

    first_reported_at = models.DateTimeField(
        null=True,
        blank=True
    )

    last_reported_at = models.DateTimeField(
        null=True,
        blank=True
    )

    verified_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="verified_dose_logs"
    )

    verified_at = models.DateTimeField(
        null=True,
        blank=True
    )

    created_at = models.DateTimeField(auto_now_add=True)

    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["schedule", "consumption_date"],
                name="unique_schedule_daily_dose"
            ),
            models.CheckConstraint(
                condition=(
                    Q(schedule__isnull=False, meal_log__isnull=True, customer_product__isnull=True)
                    | Q(schedule__isnull=True, meal_log__isnull=False, customer_product__isnull=False)
                ),
                name="dose_is_single_or_meal_line"
            ),
            models.UniqueConstraint(
                fields=["meal_log", "customer_product"],
                condition=Q(meal_log__isnull=False),
                name="unique_meal_line_per_product"
            ),
            models.CheckConstraint(
                condition=Q(quantity__gt=0),
                name="dose_quantity_positive"
            ),
            # NEW: between 1 and 10 people
            models.CheckConstraint(
                condition=Q(people_count__gte=1) & Q(people_count__lte=10),
                name="dose_people_count_in_range"
            ),
            models.CheckConstraint(
                condition=(
                    Q(
                        status="CONSUMED",
                        consumed_at__isnull=False
                    )
                    | (
                        ~Q(status="CONSUMED")
                        & Q(consumed_at__isnull=True)
                    )
                ),
                name="dose_consumption_time_valid"
            ),
            models.CheckConstraint(
                condition=(
                    (
                        Q(verified_by__isnull=True)
                        & Q(verified_at__isnull=True)
                    )
                    | (
                        Q(verified_by__isnull=False)
                        & Q(verified_at__isnull=False)
                    )
                ),
                name="dose_verification_fields_valid"
            ),
            # NEW: a dose nobody has reported cannot be verified
            models.CheckConstraint(
                condition=Q(verified_by__isnull=True) | ~Q(status="PENDING"),
                name="dose_verified_only_if_reported"
            ),
            # NEW: any reported dose has both report times, in the right order
            models.CheckConstraint(
                condition=(
                    Q(status="PENDING")
                    | (
                        Q(first_reported_at__isnull=False)
                        & Q(last_reported_at__isnull=False)
                        & Q(last_reported_at__gte=F("first_reported_at"))
                    )
                ),
                name="dose_reported_times_valid"
            ),
            # NEW: shortfall is between 0 and the dose size
            models.CheckConstraint(
                condition=(
                    Q(shortfall_quantity__gte=0)
                    & Q(shortfall_quantity__lte=F("quantity"))
                ),
                name="dose_shortfall_in_range"
            ),
            # NEW: only a consumed dose can have a shortfall
            models.CheckConstraint(
                condition=Q(shortfall_quantity=0) | Q(status="CONSUMED"),
                name="dose_shortfall_only_if_consumed"
            ),
        ]

        indexes = [
            models.Index(
                fields=["consumption_date", "status"],
                name="dose_date_status_idx"
            ),
            models.Index(
                fields=["schedule", "consumption_date"],
                name="dose_schedule_date_idx"
            )
        ]

    def __str__(self):
        return f"{self.schedule or self.meal_log} - {self.consumption_date} - {self.status}"


class DoseLogHistory(models.Model):

    class Source(models.TextChoices):
        CUSTOMER = "CUSTOMER", "Customer"
        STAFF = "STAFF", "Staff"
        SYSTEM = "SYSTEM", "System"

    # NEW: what happened, so "reported, then verified" reads clearly
    class Action(models.TextChoices):
        CREATE = "CREATE", "Created"
        REPORT = "REPORT", "Reported"
        CORRECT = "CORRECT", "Corrected"
        VERIFY = "VERIFY", "Verified"

    id = models.UUIDField(
        primary_key=True,
        default=uuid.uuid4,
        editable=False
    )

    dose_log = models.ForeignKey(
        DoseLog,
        on_delete=models.PROTECT,
        related_name="history"
    )

    action = models.CharField(
        max_length=10,
        choices=Action.choices
    )

    old_status = models.CharField(
        max_length=20,
        choices=DoseLog.Status.choices,
        null=True,
        blank=True
    )

    new_status = models.CharField(
        max_length=20,
        choices=DoseLog.Status.choices
    )

    source = models.CharField(
        max_length=20,
        choices=Source.choices
    )

    changed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="dose_log_changes"
    )

    changed_at = models.DateTimeField(auto_now_add=True)

    reason = models.TextField(blank=True)

    class Meta:
        ordering = ["-changed_at"]
        constraints = [
            # NEW: the database itself rejects an action that isn't one of the four
            models.CheckConstraint(
                condition=Q(action__in=["CREATE", "REPORT", "CORRECT", "VERIFY"]),
                name="dose_history_valid_action"
            ),
            # NEW: SYSTEM changes have no user, STAFF changes must name one, CUSTOMER may either
            models.CheckConstraint(
                condition=(
                    Q(source="SYSTEM", changed_by__isnull=True)
                    | Q(source="STAFF", changed_by__isnull=False)
                    | Q(source="CUSTOMER")
                ),
                name="dose_history_source_consistent"
            ),
        ]
        indexes = [
            models.Index(
                fields=["dose_log", "-changed_at"],
                name="dose_history_date_idx"
            )
        ]

    def __str__(self):
        return f"{self.dose_log} - {self.action} - {self.new_status}"


# REMOVED: CenterAttendance and AttendanceHistory (attendance is not tracked)

class MealSchedule(models.Model):
    """
    A customer's recurring shake or Afresh. The products and scoops are chosen on the day
    (flavours change), so unlike ConsumptionSchedule this belongs to the customer, not to one product.
    """

    class Kind(models.TextChoices):
        SHAKE = "SHAKE", "Shake"
        AFRESH = "AFRESH", "Afresh"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    customer = models.ForeignKey("customers.CustomerProfile", on_delete=models.PROTECT, related_name="meal_schedules")
    kind = models.CharField(max_length=10, choices=Kind.choices)
    time_slot = models.CharField(max_length=20, choices=ConsumptionSchedule.TimeSlot.choices)
    scheduled_time = models.TimeField()
    effective_from = models.DateField()
    effective_until = models.DateField(null=True, blank=True)

    # True for a meal the centre usually prepares (the morning shake). The customer can still report
    # taking it at home, which uses their stock, but it is left out of the days-left estimate.
    usually_at_centre = models.BooleanField(default=False)

    class Meta:
        constraints = [
            models.CheckConstraint(
                condition=Q(effective_until__isnull=True) | Q(effective_until__gte=models.F("effective_from")),
                name="meal_schedule_date_range_valid",
            ),
        ]

    def __str__(self):
        return f"{self.customer} - {self.kind} - {self.time_slot}"


class MealLog(models.Model):
    """One shake or Afresh on one day. Its stock effect lives in DoseLog rows (the lines)."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    schedule = models.ForeignKey(MealSchedule, on_delete=models.PROTECT, related_name="logs")
    consumption_date = models.DateField()
    status = models.CharField(max_length=20, choices=DoseLog.Status.choices, default=DoseLog.Status.PENDING)
    people_count = models.PositiveSmallIntegerField(default=1)
    shortfall_quantity = models.DecimalField(max_digits=10, decimal_places=2, default=0)
    first_reported_at = models.DateTimeField(null=True, blank=True)
    last_reported_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["schedule", "consumption_date"], name="unique_meal_schedule_daily_log"),
            models.CheckConstraint(
                condition=Q(people_count__gte=1) & Q(people_count__lte=10),
                name="meal_people_count_in_range",
            ),
            models.CheckConstraint(
                condition=Q(shortfall_quantity=0) | Q(status="CONSUMED"),
                name="meal_shortfall_only_if_consumed",
            ),
        ]

    def __str__(self):
        return f"{self.schedule} - {self.consumption_date} - {self.status}"