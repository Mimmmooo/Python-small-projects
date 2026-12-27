"""Helpers for comparing two periodic-table element records."""
from __future__ import annotations

from typing import Any


def _display(value: Any) -> str:
    """Format a property for a compact comparison table."""
    return "Not available" if value is None else str(value)


def compare_elements(first: dict[str, Any], second: dict[str, Any]) -> list[dict[str, str]]:
    """Return matching properties for two element-data dictionaries."""
    if not isinstance(first, dict) or not isinstance(second, dict):
        raise ValueError("Both elements must be provided as dictionaries.")
    fields = (
        ("Atomic number", "atomic_number"),
        ("Symbol", "symbol"),
        ("Name", "name"),
        ("Atomic mass (u)", "atomic_mass_u"),
        ("Density (g/cm³)", "density_g_cm3"),
    )
    missing = [key for _, key in fields if key not in first or key not in second]
    if missing:
        raise ValueError("Element data is missing required comparison properties.")
    return [
        {"property": label, "first": _display(first[key]), "second": _display(second[key])}
        for label, key in fields
    ]
