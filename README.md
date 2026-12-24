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

**Data preparation, evaluation framework, exploratory analysis, feature engineering and a first machine-learning comparison on the validation period are implemented. No final model has been selected, the protected test period has not been used, and no application or cloud resources exist.**

| Item | State |
|---|---|
| Requirements, roadmap, data dictionary | Aligned (see `docs/`) |
| Data loading, validation, food scope, series, anomaly flags | Implemented and tested |
| Evaluation framework (chronological periods, rolling-origin cases, hidden-month cases, baselines, metrics, leakage guards, configuration) | Implemented and tested |
| Notebooks 01 to 05 (EDA, features, baselines, ML experiments, comparison) | Executed, outputs stored, reproduction tested (`notebooks/README.md`) |
| Feature engineering (54 leak-free features) | Implemented and tested (`src/project57/ml/features.py`) |
| Candidate models (linear, ridge, lasso, decision tree, random forest, extra trees, histogram gradient boosting) | Implemented from scratch and compared on the validation period; **no winner selected** (`docs/ML_EXPERIMENT_RESULTS.md`) |
| scikit-learn / XGBoost comparison, tuning, extra validation years | Not done (packages could not be installed in the build environment) |
| Daily estimation method | **Investigated, not implemented.** Recommendation awaits owner approval: `docs/audit/DAILY_PRICE_ESTIMATION_RECOMMENDATION.md` |
| Prediction service, farmer dashboard, hosting | Not started |

## Running the code

The code uses only the Python standard library (Python 3.11 or newer). From the repository root:

```bash
export PYTHONPATH=src
python -m unittest discover -s tests -t .                          # 85 tests, about 1 minute (includes re-executing the notebooks)
python -m project57 prepare       --out reports/data_quality       # validate, apply scope, write quality outputs
python -m project57 baselines     --out reports/metrics/baselines  # naive baselines on the validation period
python -m project57 ml-experiment --out reports/ml                 # candidate models (cached; add --force to recompute, about 11 minutes)
python -m project57 ml-ablation   --out reports/ml                 # feature and target ablations (about 12 minutes)
python -m project57.nbexec notebooks/05_model_evaluation_and_comparison.ipynb   # execute a notebook, storing its outputs
```

| Path | Purpose |
|---|---|
| `configs/experiment_default.json` | Scope, thresholds, provisional split dates, leads, seed, dataset checksum, model settings |
| `src/project57/data/` | Loading (read-only, checksum check), validation, scope, series, anomaly flags, preparation |
| `src/project57/evaluation/` | Cases, chronological splits, baselines, metrics, leakage guards, runner |
| `src/project57/ml/` | Features, from-scratch linear and tree models, experiment runner, analysis, ablations |
| `src/project57/eda.py`, `reporting/`, `nbexec.py` | EDA helpers, dependency-free tables and SVG charts, notebook executor |
| `notebooks/` | The five analysis notebooks |
| `tests/` | Unit tests and end-to-end checks on the real dataset |
| `reports/` | Generated quality, baseline and model results (see `reports/README.md`) |

What the foundation guarantees: the raw CSV is read only and its SHA-256 is verified; non-food commodities are excluded and nothing else is changed; `Maize` and `Maize (white)`, and Retail and Wholesale, stay separate series; original units are kept; missing months are never filled; suspicious records are flagged, not removed; features and baselines read series only through an information-limited view; a validation case is predicted only by a model fitted at or before its origin; and the test period is protected unless `--allow-test` is given.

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
| `docs/ML_EXPERIMENT_RESULTS.md` | Summary of the first model comparison and the recommendation for the next stage. |
| `docs/audit/PROJECT57_INITIAL_AUDIT.md` | Initial audit snapshot (see its addendum for superseded recommendations). |

The dataset source, retrieval date and licence are not documented in the repository yet.

## Next step

Follow the recommendation in `docs/ML_EXPERIMENT_RESULTS.md`: add earlier validation years and seeds, investigate the staple commodities where the models do not beat the baselines (`Maize (white)`, `Maize flour`, `Oil (vegetable)`), tune and repeat with scikit-learn, and decide per commodity and lead bucket. Review the daily estimation recommendation and the owner decisions in `docs/PROJECT_REQUIREMENTS.md` section 13.3 in parallel.
