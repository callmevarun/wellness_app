from decimal import Decimal

from rest_framework import serializers

from .models import ConsumptionSchedule


class ScheduleCreateSerializer(serializers.Serializer):
    time_slot = serializers.ChoiceField(choices=ConsumptionSchedule.TimeSlot.choices)   # only the five known slots
    scheduled_time = serializers.TimeField()                                             # e.g. "08:00"
    quantity_per_dose = serializers.DecimalField(max_digits=10, decimal_places=2, min_value=Decimal("0.01"))
    effective_from = serializers.DateField(required=False)                               # defaults to today
    effective_until = serializers.DateField(required=False)                              # defaults to open-ended


class ScheduleEndSerializer(serializers.Serializer):
    effective_until = serializers.DateField(required=False)                              # defaults to today


def schedule_payload(schedule):
    unit = schedule.customer_product.product.consumption_unit    # read from the product, not repeated on the schedule
    return {
        "id": str(schedule.pk),
        "customer_product": str(schedule.customer_product_id),
        "time_slot": schedule.time_slot,
        "scheduled_time": schedule.scheduled_time.strftime("%H:%M"),
        "quantity_per_dose": str(schedule.quantity_per_dose),
        "unit": unit,
        "effective_from": schedule.effective_from,
        "effective_until": schedule.effective_until,
    }