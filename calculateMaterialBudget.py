from decimal import Decimal, InvalidOperation, ROUND_HALF_UP


def calculateAutomaticBudget(price, totalUnits):
    try: quantity = Decimal(str(totalUnits).replace(",", "."))
    except InvalidOperation:
        raise ValueError("Quantity must be a valid number.") from None
    if not quantity.is_finite() or quantity < 0:
        raise ValueError("Quantity must be zero or greater.")
    return int((Decimal(price) * quantity).quantize(
        Decimal("1"), rounding=ROUND_HALF_UP))
