
import uuid

from django.conf import settings
from django.db import models
from django.db.models import Q

from customers.models import CustomerProfile


class WeightRecord(models.Model):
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

    recorded_at = models.DateTimeField()

    recorded_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="weight_records_created"
    )

    notes = models.TextField(blank=True)

    class Meta:
        ordering = ["-recorded_at"]

        constraints = [
            models.CheckConstraint(
                condition=Q(weight_kg__gt=0),
                name="weight_must_be_positive"
            )
        ]

        indexes = [
            models.Index(
                fields=["customer", "-recorded_at"],
                name="weight_customer_date_idx"
            )
        ]

    def __str__(self):
        return f"{self.customer} - {self.weight_kg} kg"


class ConsumptionSchedule(models.Model):

    class TimeSlot(models.TextChoices):
        MORNING = "MORNING", "Morning"
        AFTERNOON = "AFTERNOON", "Afternoon"
        EVENING = "EVENING", "Evening"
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

    is_active = models.BooleanField(default=True)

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

    class Status(models.TextChoices):
        PENDING = "PENDING", "Pending"
        CONSUMED = "CONSUMED", "Consumed"
        NOT_CONSUMED = "NOT_CONSUMED", "Not Consumed"

    id = models.UUIDField(
        primary_key=True,
        default=uuid.uuid4,
        editable=False
    )

    schedule = models.ForeignKey(
        ConsumptionSchedule,
        on_delete=models.PROTECT,
        related_name="dose_logs"
    )

    consumption_date = models.DateField()

    # Snapshot: preserves the original scheduled quantity.
    quantity = models.DecimalField(
        max_digits=10,
        decimal_places=2
    )

    # Snapshot: preserves the original measurement unit.
    unit = models.CharField(max_length=50)

    status = models.CharField(
        max_length=20,
        choices=Status.choices,
        default=Status.PENDING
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
                condition=Q(quantity__gt=0),
                name="dose_quantity_positive"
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
        return f"{self.schedule} - {self.consumption_date} - {self.status}"


class DoseLogHistory(models.Model):

    class Source(models.TextChoices):
        CUSTOMER = "CUSTOMER", "Customer"
        STAFF = "STAFF", "Staff"
        SYSTEM = "SYSTEM", "System"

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

        indexes = [
            models.Index(
                fields=["dose_log", "-changed_at"],
                name="dose_history_date_idx"
            )
        ]

    def __str__(self):
        return f"{self.dose_log} - {self.new_status}"


class CenterAttendance(models.Model):

    class Status(models.TextChoices):
        PRESENT = "PRESENT", "Present"
        ABSENT = "ABSENT", "Absent"
        UNCONFIRMED = "UNCONFIRMED", "Unconfirmed"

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
        related_name="attendance_records"
    )

    attendance_date = models.DateField()

    status = models.CharField(
        max_length=20,
        choices=Status.choices,
        default=Status.UNCONFIRMED
    )

    source = models.CharField(
        max_length=20,
        choices=Source.choices,
        default=Source.SYSTEM
    )

    reported_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="attendance_records_updated"
    )

    reported_at = models.DateTimeField(
        null=True,
        blank=True
    )

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-attendance_date"]

        constraints = [
            models.UniqueConstraint(
                fields=["customer", "attendance_date"],
                name="unique_customer_daily_attendance"
            )
        ]

        indexes = [
            models.Index(
                fields=["attendance_date", "status"],
                name="attendance_date_status_idx"
            )
        ]

    def __str__(self):
        return f"{self.customer} - {self.attendance_date} - {self.status}"


class AttendanceHistory(models.Model):

    class Source(models.TextChoices):
        CUSTOMER = "CUSTOMER", "Customer"
        STAFF = "STAFF", "Staff"
        SYSTEM = "SYSTEM", "System"

    id = models.UUIDField(
        primary_key=True,
        default=uuid.uuid4,
        editable=False
    )

    attendance = models.ForeignKey(
        CenterAttendance,
        on_delete=models.PROTECT,
        related_name="history"
    )

    old_status = models.CharField(
        max_length=20,
        choices=CenterAttendance.Status.choices,
        null=True,
        blank=True
    )

    new_status = models.CharField(
        max_length=20,
        choices=CenterAttendance.Status.choices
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
        related_name="attendance_changes"
    )

    changed_at = models.DateTimeField(auto_now_add=True)

    reason = models.TextField(blank=True)

    class Meta:
        ordering = ["-changed_at"]

        indexes = [
            models.Index(
                fields=["attendance", "-changed_at"],
                name="attendance_history_date_idx"
            )
        ]

    def __str__(self):
        return f"{self.attendance} - {self.new_status}"
