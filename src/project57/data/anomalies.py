"""Flag suspicious records. Records are flagged for investigation, never deleted.

Two simple, transparent rules (thresholds come from the configuration):
  jump          price changed by more than `jump_ratio` (up or down) from the record
                of the immediately preceding month in the same series
  level_outlier price is more than `level_ratio` times above or below the median of
                its own series

A flag means "look at this", not "this is wrong". Every flag starts as 'unresolved'.
"""

from __future__ import annotations

import statistics
from dataclasses import dataclass

from ..timeutil import format_month
from .series import Series, SeriesKey


@dataclass(frozen=True)
class AnomalyFlag:
    key: SeriesKey
    month: int
    price: float
    rule: str
    detail: str
    status: str = "unresolved"

    def to_row(self, series_map: dict[SeriesKey, Series]) -> dict:
        s = series_map[self.key]
        return {
            "market_id": self.key.market_id,
            "market": s.market,
            "commodity_id": self.key.commodity_id,
            "commodity": s.commodity,
            "pricetype": self.key.pricetype,
            "unit": s.unit,
            "month": format_month(self.month),
            "price": self.price,
            "rule": self.rule,
            "detail": self.detail,
            "status": self.status,
        }


def flag_anomalies(
    series_map: dict[SeriesKey, Series], jump_ratio: float, level_ratio: float
) -> list[AnomalyFlag]:
    flags: list[AnomalyFlag] = []
    for key in sorted(series_map):
        s = series_map[key]
        median = statistics.median(s.values.values())
        for month in s.months:
            price = s.values[month]
            if price > median * level_ratio or price < median / level_ratio:
                flags.append(AnomalyFlag(
                    key, month, price, "level_outlier",
                    f"price {price:g} vs series median {median:g} (ratio {price / median:.3g})"))
            prev = s.values.get(month - 1)
            if prev is not None:
                ratio = price / prev
                if ratio > jump_ratio or ratio < 1.0 / jump_ratio:
                    flags.append(AnomalyFlag(
                        key, month, price, "jump",
                        f"{prev:g} in {format_month(month - 1)} -> {price:g} (ratio {ratio:.3g})"))
    return flags


def drop_set(flags: list[AnomalyFlag]) -> set[tuple[SeriesKey, int]]:
    """(series, month) pairs of flagged records, for optional sensitivity runs."""
    return {(f.key, f.month) for f in flags}
