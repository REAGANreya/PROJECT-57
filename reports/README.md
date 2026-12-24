# Generated reports

Everything here is produced by code in `src/project57` from the unchanged raw dataset and `configs/experiment_default.json`. Each result file set records the configuration hash, the dataset hash, the seed and the code commit (`*_summary.json` -> `metadata`).

| Folder | Produced by | Contents |
|---|---|---|
| `data_quality/` | `python -m project57 prepare --out reports/data_quality` | Validation report, scope and quality summary, series catalogue, anomaly flags (flags are for investigation, no record was removed) |
| `ml/` | `python -m project57 ml-experiment --out reports/ml` and `ml-ablation --out reports/ml` | Validation predictions of the candidate models and baselines (`validation_predictions.csv.gz`), run summary with settings and feature importances, ablation results. About 11 and 12 minutes to recompute |
| `metrics/baselines/` | `python -m project57 baselines --out reports/metrics/baselines` | Baseline results on the **validation** period only: forecast baselines by lead, lead bucket, commodity, price type and staleness; hidden-month interpolation baselines by gap length |

Important:
- `data_quality/` and `metrics/baselines/` are results of data checks and **naive baselines**. `ml/` holds the first machine-learning comparison on the validation period. **No final model has been selected** (see `docs/ML_EXPERIMENT_RESULTS.md`).
- The split dates in the configuration are **provisional** (technical decision T6). Changing them changes every number.
- The protected **test** period has not been evaluated in any report. It runs only with the explicit `--allow-test` flag and is meant for the final evaluation.
- Metrics are on the original UGX-per-unit scale. Pooled values mix commodities with very different price levels, so per-commodity tables are the more informative ones.
- Anomaly counts here use a stricter definition than the earlier audit's figure of 488: only changes between **adjacent** months in the food scope are counted as `jump` flags.
