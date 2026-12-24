"""Chronological machine-learning experiment on the validation period.

Protocol (leak-free, as-of-origin):
  * Models are refitted at several cutoffs (config `ml.cutoffs`). A model fitted at cutoff c
    sees only training cases whose TARGET month is at or before c.
  * A validation case with origin O is predicted by the model with the latest cutoff c <= O,
    so no label from after the origin ever reaches the model that predicts it.
  * Features come from records at or before the origin (see features.py).
  * Scalers, bin edges and tuned penalties are fitted on training data only. Ridge and lasso
    penalties are chosen on the last `inner_validation_months` months of the training window.
  * The protected test period is never touched here.
Baselines are evaluated on exactly the same cases.
"""

from __future__ import annotations

import csv
import gzip
import io
import json
import random
import time
from multiprocessing import get_context
from pathlib import Path
from typing import Any

from ..config import ExperimentConfig
from ..data.prepare import PreparedData
from ..evaluation.baselines import FORECAST_BASELINES
from ..evaluation.cases import ForecastCase, build_forecast_cases
from ..evaluation.leakage import HistoryView, LeakageError
from ..evaluation.runner import _training_scales, run_metadata
from ..evaluation.splits import period_bounds
from ..timeutil import format_month, parse_month
from .features import Dataset, FeatureBuilder, build_dataset, market_info_from_records
from .linear import Lasso, LinearRegression, RidgeRegression
from .trees import (DecisionTreeRegressor, ExtraTreesRegressor, GradientBoostingRegressor,
                    RandomForestRegressor)

MODEL_ORDER = ["linear_regression", "ridge", "lasso", "decision_tree", "random_forest", "extra_trees",
                "gradient_boosting"]
PREDICTIONS_FILE = "validation_predictions.csv.gz"
SUMMARY_FILE = "experiment_summary.json"

_CTX: dict[str, Any] = {}


def make_builder(data: PreparedData, cfg: ExperimentConfig) -> FeatureBuilder:
    ml = cfg.ml
    return FeatureBuilder(
        data.series,
        market_info_from_records(data.in_scope),
        sorted({k.commodity_id for k in data.series}),
        groups=ml["feature_groups"],
        seasonal_years=ml["seasonal_years"],
        same_month_years=ml["same_month_years"],
        target_mode=ml["target_mode"],
    )


def _mean_abs(a: list[float], b: list[float]) -> float:
    return sum(abs(x - y) for x, y in zip(a, b)) / len(a)


def fit_model(name: str, params: dict, train: Dataset, seed: int, inner_months: int, cutoff: int):
    """Fit one model on `train` only. Returns (fitted model, info)."""
    info: dict[str, Any] = {"n_train": len(train)}
    if name in ("ridge", "lasso"):
        make = (lambda a: RidgeRegression(a)) if name == "ridge" else (lambda a: Lasso(a))
        split = cutoff - inner_months
        fit_idx = [i for i, c in enumerate(train.cases) if c.target_month <= split]
        val_idx = [i for i, c in enumerate(train.cases) if c.target_month > split]
        best_alpha, best_err = params["alphas"][0], float("inf")
        if len(fit_idx) > 500 and len(val_idx) > 200:
            xf, yf = [train.X[i] for i in fit_idx], [train.y[i] for i in fit_idx]
            xv, yv = [train.X[i] for i in val_idx], [train.y[i] for i in val_idx]
            scores = {}
            for alpha in params["alphas"]:
                scores[alpha] = _mean_abs(make(alpha).fit(xf, yf).predict(xv), yv)
            best_alpha = min(scores, key=scores.get)
            info["inner_validation_mae_log"] = {str(a): round(v, 5) for a, v in scores.items()}
        info["alpha"] = best_alpha
        model = make(best_alpha).fit(train.X, train.y)
    elif name == "linear_regression":
        model = LinearRegression().fit(train.X, train.y)
    elif name == "decision_tree":
        model = DecisionTreeRegressor(random_state=seed, **params).fit(train.X, train.y)
    elif name == "random_forest":
        model = RandomForestRegressor(random_state=seed, n_jobs=1, **params).fit(train.X, train.y)
    elif name == "extra_trees":
        model = ExtraTreesRegressor(random_state=seed, n_jobs=1, **params).fit(train.X, train.y)
    elif name == "gradient_boosting":
        model = GradientBoostingRegressor(random_state=seed, **params).fit(train.X, train.y)
    else:
        raise ValueError(f"unknown model {name!r}")
    names = train.names
    if hasattr(model, "feature_importances_"):
        ranked = sorted(zip(names, model.feature_importances_), key=lambda t: -t[1])
        info["importance"] = {n: round(v, 5) for n, v in ranked[:20]}
    elif hasattr(model, "coef_"):
        pairs = [(n, w) for n, w in zip(names, model.coef_) if w != 0.0]
        pairs.sort(key=lambda t: -abs(t[1]))
        info["n_nonzero_coefficients"] = len(pairs)
        info["coefficients_standardised"] = {n: round(w, 5) for n, w in pairs[:20]}
    return model, info


