"""Order totals. All amounts are whole cents."""
from pricing import DISCOUNT_FROM, discount


def subtotal(lines):
    """Add up (price, quantity) lines."""
    return sum(price * quantity for price, quantity in lines)


def total(lines):
    """Return what the customer pays."""
    amount = subtotal(lines)
    if amount >= DISCOUNT_FROM:
        return amount - discount(amount)
    return amount
