from rest_framework.response import Response
from rest_framework.views import APIView

from . import services
from .models import Notification
from .permissions import CanReadOwnNotifications

DEFAULT_LIMIT = 50
MAX_LIMIT = 100


def notification_payload(n):
    return {
        "id": str(n.pk),
        "title": n.title,
        "message": n.message,
        "notification_type": n.notification_type,
        "related_object_type": n.related_object_type,
        "related_object_id": str(n.related_object_id) if n.related_object_id else None,
        "is_read": n.is_read,
        "read_at": n.read_at,
        "created_at": n.created_at,
    }


class NotificationListView(APIView):
    permission_classes = [CanReadOwnNotifications]

    def get(self, request):
        rows = Notification.objects.filter(user=request.user)          # only ever the caller's own
        if request.query_params.get("unread") == "true":
            rows = rows.filter(is_read=False)
        try:
            limit = min(max(int(request.query_params.get("limit", DEFAULT_LIMIT)), 1), MAX_LIMIT)
        except ValueError:
            limit = DEFAULT_LIMIT
        return Response([notification_payload(n) for n in rows.order_by("-created_at")[:limit]])


class UnreadCountView(APIView):
    permission_classes = [CanReadOwnNotifications]

    def get(self, request):
        return Response({"unread": Notification.objects.filter(user=request.user, is_read=False).count()})


class MarkReadView(APIView):
    permission_classes = [CanReadOwnNotifications]

    def post(self, request, pk):
        notification = services.mark_read(request.user, pk)
        if notification is None:
            return Response({"detail": "Not found."}, status=404)
        return Response(notification_payload(notification))


class MarkAllReadView(APIView):
    permission_classes = [CanReadOwnNotifications]

    def post(self, request):
        return Response({"marked": services.mark_all_read(request.user)})