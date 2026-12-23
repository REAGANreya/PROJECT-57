"""Month arithmetic. A month is an integer: year * 12 + (month - 1)."""

from __future__ import annotations

import re

_DATE = re.compile(r"^(\d{4})-(\d{2})-(\d{2})$")
_MONTH = re.compile(r"^(\d{4})-(\d{2})$")


def month_index(year: int, month: int) -> int:
    if not 1 <= month <= 12:
        raise ValueError(f"month out of range: {month}")
    return year * 12 + month - 1


def parse_iso_date(text: str) -> tuple[int, int, int]:
    """Strict YYYY-MM-DD parser. Raises ValueError for anything else."""
    match = _DATE.match(text)
    if not match:
        raise ValueError(f"not an ISO date (YYYY-MM-DD): {text!r}")
    year, month, day = (int(g) for g in match.groups())
    if not 1 <= month <= 12 or not 1 <= day <= 31:
        raise ValueError(f"invalid date: {text!r}")
    return year, month, day


def month_from_date(text: str) -> int:
    year, month, _ = parse_iso_date(text)
    return month_index(year, month)


def parse_month(text: str) -> int:
    """Parse 'YYYY-MM' into a month index."""
    match = _MONTH.match(text)
    if not match:
        raise ValueError(f"not a month (YYYY-MM): {text!r}")
    return month_index(int(match.group(1)), int(match.group(2)))


def format_month(index: int) -> str:
    return f"{index // 12:04d}-{index % 12 + 1:02d}"
