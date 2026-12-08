"""Tests for flexible expense categories and CLI-compatible parsing."""
from decimal import Decimal
import unittest

from expense_categories import (
    expense_data_by_category,
    expense_report_by_category,
    normalize_expenses,
    parse_category_expense,
)


class ExpenseCategoryTests(unittest.TestCase):
    def test_multiple_custom_categories_split_exactly(self):
        result = expense_data_by_category(
            [
                ("Rent", Decimal("6000.00")),
                ("Internet", Decimal("1200.00")),
                ("Gas", Decimal("300.01")),
                ("Water", Decimal("99.99")),
            ],
            3,
            ["A", "B", "C"],
        )
        self.assertEqual(result["total"], "7600.00")
        self.assertEqual(result["shares"], ["2533.34", "2533.33", "2533.33"])
        self.assertEqual(
            [row["name"] for row in result["categories"]],
            ["Rent", "Internet", "Gas", "Water"],
        )

    def test_category_names_are_trimmed_and_case_insensitive_unique(self):
        self.assertEqual(
            normalize_expenses([(" Internet ", Decimal("10.00"))]),
            [("Internet", Decimal("10.00"))],
        )
        with self.assertRaisesRegex(ValueError, "duplicated"):
            normalize_expenses([
                ("Internet", Decimal("10.00")),
                (" internet ", Decimal("2.00")),
            ])

    def test_rejects_invalid_names_amounts_and_precision(self):
        invalid = [
            [("", Decimal("1.00"))],
            [("X" * 61, Decimal("1.00"))],
            [("Rent", Decimal("-1.00"))],
            [("Rent", Decimal("1.001"))],
            [("Rent", Decimal("NaN"))],
            [("Rent", Decimal("Infinity"))],
        ]
        for expenses in invalid:
            with self.subTest(expenses=expenses):
                with self.assertRaises(ValueError):
                    normalize_expenses(expenses)

    def test_rejects_empty_and_excessive_category_lists(self):
        with self.assertRaises(ValueError):
            normalize_expenses([])
        with self.assertRaises(ValueError):
            normalize_expenses([
                (f"Category {index}", Decimal("0.00"))
                for index in range(101)
            ])

    def test_combined_total_cannot_exceed_supported_money_limit(self):
        with self.assertRaisesRegex(ValueError, "Combined expenses"):
            normalize_expenses([
                ("A", Decimal("999999999999.99")),
                ("B", Decimal("0.01")),
            ])

    def test_cli_category_argument(self):
        self.assertEqual(
            parse_category_expense(" Internet=850.50 "),
            ("Internet", Decimal("850.50")),
        )
        for value in ("Internet", "=10", "Gas=", "Gas=abc"):
            with self.subTest(value=value):
                with self.assertRaises(ValueError):
                    parse_category_expense(value)

    def test_report_includes_every_category_and_currency(self):
        report = expense_report_by_category(
            [("Rent", Decimal("100.00")), ("Internet", Decimal("50.00"))],
            2,
            currency="BDT",
        )
        self.assertIn("Rent", report)
        self.assertIn("Internet", report)
        self.assertIn("150.00 BDT", report)
        self.assertIn("75.00 BDT", report)


    def test_rejects_invalid_participant_count_and_names(self):
        for people in (0, -1, 1.5, True, 10001):
            with self.subTest(people=people):
                with self.assertRaises(ValueError):
                    expense_data_by_category([("Rent", Decimal("10.00"))], people)
        invalid_names = [["A", "a"], ["A", ""], ["A" * 61, "B"], ["A"]]
        for names in invalid_names:
            with self.subTest(names=names):
                with self.assertRaises(ValueError):
                    expense_data_by_category(
                        [("Rent", Decimal("10.00"))], 2, names
                    )

    def test_existing_cli_accepts_repeatable_custom_expenses(self):
        import contextlib
        import io
        import json
        from rent_calculator import main

        output = io.StringIO()
        with contextlib.redirect_stdout(output):
            status = main([
                "--rent", "100", "--food", "20", "--electricity", "10",
                "--people", "2", "--expense", "Internet=50",
                "--expense", "Gas=20", "--json",
            ])
        self.assertEqual(status, 0)
        data = json.loads(output.getvalue())
        self.assertEqual(data["total"], "200.00")
        self.assertEqual(data["rent"], "100.00")
        self.assertEqual(
            data["categories"][-2:],
            [
                {"name": "Internet", "amount": "50.00"},
                {"name": "Gas", "amount": "20.00"},
            ],
        )

    def test_original_json_fields_remain_available(self):
        result = expense_data_by_category(
            [
                ("Rent", Decimal("100.00")),
                ("Food", Decimal("20.00")),
                ("Electricity", Decimal("10.00")),
                ("Internet", Decimal("5.00")),
            ],
            1,
        )
        self.assertEqual(result["rent"], "100.00")
        self.assertEqual(result["food"], "20.00")
        self.assertEqual(result["electricity"], "10.00")
        self.assertEqual(result["total"], "135.00")


if __name__ == "__main__":
    unittest.main()
