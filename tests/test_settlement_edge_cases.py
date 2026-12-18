"""Regression tests for settlement input normalization and Decimal edge cases."""
from decimal import Decimal
import unittest

from expense_settlement import calculate_settlement


class SettlementEdgeCaseTests(unittest.TestCase):
    def test_tiny_total_with_unrepresentable_precision_raises_value_error(self):
        with self.assertRaises(ValueError):
            calculate_settlement(Decimal("1e-1000000"), [("A", Decimal("0.00"))])

    def test_tiny_payment_with_unrepresentable_precision_raises_value_error(self):
        with self.assertRaises(ValueError):
            calculate_settlement(
                Decimal("0.00"),
                [("A", Decimal("1e-1000000"))],
            )

    def test_participant_names_are_normalized_consistently(self):
        result = calculate_settlement(
            Decimal("90.00"),
            [
                ("  A  ", Decimal("90.00")),
                (" B ", Decimal("0.00")),
                ("C", Decimal("0.00")),
            ],
        )

        self.assertEqual(
            [participant["name"] for participant in result["participants"]],
            ["A", "B", "C"],
        )
        self.assertEqual(
            result["transfers"],
            [
                {"from": "B", "to": "A", "amount": "30.00"},
                {"from": "C", "to": "A", "amount": "30.00"},
            ],
        )

    def test_names_that_only_differ_by_surrounding_whitespace_are_duplicates(self):
        with self.assertRaises(ValueError):
            calculate_settlement(
                Decimal("10.00"),
                [
                    (" Mim ", Decimal("5.00")),
                    ("mim", Decimal("5.00")),
                ],
            )


if __name__ == "__main__":
    unittest.main()
