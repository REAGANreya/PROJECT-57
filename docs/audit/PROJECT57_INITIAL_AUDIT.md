# PROJECT 57: Initial Technical Audit

Project: Development and Evaluation of a Machine Learning Model for Agricultural Commodity Price Estimation and Forecasting in Uganda.

Conventions used in this document:
- **[V]** Verified finding. Read directly from the repository files, or recomputed from the CSV with the Python standard library (`csv`, `statistics`). pandas was not available in the audit sandbox, so no notebook cell was re-executed.
- **[R]** Recommendation or proposal. Not yet tested.
- No models were trained, nothing was deployed, no AWS resources were created, and no existing file was modified. At the time of the audit, this `docs/audit/` file was the only addition.

> **Addendum (superseded items).** This audit is the initial snapshot. Later owner decisions in `docs/PROJECT_REQUIREMENTS.md` supersede the following recommendations below: (1) non-food commodities are excluded and processed foods are included (the "agricultural" list in the notebook and the section 4.2 scope suggestions are not used); (2) the forecast horizon is up to six months from the farmer's **request date**, not from the last observation, so longer distances from the data cutoff must be evaluated (not 1 to 6), and reliability is labelled by distance rather than the window being shortened; (3) the separate "estimation" task is merged into one date-based workflow covering historical, current and future dates, where historical dates are model estimates and not retrieved records, and any calendar date may be selected; (3b) `Maize` and `Maize (white)` stay separate, and no dataset refresh or external data is required; (4) the phase plan and architecture in sections 5 and 7 are replaced by the roadmap, with modelling and evaluation prioritised over application and hosting. Findings about the notebook and dataset remain unchanged.

---

## 1. Repository audit

### 1.1 Files [V]

| File | Size | Notes |
|---|---|---|
| `README.md` | 37 bytes | Contains only "# PROJECT-57 / Machine Learning Model". No description, setup, data source or licence. |
| `Untitled1.ipynb` | ~66 KB | 32 cells (31 with content, 1 empty trailing cell). Python 3 kernel, Python 3.12.14. Default name, not descriptive. |
| `wfp_food_prices_uga.csv` | ~4.0 MB | 31,940 rows, 16 columns. |

Git history [V]: two commits ("Initial commit", "Add files via upload"), single branch `main`.

Missing from the repository [V]: `requirements.txt` or environment file, `.gitignore`, `src/` code, tests, data dictionary, data provenance or retrieval date, licence, any model code or results, any docs.

### 1.2 Overall status
The project is at the **start of exploratory data analysis (EDA)**. No cleaning, feature engineering, target definition, modelling, evaluation or application code exists.

---

## 2. Notebook assessment (`Untitled1.ipynb`)

### 2.1 Cell by cell [V]

| Cells | Content | Status |
|---|---|---|
| 0-1 | Import pandas, load CSV | Complete. Relative path, so the notebook must run from the repo root. |
| 2, 4 | `df.shape` -> (31940, 16) | Complete. Cell 4 duplicates cell 2. |
| 3 | `df.head()` | Complete. |
| 5 | `isnull().sum()` -> all zeros | Complete. See 2.2 on what this does not prove. |
| 6 | `duplicated().sum()` -> 0 | Complete, but only tests exact full-row duplicates. |
| 7 | `nunique()` | Complete. |
| 8-11 | Counties (`admin2`) per district (`admin1`). Arua, Hoima and Nakapiripirit have 2 each. | Complete. |
| 12-14 | Markets per county. Arua/Terego, Isingiro/Bukanga and Kaabong/Dodoth have 2 each. | Complete. |
| 15-17 | Commodities per market. Output is truncated in the stored notebook. | Complete as exploration. Descriptive only. |
| 18-19 | Commodity list and counts | Complete. |
| 20 | Date range for "Maize" vs "Maize (white)" | Complete. Shows the two names cover different periods. |
| 21 | Convert `date` to datetime, `date.diff().value_counts()` | **Flawed.** See 2.2. |
| 22-23 | Earliest and latest dates | Complete. |
| 24-26 | Lira/Maize series: head, tail, observation count, date gaps | Partly flawed. The series mixes Wholesale and Retail (see 2.2). |
| 27-28 | Count of market-commodity series (638); 430 have >= 24 and 277 have >= 50 observations | Partly flawed. The grouping ignores `pricetype`. |
| 29-30 | Define 15 "agricultural" commodities; check units and price types | Started. `agri_df` is created but not used afterwards. |
| 31 | Empty | Unfinished. |

