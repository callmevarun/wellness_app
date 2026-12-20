from rest_framework.response import Response
from rest_framework.views import APIView

from . import services
from .models import Notification
from .permissions import CanReadOwnNotifications

DEFAULT_LIMIT = 50
MAX_LIMIT = 100


def customer_ids_for(rows):
    """
    Which customer each alert is about, as {alert id: customer id}. An alert only points at one related object, so:
    a registration or status alert points at the customer's profile (the customer itself), a low-stock alert points at
    a customer's product, and a coaching-mode alert at a request. A few bulk lookups find the customer for the whole
    page of alerts at once, instead of one query per alert. This lets staff jump from an alert to the right customer.
    """
    from customers.models import CoachingModeChangeRequest      # imported here, so this module loads without the other apps
    from inventory.models import CustomerProduct

    wanted = {"CUSTOMER_PRODUCT": set(), "COACHING_MODE_REQUEST": set()}
    for n in rows:
        if n.related_object_id and n.related_object_type in wanted:
            wanted[n.related_object_type].add(n.related_object_id)
    owner = {}                                                   # related object id -> customer id
    if wanted["CUSTOMER_PRODUCT"]:
        owner.update(CustomerProduct.objects.filter(pk__in=wanted["CUSTOMER_PRODUCT"]).values_list("pk", "customer_id"))
    if wanted["COACHING_MODE_REQUEST"]:
        owner.update(CoachingModeChangeRequest.objects.filter(pk__in=wanted["COACHING_MODE_REQUEST"]).values_list("pk", "customer_id"))

    found = {}
    for n in rows:
        if n.related_object_type == "CUSTOMER_PROFILE":
            found[n.pk] = n.related_object_id                    # the profile IS the customer
        elif n.related_object_id in owner:
            found[n.pk] = owner[n.related_object_id]
    return found


def notification_payload(n, customer_ids=None):
    if customer_ids is None:                                     # a single alert (mark-read) looks itself up
        customer_ids = customer_ids_for([n])
    customer_id = customer_ids.get(n.pk)
    return {
        "id": str(n.pk),
        "title": n.title,
        "message": n.message,
        "notification_type": n.notification_type,
        "related_object_type": n.related_object_type,
        "related_object_id": str(n.related_object_id) if n.related_object_id else None,
        "customer_id": str(customer_id) if customer_id else None,       # NEW: the customer this alert is about, if any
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
        page = list(rows.order_by("-created_at")[:limit])
        customer_ids = customer_ids_for(page)                            # one lookup for the whole page
        return Response([notification_payload(n, customer_ids) for n in page])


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