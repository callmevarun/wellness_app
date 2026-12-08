from rest_framework import serializers

from . import services
from .models import CustomerProfile


class MyDetailsSerializer(serializers.Serializer):
    # Only these three can be changed by the customer. Email, role, approval status
    # and coaching mode are deliberately absent, so a request that sends them is ignored.
    first_name = serializers.CharField(max_length=150, required=False)
    last_name = serializers.CharField(max_length=150, required=False)
    phone = serializers.CharField(max_length=25, required=False)

    def validate_phone(self, value):
        try:
            return services.normalize_phone(value)
        except ValueError as exc:
            raise serializers.ValidationError(str(exc))


def details_payload(profile):
    user = profile.user
    return {
        "email": user.email,
        "first_name": user.first_name,
        "last_name": user.last_name,
        "phone": profile.phone,
        "approval_status": profile.approval_status,
        "coaching_mode": profile.coaching_mode,
        "details_complete": services.is_profile_complete(profile),
    }


class StatusChangeSerializer(serializers.Serializer):
    status = serializers.ChoiceField(
        choices=[
            CustomerProfile.ApprovalStatus.APPROVED,
            CustomerProfile.ApprovalStatus.REJECTED,
            CustomerProfile.ApprovalStatus.SUSPENDED,
        ]                                                   # nobody can be moved back to PENDING
    )
    reason = serializers.CharField(max_length=1000, required=False, allow_blank=True, default="")

    def validate(self, attrs):
        needs_reason = {CustomerProfile.ApprovalStatus.REJECTED, CustomerProfile.ApprovalStatus.SUSPENDED}
        if attrs["status"] in needs_reason and not attrs["reason"].strip():
            raise serializers.ValidationError({"reason": "A reason is required to reject or suspend a customer."})
        return attrs


def list_payload(profile):
    user = profile.user
    return {
        "id": str(profile.pk),
        "email": user.email,
        "first_name": user.first_name,
        "last_name": user.last_name,
        "phone": profile.phone,
        "approval_status": profile.approval_status,
        "email_verified": user.email_verified,
        "details_complete": services.is_profile_complete(profile),
        "registered_at": profile.created_at,
    }


def detail_payload(profile):
    history = profile.status_history.select_related("changed_by").order_by("-changed_at")
    return {
        **list_payload(profile),
        "coaching_mode": profile.coaching_mode,
        "status_history": [
            {
                "old_status": row.old_status,
                "new_status": row.new_status,
                "source": row.source,
                "changed_by": row.changed_by.email if row.changed_by else None,
                "changed_at": row.changed_at,
                "reason": row.reason,
            }
            for row in history
        ],
    }