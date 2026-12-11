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


REPORTABLE = [("CONSUMED", "Consumed"), ("SKIPPED", "Skipped")]       # PENDING is deliberately missing: you cannot un-report


class DoseReportSerializer(serializers.Serializer):
    schedule_id = serializers.UUIDField()
    consumption_date = serializers.DateField()
    status = serializers.ChoiceField(choices=REPORTABLE)
    people_count = serializers.IntegerField(required=False, min_value=1, max_value=10)   # omit to use the default


class DoseCorrectSerializer(DoseReportSerializer):
    reason = serializers.CharField(max_length=500)                   # staff must say why; blank is rejected


def customer_dose_payload(schedule, day, dose):
    return {
        "schedule_id": str(schedule.pk),
        "product": schedule.customer_product.product.name,
        "time_slot": schedule.time_slot,
        "scheduled_time": schedule.scheduled_time.strftime("%H:%M"),
        "quantity": str(schedule.quantity_per_dose),               # per person
        "people_sharing": schedule.customer_product.people_sharing,  # the default
        "people_count": dose.people_count if dose else schedule.customer_product.people_sharing,
        "total_quantity": str(schedule.quantity_per_dose * (dose.people_count if dose else schedule.customer_product.people_sharing)),
        "unit": schedule.customer_product.product.consumption_unit,
        "consumption_date": day,
        "status": dose.status if dose else "PENDING",
    }


def staff_dose_payload(dose):
    return {
        "id": str(dose.pk),
        "schedule_id": str(dose.schedule_id),
        "product": dose.schedule.customer_product.product.name,
        "consumption_date": dose.consumption_date,
        "status": dose.status,
        "quantity": str(dose.quantity),                            # the total taken from stock
        "people_count": dose.people_count,
        "unit": dose.unit,
        "shortfall_quantity": str(dose.shortfall_quantity),          # staff only: the customer never sees this
        "consumed_at": dose.consumed_at,
        "last_reported_at": dose.last_reported_at,
        "verified": dose.verified_at is not None,
    }