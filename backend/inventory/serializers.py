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