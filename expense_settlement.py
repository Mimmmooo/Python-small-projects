"""Fair expense settlement for groups with unequal payments."""
from __future__ import annotations

from decimal import Decimal, InvalidOperation, localcontext

from rent_calculator import split_expenses


def _validate_money(value: Decimal, label: str) -> Decimal:
    """Validate a bounded, finite amount with at most two decimal places."""
    cent = Decimal("0.01")
    maximum = Decimal("999999999999.99")
    if not isinstance(value, Decimal) or not value.is_finite() or value < 0 or value > maximum:
        raise ValueError(
            f"{label} must be a finite amount between 0 and 999,999,999,999.99."
        )
    try:
        with localcontext() as context:
            context.prec = 32
            normalized = value.quantize(cent)
    except InvalidOperation:
        raise ValueError(f"{label} must have at most two decimal places.") from None
    if value != normalized:
        raise ValueError(f"{label} must have at most two decimal places.")
    return normalized


def calculate_settlement(total: Decimal, contributions: list[tuple[str, Decimal]]) -> dict:
    """Return fair shares, net balances, and a minimal repayment list."""
    total = _validate_money(total, "Total")
    if not contributions:
        raise ValueError("Add at least one participant.")
    if len(contributions) > 10000:
        raise ValueError("A maximum of 10,000 participants is supported.")
    if any(not isinstance(name, str) for name, _ in contributions):
        raise ValueError("Participant names must be text.")
    names = [name.strip() for name, _ in contributions]
    if any(not name for name in names):
        raise ValueError("Participant names cannot be empty.")
    if len({name.casefold() for name in names}) != len(names):
        raise ValueError("Participant names must be unique.")

    paid = [_validate_money(amount, "Payments") for _, amount in contributions]
    if sum(paid, Decimal("0.00")) != total:
        raise ValueError("Participant payments must add up exactly to the total expenses.")

    normalized_contributions = list(zip(names, paid))
    shares = split_expenses(total, Decimal("0.00"), Decimal("0.00"), len(contributions))
    balances = [amount - share for amount, share in zip(paid, shares)]
    creditors = [[i, value] for i, value in enumerate(balances) if value > 0]
    debtors = [[i, -value] for i, value in enumerate(balances) if value < 0]
    transfers = []
    ci = di = 0
    while ci < len(creditors) and di < len(debtors):
        amount = min(creditors[ci][1], debtors[di][1])
        transfers.append({
            "from": names[debtors[di][0]],
            "to": names[creditors[ci][0]],
            "amount": f"{amount:.2f}",
        })
        creditors[ci][1] -= amount
        debtors[di][1] -= amount
        if creditors[ci][1] == 0:
            ci += 1
        if debtors[di][1] == 0:
            di += 1

    participants = [
        {
            "name": name,
            "paid": f"{amount:.2f}",
            "share": f"{share:.2f}",
            "net": f"{balance:+.2f}",
        }
        for (name, amount), share, balance in zip(normalized_contributions, shares, balances)
    ]
    return {"participants": participants, "transfers": transfers}
