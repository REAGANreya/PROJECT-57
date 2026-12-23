"""Shared test helpers: synthetic records and a repository-root path."""

from __future__ import annotations

import csv
from dataclasses import replace
from pathlib import Path

from project57.data.loading import EXPECTED_COLUMNS, PriceRecord
from project57.timeutil import month_index

ROOT = Path(__file__).resolve().parents[1]
RAW_CSV = ROOT / "wfp_food_prices_uga.csv"
DEFAULT_CONFIG = ROOT / "configs" / "experiment_default.json"


def month(year: int, mon: int) -> int:
    return month_index(year, mon)


def record(row: int = 1, year: int = 2020, mon: int = 1, **overrides) -> PriceRecord:
    base = PriceRecord(
        row=row, date=f"{year:04d}-{mon:02d}-15", month=month_index(year, mon),
        admin1="Lira", admin2="Lira Municipality", market="Lira", market_id=263,
        latitude=2.23, longitude=32.91, category="cereals and tubers", commodity="Maize",
        commodity_id=51, unit="KG", priceflag="actual", pricetype="Retail", currency="UGX",
        price=1000.0, usdprice=0.27,
    )
    return replace(base, **overrides)


def write_csv(records: list[PriceRecord], path: Path) -> None:
    with open(path, "w", newline="", encoding="utf-8") as handle:
        writer = csv.writer(handle)
        writer.writerow(EXPECTED_COLUMNS)
        for r in records:
            writer.writerow([getattr(r, c) for c in EXPECTED_COLUMNS])


def monthly_series_records(prices: dict[int, float], **overrides) -> list[PriceRecord]:
    """Records for one series from {month_index: price}."""
    out = []
    for i, (m, price) in enumerate(sorted(prices.items()), start=1):
        out.append(record(row=i, year=m // 12, mon=m % 12 + 1, price=price, **overrides))
    return out
