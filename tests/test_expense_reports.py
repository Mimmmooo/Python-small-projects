"""Tests for monthly expense history reports."""
from decimal import Decimal
import unittest

from expense_reports import format_monthly_report, monthly_totals


class MonthlyExpenseReportTests(unittest.TestCase):
    def test_groups_records_by_month_and_sorts_chronologically(self):
        entries = [
            {"timestamp": "2026-02-02T10:00:00", "total": "30.00"},
            {"timestamp": "2026-01-03T10:00:00", "total": "10.00"},
            {"timestamp": "2026-02-18T10:00:00", "total": "50.00"},
        ]
        self.assertEqual(monthly_totals(entries), [
            {"month": "2026-01", "total": "10.00", "calculations": 1, "average": "10.00"},
            {"month": "2026-02", "total": "80.00", "calculations": 2, "average": "40.00"},
        ])

    def test_ignores_invalid_dates_and_amounts(self):
        entries = [
            {"timestamp": "not-a-date", "total": "10.00"},
            {"timestamp": "2026-01-03T10:00:00", "total": "NaN"},
            {"timestamp": "2026-01-04T10:00:00", "total": "-1.00"},
            {"timestamp": "2026-01-05T10:00:00", "total": "12.50"},
            None,
        ]
        self.assertEqual(monthly_totals(entries), [
            {"month": "2026-01", "total": "12.50", "calculations": 1, "average": "12.50"},
        ])

    def test_empty_history_has_clear_message(self):
        self.assertEqual(format_monthly_report([]), "No valid dated expense calculations found.")

    def test_report_includes_monthly_and_overall_totals(self):
        report = format_monthly_report([
            {"timestamp": "2026-03-01T09:00:00", "total": "15.00"},
            {"timestamp": "2026-03-02T09:00:00", "total": "25.00"},
        ])
        self.assertIn("2026-03  |  Total: 40.00", report)
        self.assertIn("Overall total: 40.00", report)
        self.assertIn("Total calculations: 2", report)


if __name__ == "__main__":
    unittest.main()
