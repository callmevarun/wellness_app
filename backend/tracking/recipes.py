"""What goes into a shake or an Afresh. Plain data with no imports, so any module can use it."""

# kind -> (product type the customer chooses between, scoops per person)
FLEXIBLE = {"SHAKE": ("FORMULA_1", 3), "AFRESH": ("AFRESH", 2)}

# kind -> {product type: scoops per person}, added automatically when the customer owns that product
FIXED = {"SHAKE": {"PROTEIN": 1, "SHAKEMATE": 2}, "AFRESH": {}}

LABELS = {"FORMULA_1": "Formula 1", "PROTEIN": "Protein powder", "SHAKEMATE": "Shakemate", "AFRESH": "Afresh"}


def per_person(kind, product_type):
    """Scoops of this product type that one person uses in one meal of this kind (0 if it is not an ingredient)."""
    flex_type, flex_total = FLEXIBLE[kind]
    if product_type == flex_type:
        return flex_total
    return FIXED[kind].get(product_type, 0)


def pooled_types():
    """Every product type that appears in some meal."""
    types = {flex for flex, _ in FLEXIBLE.values()}
    for fixed in FIXED.values():
        types |= set(fixed)
    return types