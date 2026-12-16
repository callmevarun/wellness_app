import uuid

from django.conf import settings
from django.db import models
from django.db.models import F, Q
from django.db.models.functions import Lower  # NEW: SQL LOWER(), for case-insensitive uniqueness


class Product(models.Model):

    id = models.UUIDField(
        primary_key=True,
        default=uuid.uuid4,
        editable=False
    )

    name = models.CharField(max_length=150)

    brand = models.CharField(
        max_length=100,
        blank=True
    )

    description = models.TextField(blank=True)

    # The physical packaging: tub, bottle, box, strip, etc.
    packaging_unit = models.CharField(max_length=50)

    # The unit in which the customer consumes the product:
    # scoop, tablet, sachet, packet, etc.
    # Rule (enforced in the service layer): do not change this once
    # any package of this product exists.
    consumption_unit = models.CharField(max_length=50)

    class ProductType(models.TextChoices):
        # Lets the shake recipe find "the Formula 1 flavours" without guessing from names
        FORMULA_1 = "FORMULA_1", "Formula 1"
        PROTEIN = "PROTEIN", "Protein powder"
        SHAKEMATE = "SHAKEMATE", "Shakemate"
        AFRESH = "AFRESH", "Afresh"
        OTHER = "OTHER", "Other"

    product_type = models.CharField(
        max_length=15,
        choices=ProductType.choices,
        default=ProductType.OTHER,
    )

    # Consumption units in ONE package (60 scoops in a Formula 1 tub). Only a pre-filled
    # suggestion for the purchase form; every package still stores its own real quantity.
    default_units_per_package = models.DecimalField(
        max_digits=10, decimal_places=2, null=True, blank=True,
    )

    is_active = models.BooleanField(default=True)

    created_at = models.DateTimeField(auto_now_add=True)

    updated_at = models.DateTimeField(auto_now=True)  # NEW: refreshed on every save

    class Meta:
        constraints = [
            # NEW: "Aloe" and "aloe" by the same brand cannot both exist
            models.UniqueConstraint(
                Lower("name"),
                Lower("brand"),
                name="unique_product_name_brand"
            )
        ]

    def __str__(self):
        return f"{self.brand} {self.name}".strip()


class CustomerProduct(models.Model):

    class Status(models.TextChoices):
        ACTIVE = "ACTIVE", "Active"
        PAUSED = "PAUSED", "Paused"
        COMPLETED = "COMPLETED", "Completed"

    id = models.UUIDField(
        primary_key=True,
        default=uuid.uuid4,
        editable=False
    )

    customer = models.ForeignKey(
        "customers.CustomerProfile",
        on_delete=models.PROTECT,
        related_name="customer_products"
    )

    product = models.ForeignKey(
        Product,
        on_delete=models.PROTECT,
        related_name="customer_assignments"
    )

    assigned_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="product_assignments"
    )

    assigned_at = models.DateTimeField(auto_now_add=True)

    status = models.CharField(
        max_length=15,
        choices=Status.choices,
        default=Status.ACTIVE
    )

    # NEW: when this course of the product finished; set exactly when status is COMPLETED
    ended_at = models.DateTimeField(
        null=True,
        blank=True
    )

    # Notify when estimated stock reaches this many days.
    low_stock_threshold_days = models.PositiveSmallIntegerField(
        default=4
    )

    # NEW: how many people at home share this product. It is the default
    # number for every dose report; each dose stores its own count too.
    people_sharing = models.PositiveSmallIntegerField(
        default=1
    )

    class Meta:
        constraints = [
            # CHANGED (was unique on customer+product for all rows): only one
            # non-completed assignment per customer and product, so a finished
            # product can be assigned again later as a fresh course
            models.UniqueConstraint(
                fields=["customer", "product"],
                condition=~Q(status="COMPLETED"),
                name="unique_open_customer_product"
            ),
            models.CheckConstraint(
                condition=Q(low_stock_threshold_days__gt=0),
                name="low_stock_threshold_positive"
            ),
            # NEW: between 1 and 10 people
            models.CheckConstraint(
                condition=Q(people_sharing__gte=1) & Q(people_sharing__lte=10),
                name="people_sharing_in_range"
            ),
            # NEW: ended_at is set if and only if the assignment is COMPLETED
            models.CheckConstraint(
                condition=(
                    Q(status="COMPLETED", ended_at__isnull=False)
                    | (~Q(status="COMPLETED") & Q(ended_at__isnull=True))
                ),
                name="customer_product_ended_consistent"
            ),
        ]

    def __str__(self):
        return f"{self.customer} - {self.product}"


