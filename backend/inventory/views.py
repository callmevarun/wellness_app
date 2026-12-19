from django.shortcuts import get_object_or_404
from rest_framework.response import Response
from rest_framework.views import APIView

from accounts.permissions import IsStaffRole
from . import services
from customers.models import CustomerProfile
from tracking.permissions import IsApprovedCustomer
from .models import CustomerProduct, Product
from .serializers import (
    AssignProductSerializer, ProductCreateSerializer, ProductUpdateSerializer, PurchaseSerializer,
    AdjustSerializer, ProductStatusSerializer, SharingSerializer, assignment_payload, package_payload,
    product_payload, stock_card_payload,
)


class ProductListCreateView(APIView):
    permission_classes = [IsStaffRole]                   # only the business staff manage the catalogue

    def get(self, request):
        products = Product.objects.order_by("name", "brand")
        if request.query_params.get("active") == "true":  # ?active=true hides retired products
            products = products.filter(is_active=True)
        return Response([product_payload(p) for p in products])

    def post(self, request):
        serializer = ProductCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            product = services.create_product(**serializer.validated_data)
        except services.ProductRuleError as exc:
            return Response({"detail": str(exc)}, status=409)   # valid request, but clashes with existing data
        return Response(product_payload(product), status=201)


class ProductDetailView(APIView):
    permission_classes = [IsStaffRole]

    def get(self, request, pk):
        return Response(product_payload(get_object_or_404(Product, pk=pk)))

    def patch(self, request, pk):
        product = get_object_or_404(Product, pk=pk)
        serializer = ProductUpdateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            product = services.update_product(product, **serializer.validated_data)
        except services.ProductRuleError as exc:
            return Response({"detail": str(exc)}, status=409)
        return Response(product_payload(product))


class CustomerProductsView(APIView):
    permission_classes = [IsStaffRole]

    def get(self, request, customer_id):
        profile = get_object_or_404(CustomerProfile, pk=customer_id)     # clean 404 for an unknown customer
        rows = list(
            CustomerProduct.objects.filter(customer_id=customer_id)
            .select_related("product")
            .prefetch_related("packages", "schedules")
            .order_by("-assigned_at")
        )
        # Staff see the same "about N days left" the customer sees: reuse the customer's own calculation.
        # A finished (COMPLETED) product has no days left, so it is left out of the calculation.
        cards = {c["customer_product"]: c for c in with_days_left(profile, [a for a in rows if a.status != CustomerProduct.Status.COMPLETED])}
        payload = []
        for a in rows:
            item = assignment_payload(a, with_packages=True)
            card = cards.get(str(a.pk))
            item["days_left"] = card["days_left"] if card else None
            item["days_left_pooled_label"] = card["days_left_pooled_label"] if card else None
            payload.append(item)
        return Response(payload)

    def post(self, request, customer_id):
        serializer = AssignProductSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        try:
            assignment = services.assign_product(
                customer_id, data["product_id"], request.user,
                data.get("low_stock_threshold_days"), data.get("people_sharing"),
            )
        except services.ProductRuleError as exc:
            return Response({"detail": str(exc)}, status=409)
        return Response(assignment_payload(assignment, with_packages=True), status=201)


class PurchaseView(APIView):
    permission_classes = [IsStaffRole]

    def post(self, request, customer_product_id):
        serializer = PurchaseSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        try:
            packages, created = services.record_purchase(
                customer_product_id, data["units_per_package"], data["purchase_date"],
                request.user, data["package_count"], data.get("idempotency_key"),
            )
        except services.ProductRuleError as exc:
            return Response({"detail": str(exc)}, status=409)
        return Response([package_payload(p) for p in packages], status=201 if created else 200)   # 200: a repeat, nothing new written


class StaffSharingView(APIView):
    permission_classes = [IsStaffRole]

    def patch(self, request, pk):
        serializer = SharingSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            assignment = services.set_people_sharing(pk, serializer.validated_data["people_sharing"])
        except services.ProductNotFound:
            return Response({"detail": "Not found."}, status=404)
        except services.ProductRuleError as exc:
            return Response({"detail": str(exc)}, status=409)
        return Response(assignment_payload(assignment))


class MySharingView(APIView):
    permission_classes = [IsApprovedCustomer]

    def patch(self, request, pk):
        serializer = SharingSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            assignment = services.set_people_sharing(
                pk, serializer.validated_data["people_sharing"], customer_profile=request.user.customer_profile,
            )
        except services.ProductNotFound:
            return Response({"detail": "Not found."}, status=404)
        except services.ProductRuleError as exc:
            return Response({"detail": str(exc)}, status=409)
        return Response({"people_sharing": assignment.people_sharing})


def with_days_left(profile, assignments):
    """
    Stock cards plus "about how many days left". Shakes and Afresh use several flavours, so for
    those the estimate is pooled over the whole product type (and says so); other products use their schedule.
    """
    from django.utils import timezone
    from tracking import recipes
    from tracking.estimates import days_left, meal_days_left
    from tracking.models import MealSchedule

    today = timezone.localdate()
    schedules = list(MealSchedule.objects.filter(customer=profile))
    pooled = {}
    for kind in recipes.pooled_types():
        group = [a for a in assignments if a.product.product_type == kind and a.status == CustomerProduct.Status.ACTIVE]
        if group and schedules:
            pooled[kind] = meal_days_left(schedules, group, kind, today)[0]
    cards = []
    for a in assignments:
        card = stock_card_payload(a)
        kind = a.product.product_type
        if kind in pooled and pooled[kind] is not None:
            days, label = pooled[kind], recipes.LABELS[kind]
        else:
            stock = sum((p.remaining_quantity for p in a.packages.all()), 0)
            days, label = days_left(a, stock, today), None
        card["days_left"] = None if days is None else str(days)
        card["days_left_pooled_label"] = label          # set when the number covers every flavour of that type
        cards.append(card)
    return cards


class MyStockView(APIView):
    permission_classes = [IsApprovedCustomer]

    def get(self, request):
        rows = (
            CustomerProduct.objects.filter(customer=request.user.customer_profile)
            .exclude(status=CustomerProduct.Status.COMPLETED)
            .select_related("product")
            .order_by("product__name")
            .prefetch_related("packages", "schedules")
        )
        return Response(with_days_left(request.user.customer_profile, list(rows)))


class AdjustPackageView(APIView):
    permission_classes = [IsStaffRole]

    def post(self, request, pk):
        serializer = AdjustSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        try:
            package, changed = services.adjust_package(pk, data["remaining_quantity"], data["reason"], request.user)
        except services.ProductNotFound:
            return Response({"detail": "Not found."}, status=404)
        except services.ProductRuleError as exc:
            return Response({"detail": str(exc)}, status=409)
        stock = services.stock_in_hand(CustomerProduct.objects.get(pk=package.customer_product_id))
        return Response({"package": package_payload(package), "changed": changed, "stock_in_hand": str(stock)})


class ProductStatusView(APIView):
    permission_classes = [IsStaffRole]

    def post(self, request, pk):
        serializer = ProductStatusSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            assignment, changed = services.change_product_status(pk, serializer.validated_data["status"])
        except services.ProductNotFound:
            return Response({"detail": "Not found."}, status=404)
        except services.ProductRuleError as exc:
            return Response({"detail": str(exc)}, status=409)
        return Response({**assignment_payload(assignment, with_packages=True), "changed": changed})