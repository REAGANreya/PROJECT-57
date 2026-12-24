"""Analysis of saved validation predictions: metrics by group, skill against baselines,
series-clustered bootstrap intervals. Works on the predictions file only, so every table
in the notebooks and reports can be regenerated from it."""

from __future__ import annotations

import csv
import gzip
import random
import statistics
from collections import defaultdict
from pathlib import Path
from typing import Callable, Sequence

from ..evaluation.metrics import summarize

BASELINE_NAMES = ("naive_last", "seasonal_naive", "same_month_mean", "seasonal_naive_yoy_adjusted")
PRIMARY_BASELINES = ("naive_last", "seasonal_naive", "same_month_mean")
INTEGER_COLUMNS = {"market_id", "commodity_id", "origin", "target", "lead", "n_records", "staleness"}
TEXT_COLUMNS = {"market", "district", "commodity", "pricetype"}


def load_predictions(path: str | Path) -> list[dict]:
    rows = []
    with gzip.open(path, "rt", newline="", encoding="utf-8") as handle:
        for raw in csv.DictReader(handle):
            row: dict = {}
            for k, v in raw.items():
                if k in TEXT_COLUMNS:
                    row[k] = v
                elif v == "":
                    row[k] = None
                elif k in INTEGER_COLUMNS:
                    row[k] = int(v)
                else:
                    row[k] = float(v)
            rows.append(row)
    return rows


def prediction_columns(rows: list[dict]) -> tuple[list[str], list[str]]:
    """(baseline columns, model columns) in file order."""
    cols = [c for c in rows[0] if c.startswith("p_")]
    baselines = [c for c in cols if c[2:] in BASELINE_NAMES]
    return baselines, [c for c in cols if c not in baselines]


def primary_set(rows: list[dict]) -> list[dict]:
    """Cases where the primary baselines can predict. All models predict every case."""
    cols = [f"p_{b}" for b in PRIMARY_BASELINES]
    return [r for r in rows if all(r[c] is not None for c in cols)]


# ---- grouping helpers -------------------------------------------------------

def lead_bucket(r: dict) -> str:
    k = r["lead"]
    return "1-3" if k <= 3 else "4-6" if k <= 6 else "7-12" if k <= 12 else "13-24"


def density_group(r: dict) -> str:
    n = r["n_records"]
    return "12-23" if n < 24 else "24-47" if n < 48 else "48-95" if n < 96 else "96+"


def staleness_bucket(r: dict) -> str:
    s = r["staleness"]
    return "0-2" if s <= 2 else "3-6" if s <= 6 else "7-12" if s <= 12 else ">12"


GROUPERS: dict[str, Callable[[dict], object]] = {
    "all": lambda r: "all",
    "lead": lambda r: r["lead"],
    "lead_bucket": lead_bucket,
    "commodity": lambda r: r["commodity"],
    "market": lambda r: r["market"],
    "pricetype": lambda r: r["pricetype"],
    "density": density_group,
    "staleness": staleness_bucket,
    "settlement": lambda r: "refugee settlement" if "(refugee settlement)" in r["market"] else "other market",
}


def _series_id(r: dict) -> tuple:
    return (r["market_id"], r["commodity_id"], r["pricetype"])


# ---- metrics ----------------------------------------------------------------

def metrics_table(
    rows: list[dict], pred_cols: Sequence[str], group: str | Callable[[dict], object], min_cases: int = 1,
) -> list[dict]:
    """Metrics for every (group, prediction column), on the rows where that column has a value."""
    fn = GROUPERS[group] if isinstance(group, str) else group
    label = group if isinstance(group, str) else "group"
    buckets: dict[object, list[dict]] = defaultdict(list)
    for r in rows:
        buckets[fn(r)].append(r)
    out = []
    for g in sorted(buckets, key=lambda x: (str(type(x)), x)):
        part = buckets[g]
        for col in pred_cols:
            use = [r for r in part if r[col] is not None]
            if len(use) < min_cases:
                continue
            m = summarize([r["actual"] for r in use], [r[col] for r in use], [r["scale"] for r in use])
            out.append({label: g, "model": col[2:], **m})
    return out


def _ratio_ci(per_series: list[tuple[float, float]], boot: int, rng: random.Random) -> tuple[float, float]:
    """Series-clustered bootstrap interval for sum(model abs error) / sum(reference abs error)."""
    n = len(per_series)
    ratios = []
    for _ in range(boot):
        sm = sr = 0.0
        for _ in range(n):
            a, b = per_series[rng.randrange(n)]
            sm += a
            sr += b
        if sr > 0:
            ratios.append(sm / sr)
    ratios.sort()
    return ratios[int(0.025 * len(ratios))], ratios[int(0.975 * len(ratios)) - 1]


