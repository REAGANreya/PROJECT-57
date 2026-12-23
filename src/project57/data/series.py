"""Price series. One series = one (market, commodity, price type).

A series stores only RECORDED months. Missing months are simply absent: they are
never filled, interpolated or invented here. Retail and Wholesale are separate
series, and every series has exactly one unit (the original unit is kept).
"""

from __future__ import annotations

from bisect import bisect_right
from dataclasses import dataclass, field
from typing import Iterable, NamedTuple

from ..timeutil import format_month
from .loading import DataIntegrityError, PriceRecord


class SeriesKey(NamedTuple):
    market_id: int
    commodity_id: int
    pricetype: str


@dataclass
class Series:
    key: SeriesKey
    market: str
    admin1: str
    commodity: str
    category: str
    unit: str
    values: dict[int, float] = field(default_factory=dict)  # month index -> price (original unit, UGX)
    _months: list[int] | None = field(default=None, repr=False, compare=False)

    @property
    def months(self) -> list[int]:
        if self._months is None:
            self._months = sorted(self.values)
        return self._months

    @property
    def n_records(self) -> int:
        return len(self.values)

    @property
    def first_month(self) -> int:
        return self.months[0]

    @property
    def last_month(self) -> int:
        return self.months[-1]

    def value(self, month: int) -> float | None:
        return self.values.get(month)

    def last_at_or_before(self, month: int) -> int | None:
        """Latest recorded month <= `month`, or None."""
        i = bisect_right(self.months, month)
        return self.months[i - 1] if i else None

    def count_at_or_before(self, month: int) -> int:
        return bisect_right(self.months, month)


def build_series(
    records: Iterable[PriceRecord],
    drop: set[tuple[SeriesKey, int]] | None = None,
) -> dict[SeriesKey, Series]:
    """Group records into series. `drop` removes specific (series, month) records
    (used only to test sensitivity to flagged records; empty by default)."""
    drop = drop or set()
    out: dict[SeriesKey, Series] = {}
    for r in records:
        key = SeriesKey(r.market_id, r.commodity_id, r.pricetype)
        if (key, r.month) in drop:
            continue
        s = out.get(key)
        if s is None:
            s = out[key] = Series(key, r.market, r.admin1, r.commodity, r.category, r.unit)
        elif (s.market, s.commodity, s.unit, s.category) != (r.market, r.commodity, r.unit, r.category):
            raise DataIntegrityError(f"inconsistent attributes within series {key} (row {r.row})")
        if r.month in s.values:
            raise DataIntegrityError(f"duplicate record for series {key} month {format_month(r.month)}")
        s.values[r.month] = r.price
    return out


def internal_gap_lengths(series: Series) -> list[int]:
    """Number of missing months between each pair of consecutive recorded months
    (0 means consecutive months)."""
    m = series.months
    return [b - a - 1 for a, b in zip(m, m[1:])]


def catalog_rows(series_map: dict[SeriesKey, Series], cutoff_month: int) -> list[dict]:
    """One descriptive row per series. `staleness` = months from the last record to the cutoff."""
    rows = []
    for key in sorted(series_map):
        s = series_map[key]
        gaps = internal_gap_lengths(s)
        span = s.last_month - s.first_month + 1
        rows.append({
            "market_id": key.market_id,
            "market": s.market,
            "district": s.admin1,
            "commodity_id": key.commodity_id,
            "commodity": s.commodity,
            "category": s.category,
            "pricetype": key.pricetype,
            "unit": s.unit,
            "n_records": s.n_records,
            "first_month": format_month(s.first_month),
            "last_month": format_month(s.last_month),
            "span_months": span,
            "missing_months_in_span": span - s.n_records,
            "max_internal_gap": max(gaps) if gaps else 0,
            "staleness_months": cutoff_month - s.last_month,
        })
    return rows