Cell execution counts are out of order (for example 1, 2, 4, 3, ... 26, 31, 34, 36), which means cells were run and edited non-linearly. The notebook may not reproduce top to bottom without re-running.

### 2.2 Potentially incorrect or misleading items [V unless marked]

1. **Cell 21 date-gap analysis is invalid.** `df["date"].diff()` is computed over the whole file in row order. It compares unrelated rows (different markets and commodities). The result (31,693 zero-day gaps) mostly reflects many observations sharing a date. It says nothing about reporting frequency. Gaps must be computed per series.
2. **Wholesale and Retail are mixed.** 856 (date, market, commodity) combinations have both a Retail and a Wholesale record. Cells 24-28 treat them as one series. This explains why Lira Maize has 236 observations but only 160 unique dates (cell 25), and the 76 zero-day gaps in cell 26. This is not a duplicate-data problem; it is a missing `pricetype` key.
3. **Cell 6 "0 duplicates"** is true only for fully identical rows. With `pricetype` and `unit` included, the date/market/commodity/pricetype/unit key also has zero duplicates (recomputed). The notebook never states which key defines a unique record.
4. **Cell 5 "no missing values"** is correct for null values, but the data has structural gaps instead (see 3.3).
5. **Cell 23 shows the latest date as 2026-07-15.** The repository has no information on when the CSV was retrieved. The sandbox clock was 2026-12-23, so these dates are not in the future relative to that clock. [R] Record the retrieval date and confirm the data provenance.
6. **Cell 22 `sort_values().head()`** prints the original row index, not the data; it is not an error but is harder to read than `.min()`/`.max()`.
7. The notebook has no markdown cells, no title, no conclusions and no plots. There are no price distribution checks.
8. The notebook's "agricultural" list (cell 29) includes Milk, Fish and Oil. This is a reasonable definition, but it is an unrecorded decision. Charcoal and Firewood are excluded.

### 2.3 What the notebook does not cover [V]
Price distributions, outliers, units across commodities, seasonality, trends, inflation or exchange rate, train/test thinking, target definition.

---

## 3. Dataset assessment (`wfp_food_prices_uga.csv`)

### 3.1 Structure [V]
31,940 rows by 16 columns: `date, admin1, admin2, market, market_id, latitude, longitude, category, commodity, commodity_id, unit, priceflag, pricetype, currency, price, usdprice`.

Notes:
- The file has no HXL tag row (the second row is data).
- `date` is stored as text (`YYYY-MM-15`). Every value is the 15th of a month.
- `price` and `usdprice` are floats. `market_id`, `commodity_id` are integers. All others are text.
- `currency` is UGX for every row. `priceflag` is `actual` for every row. Both are constant and carry no information.
- `commodity` to `commodity_id` is 1:1 (38 pairs). `market` to `market_id`/coordinates is 1:1 (43 markets).

### 3.2 Target variable [V and R]
- [V] The natural target is `price` (UGX per `unit`). `usdprice` is a derived column.
- [V] `usdprice` is `price` converted at a monthly rate. The implied rate (price / usdprice) ranges from about 1,544 to 4,030 UGX per USD, with a median of about 3,667. The minimum is inflated by rounding of a very small price (see 3.5).
- [R] Do not use `usdprice` as a predictor of `price`. It is a near-deterministic transformation of the target (leakage). Use only one of the two as the target.

### 3.3 Coverage [V]

**Dates:** 2006-01-15 to 2026-07-15. All 247 calendar months in that span appear at least once in the file. Row counts per year grow strongly: 45 (2006), 309 (2010), 957 (2019), 2,925 (2021), 4,639 (2022), about 5,000 per year (2023-2025), 1,965 (2026, partial). 2026 contains observations up to July.

**Markets:** 43 markets in 37 districts (`admin1`). 13 are refugee-settlement markets, with 16,592 rows in total (52% of the file). The other 30 markets have 15,348 rows.

