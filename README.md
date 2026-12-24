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

**Model comparison:** simple baseline rules (last price, last price plus average growth, same month of earlier years) against Linear Regression, Ridge, Decision Tree, Random Forest, Gradient Boosting and HistGradientBoosting from scikit-learn, evaluated chronologically with MAE, RMSE and R², by horizon, commodity and market type. The model is chosen from evidence, not by R² alone, and no final selection has been made.

Outputs are statistical estimates, not guaranteed transaction prices.

## Current status

**Data preparation, exploratory analysis, an investigation of suspicious prices, feature engineering, baselines and a comparison of six scikit-learn models are done on the validation period. No final model has been selected, the protected test period has not been used, and no application or cloud resources exist.**

| Item | State |
|---|---|
| Requirements, roadmap, data dictionary | Aligned (see `docs/`) |
| Notebooks 01 to 04 (EDA and anomaly investigation, preparation and features, baselines and models, evaluation) | Executed; outputs are stored in the notebooks |
| Suspicious prices | 224 flagged records reviewed: 4 strongly suspected errors (including the 2 UGX/kg record), 49 possible errors, 23 uncertain, 148 plausible movements. Nothing deleted or changed; effect on models measured (`docs/ML_EXPERIMENT_RESULTS.md`) |
| Candidate models (Linear Regression, Ridge, Decision Tree, Random Forest, Gradient Boosting, HistGradientBoosting) | Compared with baselines. **Random Forest recommended as primary candidate for horizons up to about 6 months, Ridge as the stable companion; no final selection** |
| Daily estimation method | **Investigated, not implemented.** Recommendation awaits owner approval: `docs/audit/DAILY_PRICE_ESTIMATION_RECOMMENDATION.md` |
| More validation years, prediction intervals, test-period check | Not done |
| Prediction service, farmer dashboard, hosting | Not started |

## How the project is organised

A conventional data science workflow with standard libraries: **pandas** and **NumPy** for data, **Matplotlib** and **Seaborn** for charts, **scikit-learn** for preprocessing, models and metrics, **Jupyter** for the analysis.

| Path | Purpose |
|---|---|
| `notebooks/01_exploratory_data_analysis.ipynb` | Dataset overview, quality checks, food filtering, markets, retail vs wholesale, prices and outliers, trends, seasonality, missing months, series density |
| `notebooks/02_data_preparation_and_feature_engineering.ipynb` | Data checks, **investigation of flagged prices**, dates, features from the past only, targets, leakage check, chronological split |
| `notebooks/03_baseline_and_model_development.ipynb` | Baseline rules, six scikit-learn models with one chronologically tuned setting each, **sensitivity runs on three data versions**, saving predictions |
| `notebooks/04_model_evaluation_and_comparison.ipynb` | MAE, RMSE and R² by horizon, commodity, market type and history; **sensitivity to suspicious records**; model scorecard and recommendation |
| `src/project57/data.py` | Load the CSV, data checks, food filter, suspicious-price flags |
| `src/project57/anomalies.py` | Evidence and verdict for each flagged record; leaving records out of an experiment without changing the data |
| `src/project57/features.py` | Monthly series to a table of features and targets |
| `src/project57/models.py` | scikit-learn pipelines, choosing settings on a chronological split inside the training data |
| `src/project57/evaluation.py` | Chronological split, baselines, metrics, comparison with the best baseline |
| `tests/` | 33 pytest tests (data checks, anomaly review, leakage, features, split, metrics, pipelines) |
| `.github/workflows/ci.yml` | Runs the tests and executes the notebooks on GitHub (the environment used to build this project could not install the libraries) |
| `reports/` | Predictions written by notebook 03, the settings used, and `flagged_records_review.csv` (every flagged record with its evidence and verdict) |

`Untitled1.ipynb` is the earlier exploratory notebook, kept unchanged; notebook 01 covers the same questions and fixes its main weaknesses.

## Running it

Python 3.10 or newer, from the repository root:

```bash
pip install -r requirements.txt
pip install -e .
pytest                                                     # tests
jupyter notebook notebooks/                                # open and run the notebooks in order (01 to 04)
# or, without the browser:
jupyter nbconvert --to notebook --execute --inplace notebooks/0*.ipynb
```

Notebooks 02 and 03 write files that 03 and 04 read, so run them in order. Execution takes about 10 minutes (the boosting models are the slowest).

**Project rules kept:** food commodities only; all markets in the file (no claim about markets that are absent); `Maize` and `Maize (white)` separate; Retail and Wholesale separate; original units; target is the price in UGX; `usdprice` is never a feature; chronological splitting only (no random splitting); preprocessing fitted on training rows only; the original CSV is never modified (its SHA-256 is checked); no external data and no dataset refresh.

## Documentation

| Path | Purpose |
|---|---|
| `wfp_food_prices_uga.csv` | Original dataset (31,940 rows, 16 columns, 2006-01 to 2026-07). Not modified. |
| `docs/PROJECT_REQUIREMENTS.md` | Confirmed requirements, working specifications, open decisions. |
| `docs/TECHNICAL_IMPLEMENTATION_ROADMAP.md` | Planned stages, validation design, phases, risks (the code implements a simplified part of it). |
| `docs/DATA_DICTIONARY.md` | Every dataset column, coverage, quality issues. |
| `docs/ML_EXPERIMENT_RESULTS.md` | Summary of the first model comparison and the recommendation for the next stage. |
| `docs/audit/` | Initial audit, date-based estimation assessment, daily estimation recommendation (not implemented) and its small evidence script. |

The dataset source, retrieval date and licence are not documented in the repository yet.

## Next step

Follow the recommendation in `docs/ML_EXPERIMENT_RESULTS.md`: more validation years, prediction intervals, a rule that chooses between the model and the baselines by commodity and horizon, ask the data owner to check the four strongly suspected records against the WFP source, then a single check on the test period. Review the daily estimation recommendation and the owner decisions in `docs/PROJECT_REQUIREMENTS.md` section 13.3 in parallel.
