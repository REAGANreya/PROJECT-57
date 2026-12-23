"""Data preparation stage: raw CSV -> validated, scoped series plus quality outputs.

The raw file is only read. Outputs are written to a separate directory.
"""

from __future__ import annotations

import csv
import json
from collections import Counter
from dataclasses import dataclass
from pathlib import Path

from ..config import ExperimentConfig
from ..timeutil import format_month
from .anomalies import AnomalyFlag, drop_set, flag_anomalies
from .loading import PriceRecord, load_raw, sha256_file
from .scope import ScopeSummary, apply_scope
from .series import Series, SeriesKey, build_series, catalog_rows, internal_gap_lengths
from .validation import ValidationReport, validate_records


@dataclass
class PreparedData:
    records: list[PriceRecord]            # every raw row, unchanged
    in_scope: list[PriceRecord]           # food rows
    series: dict[SeriesKey, Series]       # series used for evaluation
    full_series: dict[SeriesKey, Series]  # all in-scope series, flagged records included
    validation: ValidationReport
    scope: ScopeSummary
    anomalies: list[AnomalyFlag]
    cutoff_month: int                     # last month present in the data (information limit)
    data_sha256: str


def prepare(cfg: ExperimentConfig, base_dir: str | Path = ".") -> PreparedData:
    path = Path(base_dir) / cfg.data_path
    records = load_raw(path, cfg.expected_sha256, cfg.expected_rows)
    validation = validate_records(records)
    in_scope, scope = apply_scope(records, cfg.exclude_categories)
    all_series = build_series(in_scope)
    anomalies = flag_anomalies(all_series, cfg.jump_ratio, cfg.level_ratio)
    # Flagged records are kept by default. Dropping them is an explicit sensitivity option.
    series = build_series(in_scope, drop_set(anomalies)) if cfg.exclude_flagged else all_series
    return PreparedData(
        records=records,
        in_scope=in_scope,
        series=series,
        full_series=all_series,
        validation=validation,
        scope=scope,
        anomalies=anomalies,
        cutoff_month=max(r.month for r in records),
        data_sha256=sha256_file(path),
    )


def _write_csv(path: Path, rows: list[dict]) -> None:
    if not rows:
        path.write_text("", encoding="utf-8")
        return
    with open(path, "w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def write_quality_outputs(data: PreparedData, cfg: ExperimentConfig, out_dir: str | Path) -> dict:
    """Write validation report, scope summary, series catalogue and anomaly flags."""
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    catalog = catalog_rows(data.series, data.cutoff_month)
    all_gaps = [g for s in data.series.values() for g in internal_gap_lengths(s)]
    gap_classes = Counter()
    for g in all_gaps:
        if g > 0:
            gap_classes["1" if g == 1 else "2-3" if g <= 3 else "4-6" if g <= 6 else "7-12" if g <= 12 else ">12"] += g
    summary = {
        "config_sha256": cfg.sha256,
        "data_sha256": data.data_sha256,
        "data_cutoff_month": format_month(data.cutoff_month),
        "n_series": len(data.series),
        "series_by_pricetype": dict(sorted(Counter(k.pricetype for k in data.series).items())),
        "series_with_at_least_24_records": sum(1 for r in catalog if r["n_records"] >= 24),
        "missing_months_inside_series_spans": sum(r["missing_months_in_span"] for r in catalog),
        "missing_months_by_gap_length": dict(gap_classes),
        "n_anomaly_flags": len(data.anomalies),
        "anomaly_flags_by_rule": dict(sorted(Counter(f.rule for f in data.anomalies).items())),
        "flagged_records_excluded_from_series": cfg.exclude_flagged,
        "scope": data.scope.to_dict(),
    }
    (out / "validation_report.json").write_text(json.dumps(data.validation.to_dict(), indent=2), encoding="utf-8")
    (out / "scope_and_quality_summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    _write_csv(out / "series_catalog.csv", catalog)
    _write_csv(out / "anomaly_flags.csv", [f.to_row(data.full_series) for f in data.anomalies])
    return summary
