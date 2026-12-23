"""Evaluation cases: what is predicted, from which information, at which distance."""

from __future__ import annotations

import random
from dataclasses import dataclass

from ..data.series import Series, SeriesKey


@dataclass(frozen=True)
class ForecastCase:
    """Predict the recorded price of `key` at `target_month` using only records up to `origin`."""

    key: SeriesKey
    origin: int
    target_month: int
    lead: int
    actual: float


def build_forecast_cases(
    series_map: dict[SeriesKey, Series],
    leads: tuple[int, ...],
    target_lo: int,
    target_hi: int,
    min_records_at_origin: int,
) -> list[ForecastCase]:
    """One case per (series, recorded target month in [lo, hi], lead).

    The origin is target - lead. A case exists only if the series already has at least
    `min_records_at_origin` records at or before the origin, so the baselines have history.
    Targets are always actual recorded values; nothing is invented.
    """
    cases: list[ForecastCase] = []
    for key in sorted(series_map):
        s = series_map[key]
        for target in s.months:
            if not target_lo <= target <= target_hi:
                continue
            for lead in leads:
                origin = target - lead
                if s.count_at_or_before(origin) >= min_records_at_origin:
                    cases.append(ForecastCase(key, origin, target, lead, s.values[target]))
    return cases


@dataclass(frozen=True)
class MaskedCase:
    """Estimate the recorded price of `key` at `month` with `hidden` months removed from view.

    `hidden` lists, per series key, the months that must not be read. It includes the target
    month for every series in the target's evaluation group (same market and commodity family,
    any price type), so a near-duplicate series cannot reveal the answer.
    """

    key: SeriesKey
    month: int
    actual: float
    block_length: int
    hidden: tuple[tuple[SeriesKey, tuple[int, ...]], ...]

    def hidden_months(self, key: SeriesKey) -> frozenset[int]:
        for k, months in self.hidden:
            if k == key:
                return frozenset(months)
        return frozenset()


def build_masked_cases(
    series_map: dict[SeriesKey, Series],
    block_lengths: tuple[int, ...],
    blocks_per_series: int,
    month_lo: int,
    month_hi: int,
    family_of: dict[str, str],
    seed: int,
) -> list[MaskedCase]:
    """Hide blocks of consecutive recorded months and ask for each hidden month.

    A block qualifies only if every month in it is recorded and lies in [lo, hi], and the series
    has at least one record before and one after the block (the month is bracketed). The same
    months are hidden for every series in the target's group. Sampling is seeded and ordered, so
    the result is reproducible.
    """
    rng = random.Random(seed)
    groups: dict[tuple[int, str], list[SeriesKey]] = {}
    for key in sorted(series_map):
        s = series_map[key]
        family = family_of.get(s.commodity, f"commodity:{key.commodity_id}")
        groups.setdefault((key.market_id, family), []).append(key)

    cases: list[MaskedCase] = []
    for key in sorted(series_map):
        s = series_map[key]
        family = family_of.get(s.commodity, f"commodity:{key.commodity_id}")
        group = groups[(key.market_id, family)]
        recorded = set(s.months)
        for length in block_lengths:
            starts = [
                m for m in s.months
                if month_lo <= m and m + length - 1 <= month_hi
                and all((m + i) in recorded for i in range(length))
                and s.first_month < m and s.last_month > m + length - 1
            ]
            for start in rng.sample(starts, min(blocks_per_series, len(starts))):
                block = tuple(range(start, start + length))
                hidden = tuple((k, block) for k in group)
                for month in block:
                    cases.append(MaskedCase(key, month, s.values[month], length, hidden))
    return cases