**Commodities:** 38, of which 22 are non-food (tools, clothing, stationery, charcoal and similar). Rows by category: cereals and tubers 14,982, non-food 7,771, pulses and nuts 3,158, oil and fats 2,451, vegetables and fruits 1,199, miscellaneous food 803, meat/fish/eggs 802, milk and dairy 774.

**Commodity date range and market count (selected):**

| Commodity | First | Last | Markets |
|---|---|---|---|
| Maize | 2006-01 | 2022-05 | 5 |
| Maize (white) | 2011-04 | 2026-07 | 42 |
| Maize flour | 2010-01 | 2026-07 | 42 |
| Beans | 2008-01 | 2026-07 | 42 |
| Sorghum | 2011-04 | 2026-07 | 42 |
| Oil (vegetable) | 2015-01 | 2026-07 | 41 |
| Cassava flour | 2008-07 | 2026-04 | 29 |
| Millet | 2011-04 | 2026-01 | 28 |
| Plantains | 2008-07 | 2018-11 | 2 |
| Rice | 2006-01 | 2022-05 | 1 (Owino only) |
| Cassava (fresh), Fish (dry), Leafy vegetables, Milk (fresh), Salt, Millet flour | 2020-12 | 2026-07 | 13 (refugee settlements only) |

Observations for the modelling scope:
- "Maize" (ended 2022-05) and "Maize (white)" (started 2011-04) are separate commodity IDs. The notebook noticed this in cell 20. They overlap in time, so they are not a simple rename. Whether they are the same product is not known.
- Rice, Plantains, Fresh cassava, Milk and Fish have too few markets or too short a span for market-level forecasting.
- Staples with usable long history: Beans, Maize (white), Maize flour, Sorghum, Cassava flour, Millet, Oil (vegetable).

**Price types:** Retail 30,492 rows, Wholesale 1,448 rows. Wholesale exists in only four markets (Busia, Owino, Lira, Masindi), which also have retail records. Rice is wholesale only.

**Units:** KG 23,169, Unit 4,628, L 3,225, Packet 650, Pair 268. Every food commodity has one unit (KG, except Milk and Oil in L). Prices of different commodities are not comparable without commodity-level scaling.

**Series structure:** 646 series keyed on (market, commodity, pricetype). 438 have at least 24 monthly observations and 207 have at least 60. The notebook reports 638 series because it does not use `pricetype`.

**Temporal regularity:** Within the span of each series, about 31% of months are missing. Observations are not a complete monthly grid. Many series start late (refugee-settlement data from 2020-12) or end early (Kiboga ends 2014-04, Plantains ends 2018-11).

**Latest data:** Some markets stop earlier than the last file date. For example Busia, Lira, Masindi and Hoima end 2025-12, Kabale ends 2022-05, Mukono and Wakiso end 2025-04. The file's last month (2026-07) has only 195 rows.

### 3.4 Missing values and duplicates [V]
- No null, empty or `NA` values in any column.
- No fully duplicated rows.
- No duplicates on (date, market, commodity, pricetype, unit).
- 856 (date, market, commodity) combinations have both a Retail and a Wholesale record. These are legitimate, not duplicates.

### 3.5 Price distribution and unusual values [V]
- Overall price (all commodities, all units): min 2, median 2,000, mean about 3,158, 99th percentile about 21,945, max 66,608 (Fish (dry)). A pooled distribution is not meaningful because of mixed commodities and units.
- Per-commodity median prices differ by orders of magnitude (for example Cassava (fresh) about 625 per KG, Fish (dry) 20,000 per KG, Hoe 11,333 per unit).
- **Probable data-entry error:** one Maize (white) record in Gulu, 2021-06-15, has price 2 UGX/KG (usdprice 0.00057). Other Maize (white) prices have a median of 1,233 and the next-lowest values are far higher. Needs confirmation against the source before removal.
- **Volatile or suspicious series:** 488 month-to-month changes exceed 2x or fall below 0.5x within a (market, commodity, pricetype) series. Examples: Lira Beans Wholesale 1,515.65 -> 143.82 -> 1,884.46 (2022-01 to 2022-03); Owino Plantains 916.75 -> 3,791.75 (2012-09 to 2012-10). These are candidate outliers or unit/reporting errors and need review rather than automatic deletion.
- About 21% of consecutive observations within a series have exactly the same price as the previous one. This suggests rounded, carried-forward or administratively reported values for some series.
- Prices are nominal UGX across 20 years of inflation and exchange-rate change, so the series are non-stationary. The 2022 price rise is visible in the Lira Maize tail in the notebook (cell 24).

