from decimal import Decimal

from rest_framework import serializers


class ProductCreateSerializer(serializers.Serializer):
    # CharField strips spaces and rejects blank text by default, so "   " is refused
    name = serializers.CharField(max_length=150)
    brand = serializers.CharField(max_length=100, required=False, allow_blank=True, default="")
    description = serializers.CharField(required=False, allow_blank=True, default="")
    packaging_unit = serializers.CharField(max_length=50)       # e.g. tub, bottle, box
    consumption_unit = serializers.CharField(max_length=50)     # e.g. scoop, tablet, sachet


class ProductUpdateSerializer(serializers.Serializer):
    # Same fields, all optional: a PATCH sends only what changes
    name = serializers.CharField(max_length=150, required=False)
    brand = serializers.CharField(max_length=100, required=False, allow_blank=True)
    description = serializers.CharField(required=False, allow_blank=True)
    packaging_unit = serializers.CharField(max_length=50, required=False)
    consumption_unit = serializers.CharField(max_length=50, required=False)
    is_active = serializers.BooleanField(required=False)         # the only way to "remove" a product


def product_payload(product):
    return {
        "id": str(product.pk),
        "name": product.name,
        "brand": product.brand,
        "description": product.description,
        "packaging_unit": product.packaging_unit,
        "consumption_unit": product.consumption_unit,
        "is_active": product.is_active,
        "created_at": product.created_at,
        "updated_at": product.updated_at,
    }


class AssignProductSerializer(serializers.Serializer):
    product_id = serializers.UUIDField()
    low_stock_threshold_days = serializers.IntegerField(required=False, min_value=1, max_value=60)


class PurchaseSerializer(serializers.Serializer):
    # max_digits/decimal_places match the database column, so an oversized number is a clean 400, not a crash
    package_count = serializers.IntegerField(min_value=1, max_value=20, default=1)      # how many tubs/bottles/boxes
    units_per_package = serializers.DecimalField(                                       # e.g. scoops in ONE tub
        max_digits=10, decimal_places=2, min_value=Decimal("0.01"),
    )
    purchase_date = serializers.DateField()
    idempotency_key = serializers.UUIDField(required=False)       # the frontend makes one per form submit


def package_payload(package):
    return {
        "id": str(package.pk),
        "packaging_unit": package.packaging_unit,
        "consumption_unit": package.consumption_unit,
        "original_quantity": str(package.original_quantity),      # strings keep decimals exact in JSON
        "remaining_quantity": str(package.remaining_quantity),
        "purchase_date": package.purchase_date,
        "status": package.status,
    }


def assignment_payload(assignment, with_packages=False):
    from .services import stock_in_hand
    data = {
        "id": str(assignment.pk),
        "product": product_payload(assignment.product),
        "status": assignment.status,
        "assigned_at": assignment.assigned_at,
        "low_stock_threshold_days": assignment.low_stock_threshold_days,
        "stock_in_hand": str(stock_in_hand(assignment)),
    }
    if with_packages:
        data["packages"] = [package_payload(p) for p in assignment.packages.order_by("purchase_date", "created_at")]
    return data