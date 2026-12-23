"""Run baseline evaluations and write reproducible result files.

No candidate model is trained or selected here. The test period is protected: it is
evaluated only when `allow_test=True` is passed explicitly, so tuning on it by
accident is not possible through the normal commands.
"""

from __future__ import annotations

import csv
import json
import platform
import random
import subprocess
import sys
from collections import defaultdict
from pathlib import Path

from ..config import ExperimentConfig
from ..data.prepare import PreparedData
from ..data.series import Series, SeriesKey
from ..timeutil import format_month
from .baselines import FORECAST_BASELINES, MASKED_BASELINES
from .cases import ForecastCase, MaskedCase, build_forecast_cases, build_masked_cases
from .leakage import (
    HistoryView, LeakageError, assert_features_allowed, assert_homogeneous,
    future_invariance_violations, masked_invariance_violations,
)
from .metrics import summarize
from .splits import assert_period_order, period_bounds

LEAD_BUCKETS = ((1, 3, "1-3"), (4, 6, "4-6"), (7, 12, "7-12"), (13, 24, "13-24"))
STALENESS_BUCKETS = ((0, 2, "0-2"), (3, 6, "3-6"), (7, 12, "7-12"), (13, 10**6, ">12"))
GAP_BUCKETS = ((1, 1, "1"), (2, 3, "2-3"), (4, 6, "4-6"), (7, 12, "7-12"), (13, 10**6, ">12"))


def _bucket(value: int, buckets) -> str:
    for lo, hi, label in buckets:
        if lo <= value <= hi:
            return label
    return "other"


def _training_scales(series_map: dict[SeriesKey, Series], train_end: int) -> dict[SeriesKey, float | None]:
    """Per-series MASE scale: mean absolute one-month change over the training period only."""
    scales: dict[SeriesKey, float | None] = {}
    for key, s in series_map.items():
        diffs = [abs(s.values[m] - s.values[m - 1]) for m in s.months if m <= train_end and (m - 1) in s.values]
        scales[key] = sum(diffs) / len(diffs) if diffs else None
    return scales


def _git_state() -> tuple[str | None, bool | None]:
    """Commit of the code and whether code or configuration files have uncommitted changes."""
    try:
        commit = subprocess.run(["git", "rev-parse", "HEAD"], capture_output=True, text=True, check=True).stdout.strip()
        dirty = bool(subprocess.run(["git", "status", "--porcelain", "--", "src", "configs"],
                                    capture_output=True, text=True, check=True).stdout.strip())
        return commit, dirty
    except (OSError, subprocess.CalledProcessError):
        return None, None


def run_metadata(cfg: ExperimentConfig, data: PreparedData) -> dict:
    commit, dirty = _git_state()
    return {
        "experiment_name": cfg.raw.get("experiment_name"),
        "config_sha256": cfg.sha256,
        "data_sha256": data.data_sha256,
        "data_cutoff_month": format_month(data.cutoff_month),
        "seed": cfg.seed,
        "python": sys.version.split()[0],
        "platform": platform.platform(),
        "git_commit_of_code": commit,
        "code_or_config_has_uncommitted_changes": dirty,
        "periods": {
            "train_end": format_month(cfg.periods.train_end),
            "validation_end": format_month(cfg.periods.validation_end),
            "test_end": format_month(cfg.periods.test_end),
            "note": "split dates are provisional (technical decision T6)",
        },
        "n_series_evaluated": len(data.series),
        "flagged_records_excluded": cfg.exclude_flagged,
    }


def _group_metrics(rows: list[dict], group_keys: tuple[str, ...], with_mase: bool) -> list[dict]:
    groups: dict[tuple, list[dict]] = defaultdict(list)
    for r in rows:
        groups[tuple(r[k] for k in group_keys)].append(r)
    out = []
    for gk in sorted(groups):
        g = groups[gk]
        m = summarize([r["actual"] for r in g], [r["pred"] for r in g],
                      [r["scale"] for r in g] if with_mase else None)
        out.append({**dict(zip(group_keys, gk)), **m})
    return out


