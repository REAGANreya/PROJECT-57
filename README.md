# PROJECT-57

Development and Evaluation of a Machine Learning Model for Agricultural Commodity Price Estimation and Forecasting in Uganda.

## Description

The project develops and compares machine-learning models that estimate monthly prices of food commodities in Uganda from historical price patterns, temporal information and market characteristics, to support farmers' marketing, selling and production decisions. The model comparison and evaluation is the central academic deliverable.

- **Scope:** all food commodities (processed and unprocessed) in all suitable markets of the dataset, including refugee-settlement markets. Non-food commodities are excluded. The dataset has 43 markets in 37 districts, so coverage is limited to what it contains and does not claim to cover all of Uganda.
- **Forecasting:** monthly, up to six months ahead of the farmer's **request date** (not of the last observation). The dataset ends in 2026-07, so a request in December 2026 for January to June 2027 needs forecasts 6 to 11 months beyond the data. The model learns multi-year seasonal patterns (for example earlier Januaries for a January forecast) and does not just repeat the last price. The latest actual observation date is always disclosed.
- **Farmer inputs (fixed order):** District, Market, Category, Commodity, Unit (automatic), Price type, Forecast date. Everything else is an internal feature.
- **Models compared:** naive and seasonal-naive baselines, Linear Regression, Decision Tree, Random Forest, Gradient Boosting, XGBoost (if justified), and time-series models where feasible. They are evaluated with chronological, rolling-origin validation using MAE, RMSE, R² and supplementary metrics, by commodity and forecast horizon. The best model is chosen from test results.
- Outputs are statistical estimates, not guaranteed transaction prices. Some market-commodity combinations will be reported as unsupported or unreliable.

## Current status

**Phase 0: planning and documentation. No models have been trained, and no application or cloud resources exist.**

| Item | State |
|---|---|
| Repository and data audit | Done (initial snapshot) |
| Requirements and roadmap | Documented; confirmed decisions updated; open decisions listed |
| Data dictionary | Documented |
| Exploratory analysis | Started in `Untitled1.ipynb` (descriptive only; issues listed in the audit) |
| Data cleaning, features, models, evaluation | Not started |
| External data (weather, fuel, exchange rate and others) | Not obtained; no source verified |
| Prediction service, farmer dashboard, hosting | Not started and lower priority than modelling |

## Repository contents

| Path | Purpose |
|---|---|
| `wfp_food_prices_uga.csv` | Original dataset (31,940 rows, 16 columns, 2006-01 to 2026-07). Not modified. |
| `Untitled1.ipynb` | Preliminary exploratory notebook. Not modified. |
| `docs/PROJECT_REQUIREMENTS.md` | Confirmed requirements, recommendations, open decisions. |
| `docs/TECHNICAL_IMPLEMENTATION_ROADMAP.md` | Forecast set-up, features, leakage controls, validation, phases, risks. |
| `docs/DATA_DICTIONARY.md` | Every dataset column, coverage, quality issues. |
| `docs/audit/PROJECT57_INITIAL_AUDIT.md` | Initial audit snapshot (see its addendum for superseded recommendations). |

The dataset source, retrieval date and licence are not documented in the repository yet.

## Next step

Settle the open decisions in `docs/PROJECT_REQUIREMENTS.md` (section 12.2), then start Phase 1 (setup) and Phase 2 (data scope and quality).
