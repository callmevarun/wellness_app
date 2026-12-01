
import uuid

from django.conf import settings
from django.db import models
from django.db.models import Q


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

    unit = models.CharField(max_length=50)

    is_active = models.BooleanField(default=True)

    created_at = models.DateTimeField(auto_now_add=True)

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

    low_stock_threshold_days = models.PositiveSmallIntegerField(
        default=5
    )

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["customer", "product"],
                name="unique_customer_product"
            ),
            models.CheckConstraint(
                condition=Q(low_stock_threshold_days__gt=0),
                name="low_stock_threshold_positive"
            )
        ]

    def __str__(self):
        return f"{self.customer} - {self.product}"


class StockTransaction(models.Model):

    class TransactionType(models.TextChoices):
        PURCHASE = "PURCHASE", "Purchase"
        CONSUMPTION = "CONSUMPTION", "Consumption"
        RETURN = "RETURN", "Return"
        ADJUSTMENT = "ADJUSTMENT", "Adjustment"

    id = models.UUIDField(
        primary_key=True,
        default=uuid.uuid4,
        editable=False
    )

    customer_product = models.ForeignKey(
        CustomerProduct,
        on_delete=models.PROTECT,
        related_name="stock_transactions"
    )

    # A dose may have several transactions if its report is corrected.
    dose_log = models.ForeignKey(
        "tracking.DoseLog",
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="stock_transactions"
    )

    transaction_type = models.CharField(
        max_length=15,
        choices=TransactionType.choices
    )

    # Positive = stock added; negative = stock removed.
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

    # Used by services to prevent duplicate processing.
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
                        quantity__gt=0
                    )
                    | Q(
                        transaction_type="RETURN",
                        quantity__gt=0
                    )
                    | Q(
                        transaction_type="CONSUMPTION",
                        quantity__lt=0
                    )
                    | (
                        Q(transaction_type="ADJUSTMENT")
                        & ~Q(quantity=0)
                    )
                ),
                name="stock_transaction_quantity_valid"
            ),
            models.CheckConstraint(
                condition=(
                    Q(dose_log__isnull=True)
                    | Q(
                        transaction_type__in=[
                            "CONSUMPTION",
                            "ADJUSTMENT"
                        ]
                    )
                ),
                name="dose_stock_transaction_type_valid"
            )
        ]

        indexes = [
            models.Index(
                fields=["customer_product", "created_at"],
                name="stock_customer_date_idx"
            )
        ]

    def __str__(self):
        return (
            f"{self.transaction_type} - "
            f"{self.quantity} - {self.customer_product}"
        )