# ---------------------------------------------------------------- forecast baselines

def run_forecast_baselines(data: PreparedData, cfg: ExperimentConfig, period: str, allow_test: bool = False) -> dict:
    if period == "test" and not allow_test:
        raise LeakageError("the test period is protected; pass allow_test=True for the final evaluation")
    lo, hi = period_bounds(period, cfg.periods)
    assert_period_order(cfg.periods.train_end, lo)
    assert_homogeneous(data.series)
    assert_features_allowed(["month", "commodity_id", "market_id", "lag_1"])  # smoke check of the guard

    names = list(cfg.forecast_baselines)
    unknown = [n for n in names if n not in FORECAST_BASELINES]
    if unknown:
        raise ValueError(f"unknown baselines: {unknown}")

    cases = build_forecast_cases(data.series, cfg.leads, lo, hi, cfg.min_records_at_origin)
    scales = _training_scales(data.series, cfg.periods.train_end)
    rows: list[dict] = []
    for c in cases:
        s = data.series[c.key]
        view = HistoryView(s, upper=c.origin)
        preds = {n: FORECAST_BASELINES[n](view, c.target_month, cfg.seasonal_years) for n in names}
        last = view.last_record_month()
        base = {
            "key": c.key, "commodity": s.commodity, "pricetype": c.key.pricetype,
            "lead": c.lead, "lead_bucket": _bucket(c.lead, LEAD_BUCKETS),
            "staleness": c.origin - last, "staleness_bucket": _bucket(c.origin - last, STALENESS_BUCKETS),
            "actual": c.actual, "scale": scales[c.key], "preds": preds,
        }
        rows.append(base)

    # Fair comparison: only cases where every baseline produced a prediction
    common = [r for r in rows if all(r["preds"][n] is not None for n in names)]
    flat = [{**{k: v for k, v in r.items() if k != "preds"}, "baseline": n, "pred": r["preds"][n]}
            for r in common for n in names]
    coverage = [{
        "baseline": n, "n_cases": len(rows),
        "n_predicted": sum(1 for r in rows if r["preds"][n] is not None),
        "share_predicted": sum(1 for r in rows if r["preds"][n] is not None) / len(rows) if rows else None,
    } for n in names]

    tables = {
        "coverage": coverage,
        "by_lead": _group_metrics(flat, ("baseline", "lead"), True),
        "by_lead_bucket": _group_metrics(flat, ("baseline", "lead_bucket"), True),
        "by_commodity_and_lead_bucket": _group_metrics(flat, ("baseline", "commodity", "lead_bucket"), True),
        "by_pricetype_and_lead_bucket": _group_metrics(flat, ("baseline", "pricetype", "lead_bucket"), True),
        "by_staleness_bucket": _group_metrics(flat, ("baseline", "staleness_bucket"), True),
    }
    return {
        "period": period,
        "target_months": [format_month(lo), format_month(hi)],
        "n_cases": len(rows),
        "n_common_cases": len(common),
        "tables": tables,
        "self_check": _forecast_self_check(data, cfg, cases),
    }


def _forecast_self_check(data: PreparedData, cfg: ExperimentConfig, cases: list[ForecastCase], n: int = 300) -> dict:
    """Altering records after the origin must not change any baseline prediction."""
    rng = random.Random(cfg.seed)
    sample = rng.sample(cases, min(n, len(cases)))
    violations: list[str] = []
    for c in sample:
        s = data.series[c.key]
        violations += [f"{c.key} {format_month(c.target_month)} lead {c.lead}: {v}" for v in future_invariance_violations(
            {nm: FORECAST_BASELINES[nm] for nm in cfg.forecast_baselines}, s, c.origin, c.target_month,
            lambda fn, view, c=c: fn(view, c.target_month, cfg.seasonal_years))]
    return {"check": "predictions unchanged when records after the origin are altered",
            "cases_checked": len(sample), "violations": len(violations), "examples": violations[:5]}


