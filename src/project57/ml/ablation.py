"""Feature and target ablations on a subset of models.

Each variant changes one thing relative to the full configuration and is run with the same
chronological protocol and the same validation cases, so differences can be attributed to
that change. Predictions are kept in `data/interim` (not committed); the compact metrics
table is written to `reports/ml/ablation_summary.json`.
"""

from __future__ import annotations

import copy
import json
from pathlib import Path

from ..config import ExperimentConfig, parse_config
from ..data.prepare import PreparedData
from .analysis import GROUPERS, PRIMARY_BASELINES, load_predictions, metrics_table, prediction_columns, primary_set
from .experiment import PREDICTIONS_FILE, run_experiment


def _variant_config(cfg: ExperimentConfig, spec: dict) -> ExperimentConfig:
    raw = copy.deepcopy(cfg.raw)
    ab = raw["ml"]["ablation"]
    raw["ml"]["train_sample"] = ab["train_sample"]
    groups = [g for g in raw["ml"]["feature_groups"] if g not in spec.get("drop_groups", [])]
    groups += [g for g in spec.get("add_groups", []) if g not in groups]
    raw["ml"]["feature_groups"] = groups
    if "target_mode" in spec:
        raw["ml"]["target_mode"] = spec["target_mode"]
    # keep the main-experiment hyperparameters but only for the ablation subset
    raw["ml"]["models"] = {m: raw["ml"]["models"][m] for m in ab["models"]}
    return parse_config(raw)


def run_ablations(data: PreparedData, cfg: ExperimentConfig, work_dir: str | Path, out_file: str | Path,
                  force: bool = False, progress=print) -> dict:
    ab = cfg.ml["ablation"]
    result: dict = {"models": ab["models"], "train_sample": ab["train_sample"], "variants": {}}
    for name, spec in ab["variants"].items():
        progress(f"== ablation variant: {name} {spec}")
        vcfg = _variant_config(cfg, spec)
        vdir = Path(work_dir) / name
        summary = run_experiment(data, vcfg, vdir, force=force, progress=progress)
        rows = primary_set(load_predictions(vdir / PREDICTIONS_FILE))
        baselines, models = prediction_columns(rows)
        keep = [f"p_{b}" for b in PRIMARY_BASELINES] + models
        result["variants"][name] = {
            "spec": spec,
            "n_features": summary["n_features"],
            "overall": metrics_table(rows, keep, "all"),
            "by_lead_bucket": metrics_table(rows, keep, "lead_bucket"),
        }
    Path(out_file).write_text(json.dumps(result, indent=1), encoding="utf-8")
    return result