### 3.6 Suitability

**Regression (price estimation) [V/R]:** Suitable. 31,940 rows, no nulls, good categorical coverage. Caveat: only 6 predictors are meaningful in the raw file (market, commodity, date, unit, pricetype, coordinates). `admin1`, `admin2`, `market`, `market_id` and the coordinates are redundant with each other.

**Time-series forecasting [V/R]:** Suitable for a subset. The observations are monthly and irregular, with about 31% of months missing within series spans. A long-history subset (staples in the larger markets) is usable. Series with fewer than about 24 observations should be excluded from forecasting.

### 3.7 Data leakage risks [R, based on verified structure]
1. `usdprice` is derived from `price`. Exclude it from predictors.
2. Random train/test splitting leaks future information in time-ordered data. Use chronological splits.
3. Same-month Retail and Wholesale prices for the same market and commodity (856 pairs) are almost the same quantity. Using one as a feature for the other is leakage in a price-estimation task if the wholesale value would not be available.
4. Lag and rolling features must use only past values (shift before rolling). Imputation, scaling and encoding must be fitted on the training period only.
5. The `date` column fed as a numeric/ordinal variable to tree models cannot extrapolate. This is a modelling limitation, not leakage.
6. Duplicate-looking commodities (Maize / Maize (white); flour vs grain) can carry the same price signal under different IDs. Group them carefully in train/test design.
7. The 13 refugee-settlement markets share the same 33 commodities and date range. Their prices may be strongly correlated; treat them as a group when evaluating generalisation to unseen markets.

---

## 4. Proposed machine-learning workflow [R]

### 4.1 Two separate tasks

| | Task A: Price estimation | Task B: Price forecasting |
|---|---|---|
| Question | What is the price of commodity C in market M in month T? | What will the price of C in M be in month T+h? |
| Features known at prediction time | Commodity, market, month, season, location, price type, and optionally contemporaneous prices of other commodities in the same market | Only information available up to the forecast origin: lags, rolling statistics, seasonality, market/commodity identifiers |
| Use case | Fill gaps, estimate prices for unreported market-months | Planning for farmers, 1-3 month horizon |
| Primary validation | Time-ordered split and leave-market-out split (both reported) | Rolling-origin (expanding-window) evaluation |

Task B is the core of the project title. Task A must not be reported as forecasting.

### 4.2 Scope definition
1. Define the modelling population: retail prices of food commodities with long history (Beans, Maize (white), Maize flour, Sorghum, Cassava flour, Millet, Oil (vegetable)). Record Maize vs Maize (white) handling as an explicit decision.
2. Treat wholesale as a separate series or exclude it from the first version.
3. Exclude non-food items and series with fewer than a minimum number of observations (suggest 24; confirm by experiment).
4. Keep refugee-settlement markets in a flagged group. Decide whether to model them together with or separately from town markets.

### 4.3 Data preparation
- Parse dates; build one canonical key (market_id, commodity_id, pricetype) per series; sort by date.
- Data quality report: flag the 2 UGX Gulu value and the roughly 488 large month-to-month jumps. Keep flagged rows in a separate table; do not silently delete.
- Do not interpolate missing months before splitting. Handle gaps inside the feature pipeline with past-only logic.
- Target options: raw `price`, or log(price). Report metrics on the original UGX scale. Log transform is recommended because of skew and 20-year growth.

### 4.4 Features
- Calendar: month, quarter, cyclical encodings (sin/cos). Harvest and rainy-season structure in Uganda is bimodal in many regions; let the model learn it from month.
- Series identity: commodity, market, region, coordinates, price type, is_refugee_settlement.
- Forecasting only: lags 1, 2, 3, 6, 12; rolling mean and standard deviation over past 3 and 6 months (shifted); month-over-month change; months since the last observation.
- Estimation only: contemporaneous prices of other commodities in the same market and month, if available.
- Avoid `usdprice`, and avoid raw date ordinal for tree models.

### 4.5 Models

