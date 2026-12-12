from django.shortcuts import get_object_or_404
from rest_framework.response import Response
from rest_framework.views import APIView

from accounts.permissions import IsStaffRole
from customers.models import CustomerProfile, WellnessGoal
from inventory.models import CustomerProduct
from . import profile as profile_page
from . import services
from .models import ConsumptionSchedule, DoseLog, DoseLogHistory, WeightRecord
from .permissions import IsApprovedCustomer
from .serializers import (
    DoseCorrectSerializer, DoseReportSerializer, GoalCreateSerializer, GoalStatusSerializer,
    ScheduleCreateSerializer, ScheduleEndSerializer, WeightCorrectSerializer, WeightCreateSerializer,
    customer_dose_payload, goal_payload, schedule_payload, staff_dose_payload, weight_payload,
    weight_summary_payload,
)


class ScheduleListCreateView(APIView):
    permission_classes = [IsStaffRole]

    def get(self, request, customer_product_id):
        get_object_or_404(CustomerProduct, pk=customer_product_id)
        rows = (
            ConsumptionSchedule.objects.filter(customer_product_id=customer_product_id)
            .select_related("customer_product__product")
            .order_by("-effective_from", "scheduled_time")
        )
        return Response([schedule_payload(s) for s in rows])

    def post(self, request, customer_product_id):
        serializer = ScheduleCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            schedule = services.create_schedule(customer_product_id, **serializer.validated_data)
        except services.ScheduleRuleError as exc:
            return Response({"detail": str(exc)}, status=409)
        schedule = ConsumptionSchedule.objects.select_related("customer_product__product").get(pk=schedule.pk)
        return Response(schedule_payload(schedule), status=201)


class ScheduleDetailView(APIView):
    permission_classes = [IsStaffRole]

    def delete(self, request, pk):
        try:
            services.delete_schedule(pk)
        except services.ScheduleRuleError as exc:
            return Response({"detail": str(exc)}, status=409)
        return Response(status=204)


class ScheduleEndView(APIView):
    permission_classes = [IsStaffRole]

    def post(self, request, pk):
        serializer = ScheduleEndSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            schedule = services.end_schedule(pk, serializer.validated_data.get("effective_until"))
        except services.ScheduleRuleError as exc:
            return Response({"detail": str(exc)}, status=409)
        schedule = ConsumptionSchedule.objects.select_related("customer_product__product").get(pk=schedule.pk)
        return Response(schedule_payload(schedule))


class MyDosesView(APIView):
    permission_classes = [IsApprovedCustomer]

    def get(self, request):
        rows = services.customer_dose_list(request.user.customer_profile)
        return Response([customer_dose_payload(schedule, day, dose) for schedule, day, dose in rows])

    def post(self, request):
        serializer = DoseReportSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        try:
            dose, changed = services.set_dose_status(
                data["schedule_id"], data["consumption_date"], data["status"], request.user,
                DoseLogHistory.Source.CUSTOMER, customer_profile=request.user.customer_profile,
                people_count=data.get("people_count"),
            )
        except services.DoseNotFound:
            return Response({"detail": "Not found."}, status=404)
        except services.DoseRuleError as exc:
            return Response({"detail": str(exc)}, status=409)
        return Response({"status": dose.status, "changed": changed})


class StaffDoseCorrectView(APIView):
    permission_classes = [IsStaffRole]

    def post(self, request):
        serializer = DoseCorrectSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        try:
            dose, _ = services.set_dose_status(
                data["schedule_id"], data["consumption_date"], data["status"], request.user,
                DoseLogHistory.Source.STAFF, reason=data["reason"], people_count=data.get("people_count"),
            )
        except services.DoseNotFound:
            return Response({"detail": "Not found."}, status=404)
        except services.DoseRuleError as exc:
            return Response({"detail": str(exc)}, status=409)
        dose = DoseLog.objects.select_related("schedule__customer_product__product").get(pk=dose.pk)
        return Response(staff_dose_payload(dose))


class CustomerDoseHistoryView(APIView):
    permission_classes = [IsStaffRole]

    def get(self, request, customer_id):
        get_object_or_404(CustomerProfile, pk=customer_id)
        doses = (
            DoseLog.objects.filter(schedule__customer_product__customer_id=customer_id)
            .select_related("schedule__customer_product__product")
            .order_by("-consumption_date", "-schedule__scheduled_time")[:200]    # a sensible ceiling for now
        )
        return Response([staff_dose_payload(d) for d in doses])


class CustomerWeightsView(APIView):
    permission_classes = [IsStaffRole]

    def get(self, request, customer_id):
        profile = get_object_or_404(CustomerProfile, pk=customer_id)
        records = (
            WeightRecord.objects.filter(customer=profile).select_related("corrected_by")   # one query, not one per row
            .order_by("-recorded_at", "-created_at")
        )
        return Response({
            "summary": weight_summary_payload(services.weight_summary(profile)),
            "records": [weight_payload(r, staff_view=True) for r in records],      # every record, corrected ones flagged
        })

    def post(self, request, customer_id):
        serializer = WeightCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        try:
            record = services.record_weight(
                customer_id, data["weight_kg"], request.user, data.get("recorded_at"), data["notes"],
            )
        except services.WeightRuleError as exc:
            return Response({"detail": str(exc)}, status=409)
        return Response(weight_payload(record, staff_view=True), status=201)


class WeightCorrectView(APIView):
    permission_classes = [IsStaffRole]

    def post(self, request, pk):
        serializer = WeightCorrectSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        try:
            record = services.correct_weight(pk, data["weight_kg"], data["note"], request.user, data.get("recorded_at"))
        except services.WeightRuleError as exc:
            return Response({"detail": str(exc)}, status=409)
        return Response(weight_payload(record, staff_view=True), status=201)


class GoalListCreateView(APIView):
    permission_classes = [IsStaffRole]

    def get(self, request, customer_id):
        get_object_or_404(CustomerProfile, pk=customer_id)
        goals = WellnessGoal.objects.filter(customer_id=customer_id).order_by("-created_at")
        return Response([goal_payload(g) for g in goals])

    def post(self, request, customer_id):
        serializer = GoalCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        try:
            goal = services.create_goal(
                customer_id, data["goal_type"], request.user, data.get("start_weight"), data.get("target_weight"),
                data.get("start_date"), data.get("target_date"),
            )
        except services.WeightRuleError as exc:
            return Response({"detail": str(exc)}, status=409)
        return Response(goal_payload(goal), status=201)


class GoalStatusView(APIView):
    permission_classes = [IsStaffRole]

    def post(self, request, pk):
        serializer = GoalStatusSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            goal = services.finish_goal(pk, serializer.validated_data["status"])
        except services.WeightRuleError as exc:
            return Response({"detail": str(exc)}, status=409)
        return Response(goal_payload(goal))


class MyWeightsView(APIView):
    permission_classes = [IsApprovedCustomer]

    def get(self, request):
        profile = request.user.customer_profile
        records = services.effective_weights(profile).order_by("-recorded_at", "-created_at")
        return Response({
            "summary": weight_summary_payload(services.weight_summary(profile)),
            "records": [weight_payload(r) for r in records],                       # real history only, no correction trail
        })


class CustomerProfileView(APIView):
    permission_classes = [IsStaffRole]

    def get(self, request, customer_id):
        profile = get_object_or_404(CustomerProfile.objects.select_related("user"), pk=customer_id)
        return Response(profile_page.build_profile(profile))