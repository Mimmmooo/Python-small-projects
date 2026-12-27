"""Monthly summaries for saved expense calculations."""
from collections import defaultdict
from datetime import datetime
from decimal import Decimal, InvalidOperation


def monthly_totals(entries: list[dict]) -> list[dict]:
    """Group valid history records by calendar month in chronological order."""
    grouped = defaultdict(lambda: {"total": Decimal("0.00"), "count": 0})
    for entry in entries:
        if not isinstance(entry, dict):
            continue
        try:
            recorded_at = datetime.fromisoformat(str(entry.get("timestamp", "")))
            amount = Decimal(str(entry.get("total", "")))
            if not amount.is_finite() or amount < 0:
                continue
        except (TypeError, ValueError, InvalidOperation):
            continue
        month = recorded_at.strftime("%Y-%m")
        grouped[month]["total"] += amount
        grouped[month]["count"] += 1

    summaries = []
    for month in sorted(grouped):
        total = grouped[month]["total"]
        count = grouped[month]["count"]
        summaries.append({
            "month": month,
            "total": f"{total:.2f}",
            "calculations": count,
            "average": f"{total / count:.2f}",
        })
    return summaries


def format_monthly_report(entries: list[dict]) -> str:
    """Format monthly totals as a compact, readable report."""
    summaries = monthly_totals(entries)
    if not summaries:
        return "No valid dated expense calculations found."
    lines = ["MONTHLY EXPENSE SUMMARY", ""]
    for item in summaries:
        lines.append(
            f'{item["month"]}  |  Total: {item["total"]}  |  '
            f'Calculations: {item["calculations"]}  |  Average: {item["average"]}'
        )
    grand_total = sum((Decimal(item["total"]) for item in summaries), Decimal("0.00"))
    count = sum(item["calculations"] for item in summaries)
    lines.extend(["", f"Overall total: {grand_total:.2f}", f"Total calculations: {count}"])
    return "\n".join(lines)
