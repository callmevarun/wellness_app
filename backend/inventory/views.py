from django.shortcuts import get_object_or_404
from rest_framework.response import Response
from rest_framework.views import APIView

from accounts.permissions import IsStaffRole
from . import services
from customers.models import CustomerProfile
from .models import CustomerProduct, Product
from .serializers import (
    AssignProductSerializer, ProductCreateSerializer, ProductUpdateSerializer, PurchaseSerializer,
    assignment_payload, package_payload, product_payload,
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
        get_object_or_404(CustomerProfile, pk=customer_id)         # clean 404 for an unknown customer
        rows = (
            CustomerProduct.objects.filter(customer_id=customer_id)
            .select_related("product")
            .order_by("-assigned_at")
        )
        return Response([assignment_payload(a, with_packages=True) for a in rows])

    def post(self, request, customer_id):
        serializer = AssignProductSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        try:
            assignment = services.assign_product(
                customer_id, data["product_id"], request.user, data.get("low_stock_threshold_days"),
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