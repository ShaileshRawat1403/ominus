import unittest

from cart import subtotal, total
from pricing import discount


class ShopTests(unittest.TestCase):
    def test_subtotal_counts_quantity(self):
        self.assertEqual(subtotal([(250, 3), (100, 1)]), 850)

    def test_small_order_pays_full_price(self):
        self.assertEqual(total([(9999, 1)]), 9999)

    def test_large_order_gets_the_discount(self):
        self.assertEqual(total([(20000, 1)]), 18000)

    def test_order_of_exactly_100_gets_the_discount(self):
        self.assertEqual(total([(5000, 2)]), 9000)

    def test_discount_starts_at_exactly_100(self):
        self.assertEqual(discount(9999), 0)
        self.assertEqual(discount(10000), 1000)


if __name__ == "__main__":
    unittest.main()
