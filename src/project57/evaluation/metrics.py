"""Regression metrics on the original UGX-per-unit scale. Pure Python, no dependencies."""

from __future__ import annotations

import math
from typing import Sequence


def mae(actual: Sequence[float], predicted: Sequence[float]) -> float:
    return sum(abs(a - p) for a, p in zip(actual, predicted)) / len(actual)


def rmse(actual: Sequence[float], predicted: Sequence[float]) -> float:
    return math.sqrt(sum((a - p) ** 2 for a, p in zip(actual, predicted)) / len(actual))


def bias(actual: Sequence[float], predicted: Sequence[float]) -> float:
    """Mean error (prediction minus actual). Positive means over-prediction."""
    return sum(p - a for a, p in zip(actual, predicted)) / len(actual)


def r2(actual: Sequence[float], predicted: Sequence[float]) -> float | None:
    """Coefficient of determination; None if undefined (fewer than 2 points or constant actuals)."""
    if len(actual) < 2:
        return None
    mean = sum(actual) / len(actual)
    ss_tot = sum((a - mean) ** 2 for a in actual)
    if ss_tot == 0:
        return None
    ss_res = sum((a - p) ** 2 for a, p in zip(actual, predicted))
    return 1.0 - ss_res / ss_tot


def smape(actual: Sequence[float], predicted: Sequence[float]) -> float:
    """Symmetric MAPE in percent."""
    total = 0.0
    for a, p in zip(actual, predicted):
        denom = abs(a) + abs(p)
        total += 0.0 if denom == 0 else 2.0 * abs(a - p) / denom
    return 100.0 * total / len(actual)


def mase(abs_errors: Sequence[float], scales: Sequence[float]) -> float | None:
    """Mean absolute scaled error: each absolute error divided by its series' in-sample
    one-step naive error (the scale). Cases without a positive scale are skipped."""
    pairs = [(e, s) for e, s in zip(abs_errors, scales) if s is not None and s > 0]
    if not pairs:
        return None
    return sum(e / s for e, s in pairs) / len(pairs)


def summarize(
    actual: Sequence[float],
    predicted: Sequence[float],
    scales: Sequence[float | None] | None = None,
) -> dict:
    """All metrics for one group of cases. Empty groups return only n=0."""
    n = len(actual)
    if n == 0:
        return {"n": 0}
    result = {
        "n": n,
        "mae": mae(actual, predicted),
        "rmse": rmse(actual, predicted),
        "r2": r2(actual, predicted),
        "bias": bias(actual, predicted),
        "smape_pct": smape(actual, predicted),
    }
    if scales is not None:
        result["mase"] = mase([abs(a - p) for a, p in zip(actual, predicted)], scales)
    return result
