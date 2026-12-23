"""Chronological splitting. Random splitting of time series is not provided on purpose."""

from __future__ import annotations

from typing import Iterable, Iterator

from ..config import Periods
from .cases import ForecastCase
from .leakage import LeakageError


def period_of(month: int, periods: Periods) -> str:
    """Label a target month: 'train', 'validation', 'test' or 'after' (beyond the test period)."""
    if month <= periods.train_end:
        return "train"
    if month <= periods.validation_end:
        return "validation"
    if month <= periods.test_end:
        return "test"
    return "after"


def period_bounds(name: str, periods: Periods) -> tuple[int, int]:
    """Inclusive target-month range of an evaluation period."""
    if name == "validation":
        return periods.train_end + 1, periods.validation_end
    if name == "test":
        return periods.validation_end + 1, periods.test_end
    raise ValueError(f"unknown evaluation period {name!r}")


def rolling_origins(first: int, last: int, step: int = 1) -> list[int]:
    """Forecast origins (calendar months) from `first` to `last` inclusive."""
    if step < 1:
        raise ValueError("step must be >= 1")
    return list(range(first, last + 1, step))


def training_cases_for_origin(cases: Iterable[ForecastCase], origin: int) -> list[ForecastCase]:
    """Cases a model may be fitted on when forecasting from `origin`.

    A case is usable only if its target month is at or before the origin. Using cases whose
    target is later would let the fitted model see the future (a leak at long leads).
    """
    return [c for c in cases if c.target_month <= origin]


def rolling_origin_folds(
    cases: list[ForecastCase], origins: Iterable[int]
) -> Iterator[tuple[int, list[ForecastCase], list[ForecastCase]]]:
    """Expanding-window folds: (origin, training cases, evaluation cases issued at that origin)."""
    for origin in origins:
        train = training_cases_for_origin(cases, origin)
        evaluate = [c for c in cases if c.origin == origin]
        assert_fold_chronology(train, evaluate, origin)
        yield origin, train, evaluate


def assert_fold_chronology(train: list[ForecastCase], evaluate: list[ForecastCase], origin: int) -> None:
    if any(c.target_month > origin for c in train):
        raise LeakageError("a training case has a target after the forecast origin")
    if any(c.origin != origin for c in evaluate):
        raise LeakageError("an evaluation case does not start at the fold origin")
    if any(c.target_month <= origin for c in evaluate):
        raise LeakageError("an evaluation target is not after the origin")


def assert_period_order(train_max_target: int, evaluation_min_target: int) -> None:
    """Evaluation targets must come after every training target."""
    if evaluation_min_target <= train_max_target:
        raise LeakageError("evaluation targets overlap the training period")
