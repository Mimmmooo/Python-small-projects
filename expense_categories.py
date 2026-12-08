"""Flexible category-based household expense splitting."""
from __future__ import annotations

from decimal import Decimal, InvalidOperation, localcontext

CENT = Decimal("0.01")
MAX_AMOUNT = Decimal("999999999999.99")


def normalize_expenses(expenses: list[tuple[str, Decimal]]) -> list[tuple[str, Decimal]]:
    """Validate category names and exact non-negative currency amounts."""
    if not isinstance(expenses, list) or not expenses:
        raise ValueError("Add at least one expense category.")
    if len(expenses) > 100:
        raise ValueError("A maximum of 100 expense categories is supported.")

    normalized = []
    seen = set()
    for index, item in enumerate(expenses, 1):
        if not isinstance(item, (tuple, list)) or len(item) != 2:
            raise ValueError(f"Expense {index} must contain a category name and amount.")
        name, amount = item
        if not isinstance(name, str):
            raise ValueError(f"Expense {index} category name must be text.")
        name = name.strip()
        if not name:
            raise ValueError(f"Expense {index} category name cannot be empty.")
        if len(name) > 60:
            raise ValueError("Category names cannot exceed 60 characters.")
        key = name.casefold()
        if key in seen:
            raise ValueError(f"Expense category {name!r} is duplicated.")
        seen.add(key)
        if not isinstance(amount, Decimal) or not amount.is_finite() or amount < 0:
            raise ValueError(f"Amount for {name} must be a finite, non-negative decimal.")
        try:
            with localcontext() as context:
                context.prec = 32
                rounded = amount.quantize(CENT)
        except InvalidOperation:
            raise ValueError(f"Amount for {name} has unsupported precision.") from None
        if amount != rounded or amount > MAX_AMOUNT:
            raise ValueError(f"Amount for {name} must be at most {MAX_AMOUNT:,.2f} with two decimals.")
        normalized.append((name, rounded))

    with localcontext() as context:
        context.prec = 32
        total = sum((amount for _, amount in normalized), Decimal("0.00"))
    if total > MAX_AMOUNT:
        raise ValueError(f"Combined expenses cannot exceed {MAX_AMOUNT:,.2f}.")
    return normalized


def parse_category_expense(value: str) -> tuple[str, Decimal]:
    """Parse one CLI expense in CATEGORY=AMOUNT form."""
    if not isinstance(value, str) or "=" not in value:
        raise ValueError("Use CATEGORY=AMOUNT for each additional expense.")
    name, raw_amount = value.split("=", 1)
    name = name.strip()
    if not name or not raw_amount.strip():
        raise ValueError("Both category name and amount are required in CATEGORY=AMOUNT.")
    try:
        amount = Decimal(raw_amount.strip())
    except InvalidOperation:
        raise ValueError(f"Invalid amount for category {name!r}.") from None
    return normalize_expenses([(name, amount)])[0]


def expense_data_by_category(
    expenses: list[tuple[str, Decimal]],
    people: int,
    participant_names: list[str] | None = None,
) -> dict:
    """Return category totals and an exact-cent equal split."""
    categories = normalize_expenses(expenses)
    if isinstance(people, bool) or not isinstance(people, int) or not 1 <= people <= 10000:
        raise ValueError("Number of people must be a whole number from 1 to 10,000.")
    if participant_names is None:
        names = [f"Person {index}" for index in range(1, people + 1)]
    else:
        if len(participant_names) != people:
            raise ValueError(f"Provide exactly {people} participant names.")
        names = [name.strip() if isinstance(name, str) else "" for name in participant_names]
        if any(not name for name in names):
            raise ValueError("Participant names must be non-empty text.")
        if any(len(name) > 60 for name in names):
            raise ValueError("Participant names cannot exceed 60 characters.")
        if len({name.casefold() for name in names}) != len(names):
            raise ValueError("Participant names must be unique.")
    total = sum((amount for _, amount in categories), Decimal("0.00"))
    total_cents = int(total * 100)
    base, remainder = divmod(total_cents, people)
    shares = [
        Decimal(base + (1 if index < remainder else 0)) / 100
        for index in range(people)
    ]
    result = {
        "categories": [
            {"name": name, "amount": f"{amount:.2f}"}
            for name, amount in categories
        ],
        "total": f"{total:.2f}",
        "people": people,
        "shares": [f"{share:.2f}" for share in shares],
        "participants": [
            {"name": name, "share": f"{share:.2f}"}
            for name, share in zip(names, shares)
        ],
    }
    # Keep the original JSON keys available for the built-in categories.
    for name, amount in categories:
        if name.casefold() in {"rent", "food", "electricity"}:
            result[name.casefold()] = f"{amount:.2f}"
    return result


def expense_report_by_category(
    expenses: list[tuple[str, Decimal]],
    people: int,
    participant_names: list[str] | None = None,
    currency: str = "",
) -> str:
    """Format a readable report for any number of expense categories."""
    data = expense_data_by_category(expenses, people, participant_names)
    unit = f" {currency.strip()}" if currency and currency.strip() else ""
    lines = ["", "=" * 48, "HOUSEHOLD EXPENSE BREAKDOWN", "=" * 48]
    for category in data["categories"]:
        lines.append(f'{category["name"]:<20}: {Decimal(category["amount"]):>12,.2f}{unit}')
    lines.extend([
        "-" * 48,
        f'{"Total expenses":<20}: {Decimal(data["total"]):>12,.2f}{unit}',
        f'{"Number of people":<20}: {people}',
        "-" * 48,
    ])
    shares = [Decimal(value) for value in data["shares"]]
    if len(set(shares)) == 1:
        lines.append(f"Each person pays : {shares[0]:,.2f}{unit}")
    else:
        for participant in data["participants"]:
            lines.append(f'{participant["name"]} pays : {Decimal(participant["share"]):,.2f}{unit}')
        lines.append("(Remainder cents are assigned in the listed order.)")
    lines.append("=" * 48)
    return "\n".join(lines)