class ProductPackage(models.Model):
    """
    Represents one physical package owned by a customer.

    Example:
    One tub containing 30 scoops.
    One bottle containing 60 tablets.
    One box containing 20 sachets.

    Stock rule: the StockTransaction ledger is the source of truth.
    remaining_quantity is a cache of the sum of this package's
    transactions, updated in the same database transaction as each
    ledger row, under a row lock. Creating a package also writes an
    initial PURCHASE transaction equal to original_quantity.
    """

    class Status(models.TextChoices):
        UNOPENED = "UNOPENED", "Unopened"
        OPENED = "OPENED", "Opened"
        EMPTY = "EMPTY", "Empty"

    id = models.UUIDField(
        primary_key=True,
        default=uuid.uuid4,
        editable=False
    )

    customer_product = models.ForeignKey(
        CustomerProduct,
        on_delete=models.PROTECT,
        related_name="packages"
    )

    # Snapshot the packaging and consumption units.
    # These preserve historical meaning if the Product
    # catalogue is changed later.
    packaging_unit = models.CharField(max_length=50)
    consumption_unit = models.CharField(max_length=50)

    # Original number of consumption units in this package.
    original_quantity = models.DecimalField(
        max_digits=10,
        decimal_places=2
    )

    # Current number of consumption units remaining (cache of the ledger sum).
    remaining_quantity = models.DecimalField(
        max_digits=10,
        decimal_places=2
    )

    purchase_date = models.DateField()

    status = models.CharField(
        max_length=10,
        choices=Status.choices,
        default=Status.UNOPENED
    )

    recorded_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="recorded_product_packages"
    )

    created_at = models.DateTimeField(auto_now_add=True)

    updated_at = models.DateTimeField(auto_now=True)  # NEW: the cache changes, so track when

    class Meta:
        constraints = [
            models.CheckConstraint(
                condition=Q(original_quantity__gt=0),
                name="package_original_quantity_positive"
            ),
            models.CheckConstraint(
                condition=(
                    Q(remaining_quantity__gte=0)
                    & Q(remaining_quantity__lte=F("original_quantity"))
                ),
                name="package_remaining_quantity_valid"
            ),
            models.CheckConstraint(
                condition=(
                    Q(
                        status="UNOPENED",
                        remaining_quantity=F("original_quantity")
                    )
                    | Q(
                        status="OPENED",
                        remaining_quantity__gt=0
                    )
                    | Q(
                        status="EMPTY",
                        remaining_quantity=0
                    )
                ),
                name="package_status_quantity_valid"
            )
        ]

        indexes = [
            models.Index(
                fields=["customer_product", "purchase_date"],
                name="package_customer_date_idx"
            )
        ]

    def __str__(self):
        return (
            f"{self.customer_product} - "
            f"{self.remaining_quantity} "
            f"{self.consumption_unit} remaining"
        )


class StockTransaction(models.Model):

    class TransactionType(models.TextChoices):
        PURCHASE = "PURCHASE", "Purchase"
        CONSUMPTION = "CONSUMPTION", "Consumption"
        REVERSAL = "REVERSAL", "Reversal"      # CHANGED: replaces RETURN; cancels a consumption
        ADJUSTMENT = "ADJUSTMENT", "Adjustment"

    id = models.UUIDField(
        primary_key=True,
        default=uuid.uuid4,
        editable=False
    )

    # Every stock transaction belongs to one physical package.
    # Its customer and product can be accessed through this relation.
    package = models.ForeignKey(
        ProductPackage,
        on_delete=models.PROTECT,
        related_name="stock_transactions"
    )

    # A dose may have several transactions: one per package it draws from,
    # plus reversals if its report is corrected.
    dose_log = models.ForeignKey(
        "tracking.DoseLog",
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="stock_transactions"
    )

    # NEW: for a REVERSAL, the consumption row it cancels. One-to-one means a
    # consumption can be reversed at most once. (The service must also check
    # that the reversal's package and quantity mirror the original.)
    reversal_of = models.OneToOneField(
        "self",
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="reversed_by"
    )

    transaction_type = models.CharField(
        max_length=15,
        choices=TransactionType.choices
    )

    # Always measured in the package's consumption unit.
    # Positive = stock added.
    # Negative = stock removed.
    quantity = models.DecimalField(
        max_digits=10,
        decimal_places=2
    )

    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="stock_transactions"
    )

    created_at = models.DateTimeField(auto_now_add=True)

    reason = models.TextField(blank=True)

    # Prevent duplicate processing of the same operation.
    idempotency_key = models.UUIDField(
        unique=True,
        null=True,
        blank=True
    )

    class Meta:
        constraints = [
            models.CheckConstraint(
                condition=(
                    Q(
                        transaction_type="PURCHASE",
                        quantity__gt=0,
                        dose_log__isnull=True,
                        reversal_of__isnull=True
                    )
                    | Q(
                        transaction_type="CONSUMPTION",
                        quantity__lt=0,
                        dose_log__isnull=False,
                        reversal_of__isnull=True
                    )
                    | Q(
                        transaction_type="REVERSAL",
                        quantity__gt=0,
                        dose_log__isnull=False,
                        reversal_of__isnull=False
                    )
                    | (
                        Q(transaction_type="ADJUSTMENT")
                        & ~Q(quantity=0)
                        & Q(reversal_of__isnull=True)
                    )
                ),
                name="stock_transaction_valid"
            ),
            # NEW: every adjustment must explain itself
            models.CheckConstraint(
                condition=~Q(transaction_type="ADJUSTMENT") | ~Q(reason=""),
                name="adjustment_requires_reason"
            ),
        ]

        indexes = [
            models.Index(
                fields=["package", "created_at"],
                name="stock_package_date_idx"
            )
        ]

    # NEW: the ledger is append-only; refuse to modify an existing row
    def save(self, *args, **kwargs):
        if not self._state.adding:
            raise ValueError("Stock transactions are immutable; create a new one instead")
        super().save(*args, **kwargs)

    def __str__(self):
        return (
            f"{self.transaction_type} - "
            f"{self.quantity} - {self.package}"
        )