| Model | Role |
|---|---|
| Naive baselines | Last observed value; same month last year; seasonal naive. Required reference. Without it, scores cannot be interpreted. |
| Linear Regression | Linear baseline (with encoded categorical variables, optionally on log price). |
| Decision Tree Regressor | Interpretable non-linear baseline, depth-limited. |
| Random Forest Regressor | Main non-linear ensemble. |
| Gradient Boosting Regressor (scikit-learn) | Boosting comparison. |
| XGBoost | Appropriate here: tabular data with mixed categorical and numeric features, and handles missing lags natively. Include it as the fifth model, with the same features and validation folds. |

Optional later: ARIMA/SARIMA or ETS per series, as a statistical baseline for forecasting.

### 4.6 Validation
- **Forecasting (Task B):** rolling-origin evaluation. Train on data up to month T, predict T+1, T+2, T+3, then move the origin forward. Use `sklearn.model_selection.TimeSeriesSplit` or a custom splitter that works on calendar months, not row counts, because the file has many rows per month. Keep a final untouched holdout (suggest the last 12 months of data; confirm).
- **Estimation (Task A):** (a) chronological split, (b) leave-market-out grouped cross-validation (GroupKFold on market) to test generalisation to markets with no history.
- Tune hyperparameters inside the training window only (nested or time-aware).
- Fit all encoders, scalers and imputers on the training period only (use scikit-learn `Pipeline`).

### 4.7 Metrics
- MAE, RMSE and R², as required. Report on the original UGX/unit scale.
- Report per commodity and per forecast horizon, and a pooled figure. Because commodity prices differ in scale by orders of magnitude, pooled MAE and RMSE are dominated by expensive items. [R] Additionally report MAPE or a scaled error (MASE) as a supplementary measure. These are additions to, not replacements for, MAE/RMSE/R².
- R² on time-ordered data can be misleading when the level shifts over time. Always show the naive-baseline score next to it.
- Document the random seed, package versions and split dates for every run.

### 4.8 Acceptance
A model counts as useful only if it beats the naive baselines on the final holdout, per commodity, at the horizons that the dashboard shows.

---

## 5. Application architecture [R]

```
 WFP CSV / updates          (monthly refresh)
        |
   [S3 raw data] -> [ETL job: validation + cleaning] -> [S3 curated parquet]
                                                              |
                         [Training pipeline (SageMaker / local)] -> [Model registry in S3, versioned]
                                                              |
 Historical prices:  [DynamoDB or RDS PostgreSQL]    [Prediction API: FastAPI in container]
                                  \                      /
                                   [API Gateway + Lambda or App Runner/ECS]
                                                |
                          [Farmer dashboard: Amplify-hosted web app, Cognito optional]
```

### 5.1 ML layer
Python 3.12, scikit-learn, XGBoost, pandas (or Polars), joblib for model files. Training scripts live in a package (`src/`), not in notebooks. Experiment results saved as versioned CSV/JSON. MLflow is optional.

### 5.2 Prediction API
FastAPI. Endpoints, for example: `GET /health`, `GET /commodities`, `GET /markets`, `GET /prices/history?market=&commodity=`, `POST /predict/estimate`, `GET /forecast?market=&commodity=&horizon=`. Request validation with Pydantic. Responses include the model version and the training data end date. Batch forecasts can be precomputed monthly because the data is monthly; this avoids running live inference.

### 5.3 Dashboard
Mobile-first web app (many Ugandan farmers use phones with limited data). Charts of historical price and forecast per commodity and market, month-to-month change, market comparison. Consider local language support and an SMS/USSD channel later, since smartphone web access cannot be assumed. Framework options: React or Next.js on Amplify; Streamlit is an acceptable fast prototype for academic evaluation.