# ------------------------------------------------------------ historical (hidden-month)

def run_masked_baselines(data: PreparedData, cfg: ExperimentConfig, period: str, allow_test: bool = False) -> dict:
    if period == "test" and not allow_test:
        raise LeakageError("the test period is protected; pass allow_test=True for the final evaluation")
    lo, hi = period_bounds(period, cfg.periods)
    cases = build_masked_cases(data.series, cfg.masked_block_lengths, cfg.masked_blocks_per_series,
                               lo, hi, cfg.group_families, cfg.seed)
    names = list(MASKED_BASELINES)
    rows = []
    for c in cases:
        s = data.series[c.key]
        view = HistoryView(s, hidden=c.hidden_months(c.key))
        prev, nxt = view.prev_record_month(c.month), view.next_record_month(c.month)
        gap = (nxt - prev - 1) if prev is not None and nxt is not None else None
        rows.append({
            "commodity": s.commodity, "pricetype": c.key.pricetype, "block_length": c.block_length,
            "gap": gap, "gap_bucket": _bucket(gap, GAP_BUCKETS) if gap is not None else "none",
            "actual": c.actual,
            "preds": {n: MASKED_BASELINES[n](view, c.month) for n in names},
        })
    common = [r for r in rows if all(r["preds"][n] is not None for n in names)]
    flat = [{**{k: v for k, v in r.items() if k != "preds"}, "baseline": n, "pred": r["preds"][n]}
            for r in common for n in names]
    return {
        "period": period,
        "month_range": [format_month(lo), format_month(hi)],
        "n_cases": len(rows),
        "n_common_cases": len(common),
        "tables": {
            "by_gap_bucket": _group_metrics(flat, ("baseline", "gap_bucket"), False),
            "by_block_length": _group_metrics(flat, ("baseline", "block_length"), False),
            "by_commodity": _group_metrics(flat, ("baseline", "commodity"), False),
        },
        "self_check": _masked_self_check(data, cfg, cases),
    }


def _masked_self_check(data: PreparedData, cfg: ExperimentConfig, cases: list[MaskedCase], n: int = 300) -> dict:
    """Altering the hidden months' recorded values must not change any prediction."""
    rng = random.Random(cfg.seed)
    sample = rng.sample(cases, min(n, len(cases)))
    violations: list[str] = []
    for c in sample:
        s = data.series[c.key]
        violations += [f"{c.key} {format_month(c.month)}: {v}" for v in masked_invariance_violations(
            MASKED_BASELINES, s, c.hidden_months(c.key), lambda fn, view, c=c: fn(view, c.month))]
    return {"check": "predictions unchanged when the hidden months' recorded values are altered",
            "cases_checked": len(sample), "violations": len(violations), "examples": violations[:5]}


# ------------------------------------------------------------------------- output

def _write_table(path: Path, rows: list[dict]) -> None:
    if not rows:
        path.write_text("", encoding="utf-8")
        return
    fields: list[str] = []
    for r in rows:
        for k in r:
            if k not in fields:
                fields.append(k)
    with open(path, "w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields)
        writer.writeheader()
        for r in rows:
            writer.writerow({k: (round(v, 6) if isinstance(v, float) else v) for k, v in r.items()})


def write_results(result: dict, kind: str, out_dir: str | Path, metadata: dict) -> None:
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    prefix = f"{kind}_{result['period']}"
    for name, rows in result["tables"].items():
        _write_table(out / f"{prefix}_{name}.csv", rows)
    summary = {k: v for k, v in result.items() if k != "tables"}
    (out / f"{prefix}_summary.json").write_text(
        json.dumps({"metadata": metadata, **summary}, indent=2), encoding="utf-8")