def skill_table(
    rows: list[dict],
    model_cols: Sequence[str],
    baseline_cols: Sequence[str],
    group: str | Callable[[dict], object],
    min_cases: int = 100,
    boot: int = 200,
    seed: int = 57,
) -> list[dict]:
    """MAE of each model divided by the MAE of the best baseline in the same group, with a
    series-clustered bootstrap interval. Ratio < 1 means the model has lower error than the
    best baseline. `win_rate` is the share of cases where the model's absolute error is
    smaller than that baseline's."""
    fn = GROUPERS[group] if isinstance(group, str) else group
    label = group if isinstance(group, str) else "group"
    rng = random.Random(seed)
    buckets: dict[object, list[dict]] = defaultdict(list)
    for r in rows:
        buckets[fn(r)].append(r)
    out = []
    for g in sorted(buckets, key=lambda x: (str(type(x)), x)):
        part = [r for r in buckets[g] if all(r[c] is not None for c in baseline_cols)]
        if len(part) < min_cases:
            continue
        maes = {c: sum(abs(r["actual"] - r[c]) for r in part) / len(part) for c in baseline_cols}
        best = min(maes, key=maes.get)
        n_series = len({_series_id(r) for r in part})
        for col in model_cols:
            errs: dict[tuple, list[float]] = defaultdict(lambda: [0.0, 0.0])
            wins = 0
            for r in part:
                em, eb = abs(r["actual"] - r[col]), abs(r["actual"] - r[best])
                acc = errs[_series_id(r)]
                acc[0] += em
                acc[1] += eb
                wins += em < eb
            mae_m = sum(v[0] for v in errs.values()) / len(part)
            lo, hi = _ratio_ci([tuple(v) for v in errs.values()], boot, rng)
            ratio = mae_m / maes[best]
            out.append({
                label: g, "model": col[2:], "n": len(part), "n_series": n_series, "best_baseline": best[2:],
                "mae_model": mae_m, "mae_baseline": maes[best], "ratio": ratio, "ci_low": lo, "ci_high": hi,
                "win_rate": wins / len(part),
                "verdict": "better" if hi < 1 else "worse" if lo > 1 else "similar",
            })
    return out


def reliability_by_commodity(
    rows: list[dict], model_col: str, baseline_cols: Sequence[str], min_cases: int = 300, min_series: int = 4,
    boot: int = 300,
) -> list[dict]:
    """Evidence classification per commodity for one model against the best baseline."""
    table = skill_table(rows, [model_col], baseline_cols, "commodity", min_cases=1, boot=boot)
    out = []
    for t in table:
        series_rows = [r for r in rows if r["commodity"] == t["commodity"]]
        n_rec = [r["n_records"] for r in series_rows]
        if t["n"] < min_cases or t["n_series"] < min_series:
            label = "limited evidence"
        elif t["verdict"] == "better":
            label = "better than baselines"
        elif t["verdict"] == "worse":
            label = "worse than baselines"
        else:
            label = "similar to baselines"
        out.append({**t, "median_records_at_origin": statistics.median(n_rec), "assessment": label})
    return out


def scorecard(
    rows: list[dict], model_cols: Sequence[str], baseline_cols: Sequence[str], runtime_seconds: dict | None = None,
    boot: int = 300,
) -> list[dict]:
    """One line per model for model comparison. Overall accuracy is only one column: the
    scorecard also counts commodities where the model is better or worse than the best
    baseline, and reports the worst commodity ratio. Selection must not rest on one number."""
    overall = {t["model"]: t for t in skill_table(rows, model_cols, baseline_cols, "all", boot=boot)}
    metrics = {t["model"]: t for t in metrics_table(rows, model_cols, "all")}
    by_commodity: dict[str, list[dict]] = defaultdict(list)
    for t in skill_table(rows, model_cols, baseline_cols, "commodity", min_cases=300, boot=100):
        by_commodity[t["model"]].append(t)
    out = []
    for col in model_cols:
        name = col[2:]
        cs = by_commodity[name]
        out.append({
            "model": name,
            "mae": metrics[name]["mae"], "rmse": metrics[name]["rmse"], "r2": metrics[name]["r2"],
            "mae_vs_best_baseline": overall[name]["ratio"],
            "ci_low": overall[name]["ci_low"], "ci_high": overall[name]["ci_high"],
            "commodities_better": sum(c["verdict"] == "better" for c in cs),
            "commodities_worse": sum(c["verdict"] == "worse" for c in cs),
            "commodities_assessed": len(cs),
            "worst_commodity_ratio": max((c["ratio"] for c in cs), default=None),
            "fit_seconds": (runtime_seconds or {}).get(name),
        })
    return out
