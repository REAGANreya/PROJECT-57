"""Baseline predictors. These are references that any candidate model must beat.

Every predictor reads a series only through a `HistoryView`, which enforces the
information limit. Predictions are in the original UGX-per-unit scale. A
predictor returns None when it has no legitimate basis for a prediction.
"""

from __future__ import annotations

import math
from typing import Callable

from .leakage import HistoryView

# ---- Forecast baselines (information limit = forecast origin) ----


def naive_last(view: HistoryView, target: int, seasonal_years: int = 3) -> float | None:
    """Last recorded price at or before the origin."""
    last = view.last_record_month()
    return None if last is None else view.value(last)


def _same_month_candidates(view: HistoryView, target: int, years: int):
    for j in range(1, years + 1):
        month = target - 12 * j
        if view.upper is not None and month > view.upper:
            continue
        value = view.value(month)
        if value is not None:
            yield j, month, value


def seasonal_naive(view: HistoryView, target: int, seasonal_years: int = 3) -> float | None:
    """Price in the same calendar month of the most recent earlier year that is available."""
    for _, _, value in _same_month_candidates(view, target, seasonal_years):
        return value
    return None


def same_month_mean(view: HistoryView, target: int, seasonal_years: int = 3) -> float | None:
    """Geometric mean of the same calendar month over up to `seasonal_years` earlier years."""
    logs = [math.log(v) for _, _, v in _same_month_candidates(view, target, seasonal_years)]
    return math.exp(sum(logs) / len(logs)) if logs else None


def seasonal_naive_yoy_adjusted(view: HistoryView, target: int, seasonal_years: int = 3) -> float | None:
    """Same month in an earlier year, scaled by the latest recorded price's change over the same
    number of years: P(T-12j) * P(last) / P(last-12j)."""
    last = view.last_record_month()
    if last is None:
        return None
    p_last = view.value(last)
    for j, _, value in _same_month_candidates(view, target, seasonal_years):
        base_month = last - 12 * j
        if view.upper is not None and base_month > view.upper:
            continue
        p_base = view.value(base_month)
        if p_base is not None:
            return value * p_last / p_base
    return None


FORECAST_BASELINES: dict[str, Callable[..., float | None]] = {
    "naive_last": naive_last,
    "seasonal_naive": seasonal_naive,
    "same_month_mean": same_month_mean,
    "seasonal_naive_yoy_adjusted": seasonal_naive_yoy_adjusted,
}

# ---- Historical (hidden-month) baselines: the view hides the target and its group ----


def carry_previous(view: HistoryView, target: int) -> float | None:
    """Latest visible record before the target (a step rule)."""
    prev = view.prev_record_month(target)
    return None if prev is None else view.value(prev)


def linear_interpolation_log(view: HistoryView, target: int) -> float | None:
    """Linear interpolation of log price between the nearest visible records on both sides."""
    prev = view.prev_record_month(target)
    nxt = view.next_record_month(target)
    if prev is None or nxt is None:
        return None
    w = (target - prev) / (nxt - prev)
    return math.exp((1 - w) * math.log(view.value(prev)) + w * math.log(view.value(nxt)))


MASKED_BASELINES: dict[str, Callable[..., float | None]] = {
    "carry_previous": carry_previous,
    "linear_interpolation_log": linear_interpolation_log,
}
