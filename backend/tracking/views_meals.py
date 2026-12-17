"""Endpoints for shakes and Afresh. Thin on purpose: the rules live in meals.py."""
from datetime import timedelta

from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework import serializers
from rest_framework.response import Response
from rest_framework.views import APIView

from accounts.permissions import IsStaffRole
from customers.models import CustomerProfile
from inventory.models import CustomerProduct
from . import meals, recipes
from .models import ConsumptionSchedule, MealLog, MealSchedule
from .permissions import IsApprovedCustomer
from .services import REPORT_WINDOW_DAYS, DoseNotFound, DoseRuleError, ScheduleRuleError


class PickSerializer(serializers.Serializer):
    customer_product = serializers.UUIDField()
    quantity = serializers.IntegerField(min_value=1, max_value=10)


class MealReportSerializer(serializers.Serializer):
    schedule_id = serializers.UUIDField()
    consumption_date = serializers.DateField()
    status = serializers.ChoiceField(choices=["CONSUMED", "SKIPPED"])
    picks = PickSerializer(many=True, required=False)
    people_count = serializers.IntegerField(min_value=1, max_value=10, required=False)


class MealCorrectSerializer(MealReportSerializer):
    reason = serializers.CharField(max_length=500)           # staff always say why


class MealScheduleCreateSerializer(serializers.Serializer):
    kind = serializers.ChoiceField(choices=MealSchedule.Kind.choices)
    time_slot = serializers.ChoiceField(choices=ConsumptionSchedule.TimeSlot.choices)
    scheduled_time = serializers.TimeField()
    effective_from = serializers.DateField(required=False)
    effective_until = serializers.DateField(required=False, allow_null=True)
    usually_at_centre = serializers.BooleanField(required=False, default=False)


def schedule_payload(s):
    return {
        "id": str(s.pk), "kind": s.kind, "time_slot": s.time_slot, "scheduled_time": s.scheduled_time.strftime("%H:%M"),
        "usually_at_centre": s.usually_at_centre, "effective_from": str(s.effective_from), "effective_until": None if s.effective_until is None else str(s.effective_until),
    }


def _lines(meal):
    if meal is None:
        return []
    return [
        {"customer_product": str(l.customer_product_id), "product": l.customer_product.product.name,
         "quantity": str(l.quantity)}
        for l in meal.lines.filter(status="CONSUMED").select_related("customer_product__product")
    ]


class MealScheduleListCreateView(APIView):
    permission_classes = [IsStaffRole]

    def get(self, request, customer_id):
        profile = get_object_or_404(CustomerProfile, pk=customer_id)
        rows = MealSchedule.objects.filter(customer=profile).order_by("-effective_from", "scheduled_time")
        return Response([schedule_payload(s) for s in rows])

    def post(self, request, customer_id):
        serializer = MealScheduleCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            schedule = meals.create_meal_schedule(customer_id, **serializer.validated_data)
        except ScheduleRuleError as exc:
            return Response({"detail": str(exc)}, status=409)
        return Response(schedule_payload(schedule), status=201)


class MealScheduleEndView(APIView):
    permission_classes = [IsStaffRole]

    def post(self, request, pk):
        schedule = get_object_or_404(MealSchedule, pk=pk)
        today = timezone.localdate()
        if schedule.effective_until is not None and schedule.effective_until < today:
            return Response({"detail": "This schedule has already ended."}, status=409)
        latest = schedule.logs.order_by("-consumption_date").values_list("consumption_date", flat=True).first()
        end = max(today, latest) if latest else today     # never cut off a day that already has a record
        schedule.effective_until = end
        schedule.save(update_fields=["effective_until"])
        return Response(schedule_payload(schedule))


class MyMealsView(APIView):
    permission_classes = [IsApprovedCustomer]

    def get(self, request):
        profile = request.user.customer_profile
        today = timezone.localdate()
        days = [today, today - timedelta(days=REPORT_WINDOW_DAYS)]
        schedules = list(MealSchedule.objects.filter(customer=profile).order_by("scheduled_time"))
        logs = {(m.schedule_id, m.consumption_date): m for m in MealLog.objects.filter(schedule__in=schedules, consumption_date__in=days)}
        assignments = list(
            CustomerProduct.objects.filter(customer=profile, status=CustomerProduct.Status.ACTIVE)
            .select_related("product").prefetch_related("packages")
        )
        rows = []
        for day in days:
            for s in schedules:
                if not (s.effective_from <= day and (s.effective_until is None or s.effective_until >= day)):
                    continue
                flex_type, flex_total = recipes.FLEXIBLE[s.kind]
                meal = logs.get((s.pk, day))
                rows.append({
                    "schedule_id": str(s.pk), "kind": s.kind, "time_slot": s.time_slot,
                    "scheduled_time": s.scheduled_time.strftime("%H:%M"), "consumption_date": str(day),
                    "usually_at_centre": s.usually_at_centre,
                    "status": "PENDING" if meal is None else meal.status,
                    "people_count": None if meal is None else meal.people_count,
                    # how many people share the kit by default (the highest among the options)
                    "people_default": max([a.people_sharing for a in assignments if a.product.product_type == flex_type] or [1]),
                    "choose_total": flex_total,                       # scoops per person to split across the options
                    "options": [   # the products the customer can choose between today
                        {"customer_product": str(a.pk), "name": a.product.name,
                         "left": str(sum(p.remaining_quantity for p in a.packages.all()))}
                        for a in assignments if a.product.product_type == flex_type
                    ],
                    "lines": _lines(meal),
                })
        return Response(rows)

    def post(self, request):
        serializer = MealReportSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        try:
            meal, changed = meals.report_meal(
                data["schedule_id"], data["consumption_date"], data["status"], request.user, "CUSTOMER",
                picks=[{"customer_product": str(p["customer_product"]), "quantity": p["quantity"]} for p in data.get("picks", [])],
                people_count=data.get("people_count"), customer_profile=request.user.customer_profile,
            )
        except DoseNotFound:
            return Response({"detail": "Not found."}, status=404)
        except DoseRuleError as exc:
            return Response({"detail": str(exc)}, status=409)
        return Response({"status": meal.status, "changed": changed})


class MealCorrectView(APIView):
    permission_classes = [IsStaffRole]

    def post(self, request):
        serializer = MealCorrectSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        try:
            meal, changed = meals.report_meal(
                data["schedule_id"], data["consumption_date"], data["status"], request.user, "STAFF",
                picks=[{"customer_product": str(p["customer_product"]), "quantity": p["quantity"]} for p in data.get("picks", [])],
                people_count=data.get("people_count"), reason=data["reason"],
            )
        except DoseNotFound:
            return Response({"detail": "Not found."}, status=404)
        except DoseRuleError as exc:
            return Response({"detail": str(exc)}, status=409)
        return Response({"status": meal.status, "changed": changed})