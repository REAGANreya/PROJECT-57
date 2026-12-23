# PROJECT-57

Development and Evaluation of a Machine Learning Model for Agricultural Commodity Price Estimation and Forecasting in Uganda.

## Description

Project 57 is a machine-learning system that estimates and forecasts agricultural commodity prices in Uganda. A farmer selects a location, commodity, price type and date, and the model estimates the price for that date using patterns learned from historical data. The development, comparison and evaluation of the model is the central academic deliverable.

One farmer-facing workflow supports three kinds of date:
- **Historical dates:** the price is estimated by the trained model. A recorded price is not retrieved and presented as the model's prediction.
- **The current date:** the website reads it automatically.
- **Future dates:** up to six months after the current date. The window is not shortened because the dataset ends earlier. Instead, forecast reliability is evaluated at different distances from the latest data and shown with each estimate.

**Farmer inputs (fixed order):** District, Market (filtered by district), Category, Commodity (filtered by category), Unit (automatic), Price type (Retail or Wholesale where available), Date (calendar picker). Any calendar date can be selected. Everything else is an internal model feature.

**Limits of monthly data:** the dataset has one record per series per month, always dated the 15th. It contains no information about differences between days inside a month, so the estimate for any date describes the price level of that month, and the interface will say so. This is a documented limitation, not a restriction on the date picker.

**Seasonal learning:** the model learns historical relationships across multiple years. For example, an estimate for January 2027 can draw on January prices of earlier years together with other price movements. The seasonal pattern in the data is real but modest and unstable, so its value is tested rather than assumed.

**Scope:**
- All food commodities in the dataset, processed and unprocessed. Non-food commodities are excluded.
- All markets in the dataset, including refugee-settlement markets. The dataset has 43 markets in 37 districts, so coverage is limited to what it contains and does not claim to cover all of Uganda.
- `Maize` and `Maize (white)` are separate commodities and are never merged.
- The WFP dataset is the only required data. No external datasets and no dataset refresh are required.

**Model comparison:** naive and seasonal-naive baselines, Linear Regression, Decision Tree, Random Forest, Gradient Boosting, XGBoost (if justified), and time-series models where feasible. Whether one model, several specialised models or a hybrid is used is decided by evaluation. Evaluation uses chronological, rolling-origin validation and hidden-month tests, with MAE, RMSE, R² and supplementary metrics, by date case, distance from the latest data, and commodity.

Outputs are statistical estimates, not guaranteed transaction prices.

## Current status

**Phase 1 (data preparation) and Phase 2 (evaluation framework) are implemented. No machine-learning model has been trained or selected, and no application or cloud resources exist.**

| Item | State |
|---|---|
| Requirements, roadmap, data dictionary | Aligned (see `docs/`) |
| Daily estimation method | **Investigated, not implemented.** Recommendation awaiting owner approval: `docs/audit/DAILY_PRICE_ESTIMATION_RECOMMENDATION.md`. The requirement that different dates within a month give different estimates supersedes the monthly-level working specification in the other documents until they are updated after approval |
| Data loading, validation, food scope, series, anomaly flags | Implemented and tested |
| Evaluation framework (chronological periods, rolling-origin cases, hidden-month cases, baselines, metrics, leakage guards, configuration) | Implemented and tested |
| Baseline results on the validation period | Generated (`reports/metrics/baselines/`); test period untouched |
| Candidate models (Linear Regression, trees, boosting, XGBoost, time-series) | Not started |
| Prediction service, farmer dashboard, hosting | Not started |

## Running the code

The foundation uses only the Python standard library (Python 3.11 or newer). From the repository root:

```bash
export PYTHONPATH=src
python -m unittest discover -s tests -t .                      # 48 tests
python -m project57 prepare   --out reports/data_quality       # validate, apply scope, write quality outputs
python -m project57 baselines --out reports/metrics/baselines  # naive baselines on the validation period
```

Layout:

| Path | Purpose |
|---|---|
| `configs/experiment_default.json` | Scope, thresholds, provisional split dates, leads, seed, dataset checksum |
| `src/project57/data/` | Loading (read-only, checksum check), validation, scope, series, anomaly flags, preparation |
| `src/project57/evaluation/` | Cases, chronological splits, baselines, metrics, leakage guards, runner |
| `tests/` | Unit tests and end-to-end checks on the real dataset |
| `reports/` | Generated quality and baseline results (see `reports/README.md`) |

What the foundation guarantees: the raw CSV is read only and its SHA-256 is verified; non-food commodities are excluded and nothing else is changed; `Maize` and `Maize (white)`, and Retail and Wholesale, stay separate series; original units are kept; missing months are never filled; suspicious records are flagged, not removed; baselines read series only through an information-limited view, and the test period is protected unless `--allow-test` is given.

## Repository contents

| Path | Purpose |
|---|---|
| `wfp_food_prices_uga.csv` | Original dataset (31,940 rows, 16 columns, 2006-01 to 2026-07). Not modified. |
| `Untitled1.ipynb` | Preliminary exploratory notebook. Not modified. |
| `docs/PROJECT_REQUIREMENTS.md` | Authoritative requirements: confirmed decisions, working specifications, open decisions. |
| `docs/TECHNICAL_IMPLEMENTATION_ROADMAP.md` | Date cases, features, architecture experiment, evaluation, phases, risks. |
| `docs/DATA_DICTIONARY.md` | Every dataset column, coverage, quality issues. |
| `docs/audit/DATE_BASED_PRICE_ESTIMATION_RECOMMENDATIONS.md` | Technical assessment and dataset evidence behind the date design. |
| `docs/audit/DAILY_PRICE_ESTIMATION_RECOMMENDATION.md` | Investigation of daily estimates from monthly data (recommendation only). |
| `docs/audit/PROJECT57_INITIAL_AUDIT.md` | Initial audit snapshot (see its addendum for superseded recommendations). |

The dataset source, retrieval date and licence are not documented in the repository yet.

## Next step

Review the daily estimation recommendation and the owner decisions in `docs/PROJECT_REQUIREMENTS.md` section 13.3, confirm the split dates, and then start the candidate model comparison on the validation period.
