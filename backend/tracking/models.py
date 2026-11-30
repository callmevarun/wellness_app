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
        on_delete=models.CASCADE,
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
            models.Index(fields=["customer", "-recorded_at"])
        ]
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
    effective_until = models.DateField(null=True, blank=True)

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

    def __str__(self):
        return f"{self.customer_product} - {self.time_slot}"