def _task(args: tuple[int, str]) -> tuple[int, str, list[float], dict]:
    cutoff_index, name = args
    ctx = _CTX
    start = time.time()
    model, info = fit_model(name, ctx["params"][name], ctx["train"][cutoff_index], ctx["seed"] + cutoff_index,
                            ctx["inner_months"], ctx["cutoffs"][cutoff_index])
    preds = model.predict(ctx["eval_X"][cutoff_index])
    info["seconds"] = round(time.time() - start, 1)
    return cutoff_index, name, preds, info


def run_experiment(
    data: PreparedData, cfg: ExperimentConfig, out_dir: str | Path, force: bool = False, progress=print,
    models: list[str] | None = None,
) -> dict:
    """Run (or load cached) experiment. Cache key: configuration hash and dataset hash."""
    out = Path(out_dir)
    summary_path, pred_path = out / SUMMARY_FILE, out / PREDICTIONS_FILE
    if summary_path.exists() and pred_path.exists() and not force:
        cached = json.loads(summary_path.read_text(encoding="utf-8"))
        if cached["metadata"]["config_sha256"] == cfg.sha256 and cached["metadata"]["data_sha256"] == data.data_sha256:
            progress(f"loaded cached experiment results (config {cfg.sha256[:12]})")
            return cached
        progress("cache is for a different configuration or dataset; recomputing")

    ml = cfg.ml
    cutoffs = [parse_month(c) for c in ml["cutoffs"]]
    if cutoffs != sorted(cutoffs) or cutoffs[-1] > cfg.periods.train_end:
        raise ValueError("ml.cutoffs must be sorted and not later than the training end")
    model_names = [m for m in MODEL_ORDER if m in ml["models"] and (models is None or m in models)]
    builder = make_builder(data, cfg)
    lo, hi = period_bounds("validation", cfg.periods)
    eval_cases = build_forecast_cases(data.series, cfg.leads, lo, hi, cfg.min_records_at_origin)
    assigned = [max(i for i, c in enumerate(cutoffs) if c <= case.origin) for case in eval_cases]
    if any(cutoffs[a] > case.origin for a, case in zip(assigned, eval_cases)):
        raise LeakageError("a validation case is assigned to a model fitted after its origin")
    progress(f"{len(eval_cases)} validation cases; building features ...")

    t0 = time.time()
    train_sets, eval_X, eval_idx = [], [], []
    for ci, cutoff in enumerate(cutoffs):
        pool = build_forecast_cases(data.series, cfg.leads, 0, cutoff, cfg.min_records_at_origin)
        sample = random.Random(cfg.seed + ci).sample(pool, min(ml["train_sample"], len(pool)))
        if any(c.target_month > cutoff for c in sample):
            raise LeakageError("a training case has a target after the model cutoff")
        sample.sort(key=lambda c: (c.target_month, c.key, c.lead))
        train_sets.append(build_dataset(builder, sample))
        idx = [i for i, a in enumerate(assigned) if a == ci]
        eval_idx.append(idx)
        eval_X.append([builder.row(eval_cases[i]) for i in idx])
        progress(f"  cutoff {format_month(cutoff)}: {len(pool)} candidate training cases, "
                 f"{len(sample)} sampled, {len(idx)} validation cases")
    feature_seconds = round(time.time() - t0, 1)

    _CTX.clear()
    _CTX.update(params=ml["models"], train=train_sets, eval_X=eval_X, seed=cfg.seed,
                inner_months=ml["inner_validation_months"], cutoffs=cutoffs)
    tasks = [(ci, name) for name in model_names for ci in range(len(cutoffs))]
    # longest jobs first for better load balance
    weight = {"random_forest": 5, "extra_trees": 4, "gradient_boosting": 5}
    tasks.sort(key=lambda t: -weight.get(t[1], 1))
    raw_preds: dict[str, list[float | None]] = {n: [None] * len(eval_cases) for n in model_names}
    infos: dict[str, dict] = {n: {} for n in model_names}
    t1 = time.time()
    n_jobs = max(1, min(int(ml["n_jobs"]), len(tasks)))
    with get_context("fork").Pool(n_jobs) as pool:
        for ci, name, preds, info in pool.imap_unordered(_task, tasks):
            for i, p in zip(eval_idx[ci], preds):
                raw_preds[name][i] = p
            infos[name][format_month(cutoffs[ci])] = info
            progress(f"  done {name} @ {format_month(cutoffs[ci])} in {info['seconds']} s")
    _CTX.clear()
    fit_seconds = round(time.time() - t1, 1)

    scales = _training_scales(data.series, cfg.periods.train_end)
    baseline_names = list(cfg.forecast_baselines)
    clipped = {n: 0 for n in model_names}
    rows = []
    for i, case in enumerate(eval_cases):
        s = data.series[case.key]
        view = HistoryView(s, upper=case.origin)
        anchor = builder.anchor(case)
        row = {
            "market_id": case.key.market_id, "market": s.market, "district": s.admin1,
            "commodity_id": case.key.commodity_id, "commodity": s.commodity, "pricetype": case.key.pricetype,
            "origin": case.origin, "target": case.target_month, "lead": case.lead,
            "n_records": s.count_at_or_before(case.origin), "staleness": case.origin - view.last_record_month(),
            "actual": case.actual, "anchor": anchor, "scale": scales[case.key],
        }
        for b in baseline_names:
            row[f"p_{b}"] = FORECAST_BASELINES[b](view, case.target_month, cfg.seasonal_years)
        for n in model_names:
            price, was_clipped = builder.to_price(anchor, raw_preds[n][i], ml["pred_clip"])
            row[f"p_{n}"] = price
            clipped[n] += was_clipped
        rows.append(row)

    out.mkdir(parents=True, exist_ok=True)
    columns = list(rows[0])
    # mtime=0 keeps the compressed bytes identical between runs, so reruns do not create noisy diffs
    with open(pred_path, "wb") as raw_file, gzip.GzipFile(fileobj=raw_file, mode="wb", mtime=0, compresslevel=9) as gz, \
            io.TextIOWrapper(gz, newline="", encoding="utf-8") as handle:
        writer = csv.writer(handle)
        writer.writerow(columns)
        for r in rows:
            writer.writerow(["" if r[c] is None else (round(r[c], 3) if isinstance(r[c], float) else r[c]) for c in columns])
    summary = {
        "metadata": {**run_metadata(cfg, data), "ml": ml},
        "n_validation_cases": len(rows),
        "models": model_names,
        "baselines": baseline_names,
        "features": builder.names,
        "n_features": len(builder.names),
        "training_samples": {format_month(c): len(t) for c, t in zip(cutoffs, train_sets)},
        "predictions_clipped": clipped,
        "seconds": {"feature_building": feature_seconds, "model_fitting_wall_clock": fit_seconds},
        "model_info": infos,
    }
    summary_path.write_text(json.dumps(summary, indent=1), encoding="utf-8")
    return summary
