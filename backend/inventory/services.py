from django.db import IntegrityError, transaction
from django.db.models.functions import Lower

from .models import Product, ProductPackage


class ProductRuleError(Exception):
    """A product change is not allowed; the message says why."""


def _name_taken(name, brand, exclude_pk=None):
    # Same test as the database constraint (case-insensitive), done first so we can give a friendly message
    matches = Product.objects.annotate(n=Lower("name"), b=Lower("brand")).filter(n=name.lower(), b=brand.lower())
    if exclude_pk is not None:
        matches = matches.exclude(pk=exclude_pk)         # editing a product must not clash with itself
    return matches.exists()


def create_product(name, brand, description, packaging_unit, consumption_unit):
    if _name_taken(name, brand):
        raise ProductRuleError("A product with this name and brand already exists.")
    try:
        with transaction.atomic():                       # inner transaction so a failure doesn't poison the caller's
            return Product.objects.create(
                name=name, brand=brand, description=description,
                packaging_unit=packaging_unit, consumption_unit=consumption_unit,
            )
    except IntegrityError:                               # two staff saving the same product at the same instant
        raise ProductRuleError("A product with this name and brand already exists.")


def update_product(product, **changes):
    """Applies only the fields that were sent."""
    with transaction.atomic():
        product = Product.objects.select_for_update().get(pk=product.pk)   # lock the row while we decide

        units_changing = any(
            field in changes and changes[field] != getattr(product, field)
            for field in ("packaging_unit", "consumption_unit")
        )
        # Packages copy the units when created; changing them later would make old quantities mean something else
        if units_changing and ProductPackage.objects.filter(customer_product__product=product).exists():
            raise ProductRuleError("Units cannot be changed once any package of this product exists. Create a new product instead.")

        new_name = changes.get("name", product.name)
        new_brand = changes.get("brand", product.brand)
        if _name_taken(new_name, new_brand, exclude_pk=product.pk):
            raise ProductRuleError("A product with this name and brand already exists.")

        for field, value in changes.items():
            setattr(product, field, value)
        product.save()                                   # updated_at refreshes automatically
    return product