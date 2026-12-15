import uuid

from django.db import IntegrityError, transaction
from django.db.models import Q
from django.db.models.functions import Lower
from django.utils import timezone

from customers.models import CustomerProfile
from tracking import alerts
from .models import CustomerProduct, Product, ProductPackage, StockTransaction


class ProductRuleError(Exception):
    """A product change is not allowed; the message says why."""


class ProductNotFound(Exception):
    """Missing, or not this customer's (we never confirm other people's ids). Becomes a 404."""


def _name_taken(name, brand, exclude_pk=None):
    # Same test as the database constraint (case-insensitive), done first so we can give a friendly message
    matches = Product.objects.annotate(n=Lower("name"), b=Lower("brand")).filter(n=name.lower(), b=brand.lower())
    if exclude_pk is not None:
        matches = matches.exclude(pk=exclude_pk)         # editing a product must not clash with itself
    return matches.exists()


def create_product(name, brand, description, packaging_unit, consumption_unit,
                   product_type="OTHER", default_units_per_package=None):
    if _name_taken(name, brand):
        raise ProductRuleError("A product with this name and brand already exists.")
    try:
        with transaction.atomic():                       # inner transaction so a failure doesn't poison the caller's
            return Product.objects.create(
                name=name, brand=brand, description=description,
                packaging_unit=packaging_unit, consumption_unit=consumption_unit,
                product_type=product_type, default_units_per_package=default_units_per_package,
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


# --------------------------------------------------
# ASSIGNING A PRODUCT TO A CUSTOMER
# --------------------------------------------------

def assign_product(customer_id, product_id, staff_user, low_stock_threshold_days=None, people_sharing=None):
    with transaction.atomic():
        # Lock the customer's row so two simultaneous assignments of the same product serialise
        profile = CustomerProfile.objects.select_for_update().filter(pk=customer_id).first()
        if profile is None:
            raise ProductRuleError("Customer not found.")
        if profile.approval_status != CustomerProfile.ApprovalStatus.APPROVED:
            raise ProductRuleError("Products can only be assigned to approved customers.")
        product = Product.objects.filter(pk=product_id).first()
        if product is None:
            raise ProductRuleError("Product not found.")
        if not product.is_active:
            raise ProductRuleError("This product has been retired and cannot be assigned.")
        already = CustomerProduct.objects.filter(customer=profile, product=product).exclude(
            status=CustomerProduct.Status.COMPLETED
        ).exists()
        if already:
            raise ProductRuleError("This customer already has this product.")   # friendly version of the DB constraint
        extra = {}
        if low_stock_threshold_days is not None:
            extra["low_stock_threshold_days"] = low_stock_threshold_days        # otherwise the model default (4)
        if people_sharing is not None:
            extra["people_sharing"] = people_sharing                            # otherwise the model default (1)
        return CustomerProduct.objects.create(customer=profile, product=product, assigned_by=staff_user, **extra)


# --------------------------------------------------
# RECORDING A PURCHASE (a new package + its ledger row)
# --------------------------------------------------

def record_purchase(customer_product_id, units_per_package, purchase_date, staff_user,
                    package_count=1, idempotency_key=None):
    """
    Records a purchase of package_count packages, each holding units_per_package
    consumption units. Every package gets its own PURCHASE ledger row, all in one
    transaction (all or nothing). Returns (packages, created). If the same
    idempotency_key was already used, nothing new is written and the earlier
    packages are returned.
    """
    # One ledger row per package, but the database allows each key only once,
    # so row number i gets its own key derived from the request's key: same request, same keys.
    keys = [uuid.uuid5(idempotency_key, str(i)) if idempotency_key else None for i in range(package_count)]

    with transaction.atomic():
        assignment = (
            CustomerProduct.objects.select_for_update()          # lock: no purchase can race a status change
            .select_related("product")
            .filter(pk=customer_product_id)
            .first()
        )
        if assignment is None:
            raise ProductRuleError("Customer product not found.")

        if idempotency_key is not None:
            earlier = StockTransaction.objects.filter(idempotency_key__in=keys).select_related("package")
            if earlier.exists():                                 # a double click or a retry
                rows = list(earlier)
                same = (
                    len(rows) == package_count
                    and all(r.package.customer_product_id == assignment.pk and r.quantity == units_per_package for r in rows)
                )
                if not same:
                    raise ProductRuleError("That request key was already used for a different purchase.")
                return sorted((r.package for r in rows), key=lambda p: p.created_at), False

        if assignment.status == CustomerProduct.Status.COMPLETED:
            raise ProductRuleError("This product course is completed. Assign the product again to start a new one.")
        if purchase_date > timezone.localdate():
            raise ProductRuleError("The purchase date cannot be in the future.")

        packages = []
        for key in keys:
            package = ProductPackage.objects.create(
                customer_product=assignment,
                packaging_unit=assignment.product.packaging_unit,   # snapshot, so later catalogue edits can't change history
                consumption_unit=assignment.product.consumption_unit,
                original_quantity=units_per_package,
                remaining_quantity=units_per_package,               # a new package is full
                purchase_date=purchase_date,
                recorded_by=staff_user,                             # status defaults to UNOPENED, which the constraint requires
            )
            StockTransaction.objects.create(
                package=package,
                transaction_type=StockTransaction.TransactionType.PURCHASE,
                quantity=units_per_package,                         # positive: stock added
                created_by=staff_user,
                idempotency_key=key,
            )
            packages.append(package)
        alerts.check_customer_product(assignment.pk)   # a purchase that still leaves stock low may need an alert
    return packages, True


def stock_in_hand(assignment):
    """Total of what is left across this customer's packages of the product, in consumption units."""
    from django.db.models import Sum
    total = assignment.packages.aggregate(total=Sum("remaining_quantity"))["total"]
    return total or 0


def set_people_sharing(customer_product_id, people, customer_profile=None):
    """
    Changes the default number of people sharing a product. Past doses keep the
    count they were reported with. Pass customer_profile when a customer is
    asking, so they can only touch their own products.
    """
    with transaction.atomic():
        assignment = CustomerProduct.objects.select_for_update().filter(pk=customer_product_id).first()
        if assignment is None or (customer_profile is not None and assignment.customer_id != customer_profile.pk):
            raise ProductNotFound()                                  # same answer for "missing" and "not yours"
        if assignment.status == CustomerProduct.Status.COMPLETED:
            raise ProductRuleError("This product course is completed.")
        assignment.people_sharing = people
        assignment.save(update_fields=["people_sharing"])
    return assignment


# --------------------------------------------------
# STOCK CORRECTIONS (an ADJUSTMENT row in the ledger, never an edit)
# --------------------------------------------------

def adjust_package(package_id, new_remaining, reason, staff_user):
    """
    Sets what is really left in a package after staff count it. The difference goes in the ledger as an
    ADJUSTMENT with a reason. Returns (package, changed); asking for the balance it already has changes nothing.
    """
    first_look = ProductPackage.objects.filter(pk=package_id).first()
    if first_look is None:
        raise ProductNotFound()
    with transaction.atomic():
        # Same lock order as dose reports (the product row first, then the package), so they cannot deadlock
        assignment = CustomerProduct.objects.select_for_update().get(pk=first_look.customer_product_id)
        package = ProductPackage.objects.select_for_update().get(pk=package_id)
        if new_remaining > package.original_quantity:
            raise ProductRuleError(
                f"A package cannot hold more than it started with ({package.original_quantity}). "
                "If the customer bought more, record a purchase instead."
            )
        change = new_remaining - package.remaining_quantity
        if change == 0:
            return package, False
        StockTransaction.objects.create(
            package=package, transaction_type=StockTransaction.TransactionType.ADJUSTMENT,
            quantity=change, created_by=staff_user, reason=reason,         # positive adds, negative removes
        )
        package.remaining_quantity = new_remaining
        if new_remaining == 0:
            package.status = ProductPackage.Status.EMPTY
        elif not (package.status == ProductPackage.Status.UNOPENED and new_remaining == package.original_quantity):
            package.status = ProductPackage.Status.OPENED                   # anything used or restored counts as opened
        package.save(update_fields=["remaining_quantity", "status", "updated_at"])
        alerts.check_customer_product(assignment.pk)                       # a lower balance may now need an alert
    return package, True


# --------------------------------------------------
# PAUSING, RESUMING AND COMPLETING A PRODUCT
# --------------------------------------------------

ALLOWED_STATUS_MOVES = {
    CustomerProduct.Status.ACTIVE: {CustomerProduct.Status.PAUSED, CustomerProduct.Status.COMPLETED},
    CustomerProduct.Status.PAUSED: {CustomerProduct.Status.ACTIVE, CustomerProduct.Status.COMPLETED},
    CustomerProduct.Status.COMPLETED: set(),                               # finished for good: assign it again for a new course
}


def change_product_status(customer_product_id, new_status):
    """Returns (assignment, changed). Asking for the status it already has changes nothing."""
    today = timezone.localdate()
    with transaction.atomic():
        assignment = CustomerProduct.objects.select_for_update().select_related("product").filter(pk=customer_product_id).first()
        if assignment is None:
            raise ProductNotFound()
        if assignment.status == new_status:
            return assignment, False
        if new_status not in ALLOWED_STATUS_MOVES[assignment.status]:
            raise ProductRuleError("A completed product cannot be changed. Assign it again to start a new course.")
        if new_status == CustomerProduct.Status.COMPLETED:
            assignment.ended_at = timezone.now()
            # Nothing is expected after the course ends: stop running schedules today, drop ones that never started
            assignment.schedules.filter(effective_from__gt=today).delete()
            assignment.schedules.filter(effective_from__lte=today).filter(
                Q(effective_until__isnull=True) | Q(effective_until__gt=today)
            ).update(effective_until=today)
        assignment.status = new_status
        assignment.save(update_fields=["status", "ended_at"])
    return assignment, True