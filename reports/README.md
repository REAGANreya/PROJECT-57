# Generated reports

Everything here is produced by code in `src/project57` from the unchanged raw dataset and `configs/experiment_default.json`. Each result file set records the configuration hash, the dataset hash, the seed and the code commit (`*_summary.json` -> `metadata`).

| Folder | Produced by | Contents |
|---|---|---|
| `data_quality/` | `python -m project57 prepare --out reports/data_quality` | Validation report, scope and quality summary, series catalogue, anomaly flags (flags are for investigation, no record was removed) |
| `metrics/baselines/` | `python -m project57 baselines --out reports/metrics/baselines` | Baseline results on the **validation** period only: forecast baselines by lead, lead bucket, commodity, price type and staleness; hidden-month interpolation baselines by gap length |

Important:
- These are results of **naive baselines**, not of machine-learning models. No model was trained and none has been selected.
- The split dates in the configuration are **provisional** (technical decision T6). Changing them changes every number.
- The protected **test** period has not been evaluated. It runs only with the explicit `--allow-test` flag and is meant for the final evaluation.
- Metrics are on the original UGX-per-unit scale. Pooled values mix commodities with very different price levels, so per-commodity tables are the more informative ones.
- Anomaly counts here use a stricter definition than the earlier audit's figure of 488: only changes between **adjacent** months in the food scope are counted as `jump` flags.