### 5.4 Historical price storage
Data is small (about 4 MB). Options:
- **Amazon RDS for PostgreSQL or Aurora Serverless:** best for relational queries across market/commodity/date and for joining forecasts to history. Recommended default.
- **DynamoDB:** cheap and serverless; fits key-based lookups (market#commodity as partition key, date as sort key) but is weaker for ad hoc analysis.
- **S3 + Athena:** good for the analytical/raw layer, not for a low-latency API.

### 5.5 AWS services (nothing created)

| Need | Service |
|---|---|
| Frontend hosting, CI/CD | AWS Amplify Hosting |
| User authentication (if needed) | Amazon Cognito |
| API | Amazon API Gateway with Lambda, or AWS App Runner / ECS Fargate for a containerised FastAPI |
| Data lake | Amazon S3 |
| Training and scheduled retraining | SageMaker (or an EventBridge-scheduled container) |
| Scheduled data refresh | EventBridge + Lambda/Step Functions |
| Database | RDS PostgreSQL or DynamoDB |
| Monitoring | CloudWatch |
| Secrets | Secrets Manager / SSM Parameter Store |
| Infrastructure as code | AWS CDK or Terraform |

Cost note: for a student project, Amplify + Lambda + S3 + a small database can stay within or near the free tier. SageMaker endpoints running 24/7 are not needed because forecasts can be batch-generated.

### 5.6 Risks
Data coverage is uneven (markets and commodities). Dashboard users need to see uncertainty and the data date. A "forecast" without error bands may be over-trusted. WFP data licence and attribution terms should be checked before publishing.

---

## 6. Recommended directory structure [R]

```
PROJECT-57/
├── README.md                    # purpose, data source, how to run
├── requirements.txt             # pinned versions
├── .gitignore
├── data/
│   ├── raw/                     # original CSV, never edited
│   │   └── wfp_food_prices_uga.csv
│   ├── interim/                 # cleaned, flagged records
│   └── processed/               # model-ready tables
├── notebooks/
│   ├── 01_eda_initial.ipynb     # existing Untitled1.ipynb moved here
│   └── 02_...                   # new analysis notebooks
├── src/project57/
│   ├── data/                    # load, validate, clean
│   ├── features/                # lags, calendar features
│   ├── models/                  # training, evaluation, baselines
│   ├── validation/              # chronological splitters
│   └── api/                     # FastAPI app
├── tests/
├── reports/
│   ├── figures/
│   └── metrics/
├── docs/
│   ├── audit/                   # this report
│   └── data_dictionary.md
├── app/                         # dashboard (Amplify)
└── infra/                       # CDK/Terraform (later)
```

The existing files should be moved only with the owner's approval; this audit did not move them.

---

## 7. Phased implementation plan [R]

| Phase | Goal | Main outputs | Exit criterion |
|---|---|---|---|
| 0. Setup | Reproducible project | README, requirements, .gitignore, folders, data dictionary, data provenance note | Fresh clone runs end to end |
| 1. Data audit and cleaning | Trusted dataset | Series key definition, flagged outliers (Gulu 2 UGX, large jumps), scope decision (commodities, price type, markets), cleaned table | Written cleaning rules, row counts before and after |
| 2. EDA completion | Understand behaviour | Per-series gaps, price distributions per commodity, seasonality, trend, inflation effects, plots | Findings documented in a notebook with markdown |
| 3. Baselines and validation framework | Fair comparison | Naive baselines, chronological splitter, metric functions with tests | Splitter test shows no future data in training |
| 4. Model development | Compare 5 models on both tasks | Linear, Tree, Forest, Gradient Boosting, XGBoost; MAE/RMSE/R² tables per commodity and horizon | Results reproducible from a seed and a config |
| 5. Model selection and error analysis | Choose and justify | Final holdout evaluation, residual analysis, feature importance | Selected model beats naive baselines on holdout |
| 6. API | Serve predictions | FastAPI, tests, container | Local API passes tests |
| 7. Dashboard | Farmer-facing prototype | Web app consuming the API | User feedback from a small sample |
| 8. AWS integration | Hosted version | Amplify, API hosting, database, scheduled refresh (infrastructure as code) | Approved by project owner before any resource is created |
| 9. Dissertation/report | Write-up | Methods, results, limitations | n/a |

---

## 8. Open questions for the project owner
1. Data source and retrieval date for the CSV (WFP via HDX?). Dates run to 2026-07; please confirm.
2. Are Maize and Maize (white) the same product for this project?
3. Is the target audience farmers in all districts, or specific regions and commodities?
4. Forecast horizon needed (1, 3, 6 months)?
5. Are refugee-settlement markets in scope for the farmer dashboard?
6. Constraints on AWS (account, budget, region)?
7. Permission to move/rename `Untitled1.ipynb` later.
