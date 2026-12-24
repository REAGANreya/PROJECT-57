"""Experiment configuration: one JSON file defines a reproducible run.

The configuration is validated on load, hashed (SHA-256 of its canonical JSON),
and written next to every result so a run can be reproduced exactly.
"""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from .timeutil import parse_month


class ConfigError(ValueError):
    """The configuration is missing a field or contains an invalid value."""


@dataclass(frozen=True)
class Periods:
    """Chronological periods by target month (inclusive upper bounds)."""

    train_end: int
    validation_end: int
    test_end: int


@dataclass(frozen=True)
class ExperimentConfig:
    raw: dict[str, Any]
    seed: int
    data_path: str
    expected_sha256: str | None
    expected_rows: int | None
    exclude_categories: tuple[str, ...]
    jump_ratio: float
    level_ratio: float
    exclude_flagged: bool
    periods: Periods
    leads: tuple[int, ...]
    min_records_at_origin: int
    seasonal_years: int
    forecast_baselines: tuple[str, ...]
    forecast_periods: tuple[str, ...]
    masked_block_lengths: tuple[int, ...]
    masked_blocks_per_series: int
    masked_period: str
    group_families: dict[str, str]
    ml: dict[str, Any]

    @property
    def sha256(self) -> str:
        return config_hash(self.raw)


def config_hash(raw: dict[str, Any]) -> str:
    canonical = json.dumps(raw, sort_keys=True, separators=(",", ":"), ensure_ascii=True)
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def _require(mapping: dict[str, Any], key: str, where: str) -> Any:
    if key not in mapping:
        raise ConfigError(f"missing '{key}' in {where}")
    return mapping[key]


def parse_config(raw: dict[str, Any]) -> ExperimentConfig:
    data = _require(raw, "data", "config")
    scope = _require(raw, "scope", "config")
    anomaly = _require(raw, "anomaly", "config")
    splits = _require(raw, "splits", "config")
    fe = _require(raw, "forecast_eval", "config")
    me = _require(raw, "masked_eval", "config")

    periods = Periods(
        train_end=parse_month(_require(splits, "train_end", "splits")),
        validation_end=parse_month(_require(splits, "validation_end", "splits")),
        test_end=parse_month(_require(splits, "test_end", "splits")),
    )
    if not periods.train_end < periods.validation_end < periods.test_end:
        raise ConfigError("splits must satisfy train_end < validation_end < test_end")

    leads = tuple(int(k) for k in _require(fe, "leads", "forecast_eval"))
    if not leads or any(k < 1 for k in leads) or list(leads) != sorted(set(leads)):
        raise ConfigError("leads must be a sorted list of unique integers >= 1")

    periods_to_run = tuple(_require(fe, "periods", "forecast_eval"))
    for name in (*periods_to_run, _require(me, "period", "masked_eval")):
        if name not in ("validation", "test"):
            raise ConfigError(f"evaluation period must be 'validation' or 'test', got {name!r}")

    block_lengths = tuple(int(n) for n in _require(me, "block_lengths", "masked_eval"))
    if not block_lengths or any(n < 1 for n in block_lengths):
        raise ConfigError("block_lengths must be integers >= 1")

    jump_ratio = float(_require(anomaly, "jump_ratio", "anomaly"))
    level_ratio = float(_require(anomaly, "level_ratio", "anomaly"))
    if jump_ratio <= 1 or level_ratio <= 1:
        raise ConfigError("anomaly ratios must be greater than 1")

    return ExperimentConfig(
        raw=raw,
        seed=int(_require(raw, "seed", "config")),
        data_path=str(_require(data, "path", "data")),
        expected_sha256=data.get("expected_sha256"),
        expected_rows=data.get("expected_rows"),
        exclude_categories=tuple(_require(scope, "exclude_categories", "scope")),
        jump_ratio=jump_ratio,
        level_ratio=level_ratio,
        exclude_flagged=bool(_require(anomaly, "exclude_flagged", "anomaly")),
        periods=periods,
        leads=leads,
        min_records_at_origin=int(_require(fe, "min_records_at_origin", "forecast_eval")),
        seasonal_years=int(_require(fe, "seasonal_years", "forecast_eval")),
        forecast_baselines=tuple(_require(fe, "baselines", "forecast_eval")),
        forecast_periods=periods_to_run,
        masked_block_lengths=block_lengths,
        masked_blocks_per_series=int(_require(me, "blocks_per_series_per_length", "masked_eval")),
        masked_period=str(me["period"]),
        group_families=dict(_require(me, "group_families", "masked_eval")),
        ml=dict(raw.get("ml", {})),
    )


def load_config(path: str | Path) -> ExperimentConfig:
    with open(path, encoding="utf-8") as handle:
        raw = json.load(handle)
    return parse_config(raw)
