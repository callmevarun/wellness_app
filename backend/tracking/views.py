from django.shortcuts import get_object_or_404
from rest_framework.response import Response
from rest_framework.views import APIView

from accounts.permissions import IsStaffRole
from customers.models import CustomerProfile
from inventory.models import CustomerProduct
from . import services
from .models import ConsumptionSchedule, DoseLog, DoseLogHistory
from .permissions import IsApprovedCustomer
from .serializers import (
    DoseCorrectSerializer, DoseReportSerializer, ScheduleCreateSerializer, ScheduleEndSerializer,
    customer_dose_payload, schedule_payload, staff_dose_payload,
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