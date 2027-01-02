"""Discount rule. All amounts are whole cents."""
DISCOUNT_FROM = 10000
DISCOUNT_PERCENT = 10


def discount(amount):
    """Return the discount for an order amount."""
    if amount >= DISCOUNT_FROM:
        return amount * DISCOUNT_PERCENT // 100
    return 0
