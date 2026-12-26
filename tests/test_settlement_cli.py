"""Tests for the expense settlement command-line interface."""
from contextlib import redirect_stdout
from decimal import Decimal
from io import StringIO
import json
import unittest

from expense_settlement import (
    calculate_settlement,
    format_settlement_report,
    main,
)


class SettlementCliTests(unittest.TestCase):
    def test_cli_prints_a_readable_repayment_plan(self):
        output = StringIO()
        with redirect_stdout(output):
            self.assertEqual(
                main([
                    "--total", "90.00",
                    "--payment", "Ayon=90.00",
                    "--payment", "Mim=0",
                    "--payment", "Rafi=0",
                    "--currency", "BDT",
                ]),
                0,
            )
        report = output.getvalue()
        self.assertIn("Ayon", report)
        self.assertIn("Mim pays Ayon 30.00 BDT", report)
        self.assertIn("Rafi pays Ayon 30.00 BDT", report)

    def test_cli_json_output_is_machine_readable(self):
        output = StringIO()
        with redirect_stdout(output):
            main([
                "--total", "10.00",
                "--payment", "A=10",
                "--payment", "B=0",
                "--json",
            ])
        result = json.loads(output.getvalue())
        self.assertEqual(result["participants"][0]["net"], "+5.00")
        self.assertEqual(result["transfers"], [
            {"from": "B", "to": "A", "amount": "5.00"}
        ])

    def test_cli_rejects_malformed_payment(self):
        with self.assertRaises(SystemExit) as error:
            main(["--total", "10", "--payment", "A:10"])
        self.assertEqual(error.exception.code, 2)

    def test_cli_rejects_payments_that_do_not_match_total(self):
        with self.assertRaises(SystemExit) as error:
            main(["--total", "10", "--payment", "A=9"])
        self.assertEqual(error.exception.code, 2)

    def test_no_repayment_message_for_balanced_contributions(self):
        result = calculate_settlement(
            Decimal("20.00"),
            [("A", Decimal("10.00")), ("B", Decimal("10.00"))],
        )
        self.assertIn(
            "No repayments needed",
            format_settlement_report(result),
        )

    def test_malformed_contribution_shape_raises_value_error(self):
        for contributions in ([("A", Decimal("10")), ("B",)], ["A"]):
            with self.subTest(contributions=contributions):
                with self.assertRaises(ValueError):
                    calculate_settlement(Decimal("10.00"), contributions)


if __name__ == "__main__":
    unittest.main()
