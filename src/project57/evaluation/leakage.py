"""Leakage guards.

`HistoryView` is the only way evaluation code reads a series. It refuses to
return any month after the information limit (`upper`) and any hidden month, so
a predictor cannot use future records or the answer by accident. The checks below
are also run as tests and as a self-check during every baseline run.
"""

from __future__ import annotations

import re
from bisect import bisect_left, bisect_right
from typing import Callable, Iterable, Sequence

from ..data.series import Series, SeriesKey

# Anything derived from the target must never be a model input.
FEATURE_BLOCKLIST_PATTERNS = (re.compile(r"usd", re.IGNORECASE),)
TARGET_NAMES = {"price", "target", "actual"}


class LeakageError(RuntimeError):
    """A predictor tried to read information it must not have."""


class HistoryView:
    """Read-only, information-limited window onto one series."""

    def __init__(self, series: Series, upper: int | None = None, hidden: Iterable[int] = ()):
        self._series = series
        self.upper = upper
        self.hidden = frozenset(hidden)
        self._visible = [
            m for m in series.months
            if (upper is None or m <= upper) and m not in self.hidden
        ]

    @property
    def n_visible(self) -> int:
        return len(self._visible)

    def value(self, month: int) -> float | None:
        """Recorded price for `month`, or None if there is no record."""
        if self.upper is not None and month > self.upper:
            raise LeakageError(f"month {month} is after the information limit {self.upper}")
        if month in self.hidden:
            raise LeakageError(f"month {month} is hidden")
        return self._series.value(month)

    def last_record_month(self) -> int | None:
        return self._visible[-1] if self._visible else None

    def prev_record_month(self, month: int) -> int | None:
        """Latest visible record strictly before `month`."""
        i = bisect_left(self._visible, month)
        return self._visible[i - 1] if i else None

    def next_record_month(self, month: int) -> int | None:
        """Earliest visible record strictly after `month`."""
        i = bisect_right(self._visible, month)
        return self._visible[i] if i < len(self._visible) else None


def assert_features_allowed(feature_names: Sequence[str]) -> None:
    """Reject features derived from the target (usdprice) or the target itself."""
    for name in feature_names:
        if name.lower() in TARGET_NAMES or any(p.search(name) for p in FEATURE_BLOCKLIST_PATTERNS):
            raise LeakageError(f"feature {name!r} is derived from the target and is not allowed")


def assert_homogeneous(series_map: dict[SeriesKey, Series]) -> None:
    """Each series must hold one price type and one unit, and key and content must agree."""
    for key, s in series_map.items():
        if key.pricetype not in ("Retail", "Wholesale"):
            raise LeakageError(f"series {key} has unexpected price type")
        if s.key != key:
            raise LeakageError(f"series stored under the wrong key: {key}")


def future_invariance_violations(
    predictors: dict[str, Callable[..., float | None]],
    series: Series,
    origin: int,
    target: int,
    call: Callable[[Callable[..., float | None], HistoryView], float | None],
) -> list[str]:
    """Predictions must not change when records after `origin` are altered.

    Builds a copy of the series in which every record after the origin is
    replaced by an absurd value, and compares predictions made through an
    information-limited view of the original and of the altered copy.
    """
    altered = Series(series.key, series.market, series.admin1, series.commodity, series.category, series.unit)
    altered.values = {m: (v if m <= origin else v * 97.0) for m, v in series.values.items()}
    bad = []
    for name, fn in predictors.items():
        a = call(fn, HistoryView(series, upper=origin))
        b = call(fn, HistoryView(altered, upper=origin))
        if a != b:
            bad.append(f"{name}: {a} != {b}")
    return bad


def masked_invariance_violations(
    predictors: dict[str, Callable[..., float | None]],
    series: Series,
    hidden: frozenset[int],
    call: Callable[[Callable[..., float | None], HistoryView], float | None],
) -> list[str]:
    """Predictions must not change when the hidden months' recorded values are altered."""
    altered = Series(series.key, series.market, series.admin1, series.commodity, series.category, series.unit)
    altered.values = {m: (v * 97.0 if m in hidden else v) for m, v in series.values.items()}
    bad = []
    for name, fn in predictors.items():
        a = call(fn, HistoryView(series, hidden=hidden))
        b = call(fn, HistoryView(altered, hidden=hidden))
        if a != b:
            bad.append(f"{name}: {a} != {b}")
    return bad
