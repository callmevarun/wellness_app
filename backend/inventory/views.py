from django.shortcuts import get_object_or_404
from rest_framework.response import Response
from rest_framework.views import APIView

from accounts.permissions import IsStaffRole
from . import services
from .models import Product
from .serializers import ProductCreateSerializer, ProductUpdateSerializer, product_payload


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