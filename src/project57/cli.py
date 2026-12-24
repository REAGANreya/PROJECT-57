"""Command line: `python -m project57 <command> --config configs/experiment_default.json`."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from .config import load_config
from .data.prepare import prepare, write_quality_outputs
from .evaluation.runner import (
    run_forecast_baselines, run_masked_baselines, run_metadata, write_results,
)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="project57", description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    for name, help_text in (
        ("prepare", "validate the raw data, apply the scope, write quality outputs"),
        ("baselines", "evaluate naive baselines (no models are trained)"),
        ("ml-experiment", "train candidate models chronologically and write validation predictions"),
        ("ml-ablation", "feature and target ablations on a model subset"),
    ):
        p = sub.add_parser(name, help=help_text)
        p.add_argument("--config", default="configs/experiment_default.json")
        p.add_argument("--out", required=True, help="output directory")
        if name in ("ml-experiment", "ml-ablation"):
            p.add_argument("--force", action="store_true", help="recompute even if cached results match")
        if name == "baselines":
            p.add_argument("--allow-test", action="store_true",
                           help="also evaluate the protected test period (final evaluation only)")
    args = parser.parse_args(argv)

    cfg = load_config(args.config)
    data = prepare(cfg)
    if not data.validation.ok:
        print("Validation errors found; see validation_report.json", file=sys.stderr)

    if args.command == "prepare":
        summary = write_quality_outputs(data, cfg, args.out)
        print(json.dumps({k: summary[k] for k in (
            "data_cutoff_month", "n_series", "n_anomaly_flags", "anomaly_flags_by_rule")}, indent=2))
        return 0 if data.validation.ok else 1

    if args.command == "ml-experiment":
        from .ml.experiment import run_experiment
        summary = run_experiment(data, cfg, args.out, force=args.force)
        print(f"{summary['n_validation_cases']} validation cases; models: {', '.join(summary['models'])}")
        return 0

    if args.command == "ml-ablation":
        from .ml.ablation import run_ablations
        run_ablations(data, cfg, "data/interim/ablations", Path(args.out) / "ablation_summary.json", force=args.force)
        return 0

    metadata = run_metadata(cfg, data)
    periods = list(cfg.forecast_periods)
    if args.allow_test and "test" not in periods:
        periods.append("test")
    for period in periods:
        forecast = run_forecast_baselines(data, cfg, period, allow_test=args.allow_test)
        write_results(forecast, "forecast_baselines", args.out, metadata)
        print(f"forecast baselines [{period}]: {forecast['n_cases']} cases, "
              f"{forecast['n_common_cases']} common; leakage self-check violations: "
              f"{forecast['self_check']['violations']}")
    masked_period = cfg.masked_period
    if masked_period == "validation" or args.allow_test:
        masked = run_masked_baselines(data, cfg, masked_period, allow_test=args.allow_test)
        write_results(masked, "masked_baselines", args.out, metadata)
        print(f"hidden-month baselines [{masked_period}]: {masked['n_cases']} cases, "
              f"{masked['n_common_cases']} common; leakage self-check violations: "
              f"{masked['self_check']['violations']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
