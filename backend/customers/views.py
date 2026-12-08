from django.shortcuts import get_object_or_404
from rest_framework.exceptions import ValidationError
from rest_framework.response import Response
from rest_framework.views import APIView

from accounts.permissions import IsStaffRole
from . import services
from .models import CustomerProfile
from .permissions import IsCustomerWithOpenAccount
from .serializers import (
    MyDetailsSerializer, StatusChangeSerializer, details_payload, detail_payload, list_payload,
)


class MyDetailsView(APIView):
    permission_classes = [IsCustomerWithOpenAccount]    # replaces the stricter default on purpose

    def get(self, request):
        profile = get_object_or_404(CustomerProfile.objects.select_related("user"), user=request.user)
        return Response(details_payload(profile))       # no id in the URL: a customer can only reach their own

    def patch(self, request):
        profile = get_object_or_404(CustomerProfile.objects.select_related("user"), user=request.user)
        serializer = MyDetailsSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        profile = services.update_my_details(profile, **serializer.validated_data)
        return Response(details_payload(profile))


class CustomerListView(APIView):
    permission_classes = [IsStaffRole]

    def get(self, request):
        profiles = CustomerProfile.objects.select_related("user").order_by("created_at")
        wanted = request.query_params.get("status")
        if wanted:
            if wanted not in CustomerProfile.ApprovalStatus.values:
                raise ValidationError({"status": "Not a valid status."})
            profiles = profiles.filter(approval_status=wanted)
        return Response([list_payload(profile) for profile in profiles])


class CustomerDetailView(APIView):
    permission_classes = [IsStaffRole]

    def get(self, request, pk):
        profile = get_object_or_404(CustomerProfile.objects.select_related("user"), pk=pk)
        return Response(detail_payload(profile))


class CustomerStatusView(APIView):
    permission_classes = [IsStaffRole]

    def post(self, request, pk):
        get_object_or_404(CustomerProfile, pk=pk)                  # a clean 404 for an unknown id
        serializer = StatusChangeSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            profile = services.change_customer_status(
                pk,
                serializer.validated_data["status"],
                request.user,                                       # recorded in the history as the staff account
                serializer.validated_data["reason"],
            )
        except services.StatusChangeNotAllowed as exc:
            return Response({"detail": str(exc)}, status=409)       # 409: valid request, but not possible in the current state
        return Response(detail_payload(profile))