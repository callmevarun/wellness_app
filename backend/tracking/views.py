from django.shortcuts import get_object_or_404
from rest_framework.response import Response
from rest_framework.views import APIView

from accounts.permissions import IsStaffRole
from inventory.models import CustomerProduct
from . import services
from .models import ConsumptionSchedule
from .serializers import ScheduleCreateSerializer, ScheduleEndSerializer, schedule_payload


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