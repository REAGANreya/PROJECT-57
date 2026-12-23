# PROJECT-57

Development and Evaluation of a Machine Learning Model for Agricultural Commodity Price Estimation and Forecasting in Uganda.

## Description

The project will compare machine-learning models that estimate and forecast monthly prices of agricultural commodities in Uganda, to support farmers' marketing and planting decisions. Forecasts will cover up to six months ahead, for the markets and commodities present in the dataset, including refugee-settlement markets. Coverage is limited to what the dataset contains. The dataset has 43 markets in 37 districts, so it does not cover all of Uganda.

Candidate models: Linear Regression, Decision Tree, Random Forest, Gradient Boosting, XGBoost (if justified), and naive baselines. They will be compared with chronological, rolling-origin validation using MAE, RMSE, R² and supplementary metrics. The best model will be chosen from test results, by commodity and forecast horizon.

Model outputs are statistical estimates, not guaranteed transaction prices.

## Current status

**Phase 0 (planning and documentation). No models have been trained, and no application or cloud resources exist.**

| Item | State |
|---|---|
| Exploratory data analysis | Started in `Untitled1.ipynb` (descriptive only, with known issues listed in the audit) |
| Repository and data audit | Done |
| Requirements and decisions | Documented, with open decisions listed |
| Implementation roadmap | Documented |
| Data cleaning, features, models, evaluation | Not started |
| Prediction API, farmer dashboard, hosting | Not started |

## Repository contents

| Path | Purpose |
|---|---|
| `wfp_food_prices_uga.csv` | Original dataset (31,940 rows, 16 columns, 2006-01 to 2026-07). Not modified. |
| `Untitled1.ipynb` | Preliminary exploratory notebook. Not modified. |
| `docs/audit/PROJECT57_INITIAL_AUDIT.md` | Repository, notebook and dataset audit. |
| `docs/PROJECT_REQUIREMENTS.md` | Confirmed decisions, recommendations and open decisions. |
| `docs/TECHNICAL_IMPLEMENTATION_ROADMAP.md` | Pipeline stages, validation design, phases. |
| `docs/DATA_DICTIONARY.md` | Description of every column in the dataset. |

The dataset source, retrieval date and licence are not documented in the repository yet.

## Next step

Settle the open decisions in `docs/PROJECT_REQUIREMENTS.md` (section 11), then start Phase 1 (project setup) and Phase 2 (data scope and quality).
