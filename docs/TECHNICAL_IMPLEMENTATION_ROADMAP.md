# PROJECT 57: Technical Implementation Roadmap

This is a plan. Nothing described here has been implemented, trained or deployed. Requirements and labels ([CONFIRMED], [VERIFIED], [RECOMMENDED], [OPEN]) are defined in `docs/PROJECT_REQUIREMENTS.md`. Evidence for the verified facts is in `docs/audit/PROJECT57_INITIAL_AUDIT.md`.

Language and tooling are recommendations. Python 3.12 was the kernel version recorded in the existing notebook **[VERIFIED]**.

---

## 1. Principles

1. **[CONFIRMED]** Raw data is preserved. Stages are separated: cleaning, feature engineering, training, evaluation.
2. **[RECOMMENDED]** Every stage reads files and writes files. A stage never edits its input.
3. **[RECOMMENDED]** Decisions that affect results (scope, thresholds, selection rule) are written in a document and committed before the experiments that depend on them are run.
4. **[RECOMMENDED]** Results are never typed by hand into reports. Tables come from saved output files.
5. **[RECOMMENDED]** Existing files are not renamed or moved without owner approval.

---

## 2. Data flow

```
raw CSV (read only)
   │
   ▼  Stage 1: cleaning/validation
interim/clean_prices            + anomaly_flags + series_catalog
   │
   ▼  Stage 2: feature engineering (per series, past-only)
processed/features_h{1..6}
   │
   ▼  Stage 3: training (rolling-origin, per model)
models/ + predictions/ (out-of-sample predictions with origin, horizon, model)
   │
   ▼  Stage 4: evaluation
reports/metrics/ (MAE, RMSE, R², supplementary; per commodity and horizon)
   │
   ▼  Stage 5: selection and support table
supported_series (series x horizon x chosen model x reliability state)
```

The application, when built, reads only `supported_series`, history, and forecasts. It does not compute features or train.

---

## 3. Stage specifications

### Stage 1: Cleaning and validation
Inputs: raw CSV.
Outputs: cleaned table, anomaly table, series catalogue, data-quality report.

Tasks:
- Parse `date` to a month period. **[VERIFIED]** All dates are the 15th of a month.
- Define the series key (`market_id`, `commodity_id`, `pricetype`). **[VERIFIED]** The key (date, market, commodity, pricetype, unit) has no duplicates, and unit is constant within a series.
- Create the series catalogue: first and last month, number of observations, missing months inside the span, and eligibility flags from the requirements.
- Create the lookup tables that drive the farmer inputs: district to markets, category to commodities, commodity to unit, (market, commodity) to available price types.
- Anomaly investigation (not deletion):
  - Known: Gulu, Maize (white), 2021-06-15, price 2 **[VERIFIED]**.
  - Known: 488 month-to-month changes above 2x or below 0.5x, for example Lira Beans Wholesale 2022-01 to 2022-03 and Owino Plantains 2012 to 2014 **[VERIFIED]**.
  - Method: robust per-series checks (for example deviation from a rolling median, using past and future values is allowed here because this is a data audit, not a feature). Classify each flag as confirmed error, plausible shock, or unresolved. Evidence is recorded in the anomaly table. Corrections, if any, are applied as a documented overlay and never to the raw file.
- Record a checksum of the raw file.

Exit criteria: documented cleaning rules; row counts before and after; no row removed without a reason code.

### Stage 2: Feature engineering
Inputs: cleaned table, series catalogue.
Outputs: one feature table per forecast horizon (or one table with an `h` column).

Design:
- Unit of observation: (series, forecast origin month, horizon h in 1..6). Target is the price at origin + h.
- Target transformation: log price is recommended. Metrics are reported on the UGX scale.
- Features, using data up to and including the origin only:
  - Lags of the series (for example 1, 2, 3, 6, 12 months back from origin), with missing values left explicit.
  - Rolling statistics computed after shifting (mean, standard deviation, min, max over past windows).
  - Months since the last observation, and count of observations in the past window.
  - Calendar features of the target month (month of year, cyclic encoding). This is allowed because the target month is known in advance.
  - Series attributes: commodity, category, market, district, latitude and longitude, price type, refugee-settlement flag. The refugee flag is derived from the text "(refugee settlement)" in the market name **[VERIFIED]** that all 13 such markets follow; it is not a column in the dataset.
- Excluded: `usdprice`; any value dated after the origin; same-month values of other commodities.
- Missing months: not interpolated before splitting. Handling (for example native missing-value support in tree models, or explicit missing indicators) is decided per model and documented.

Exit criteria: a leakage test suite passes (section 5).

### Stage 3: Training and tuning
- Baselines first (last value, same month last year, seasonal naive with drift).
- Models: Linear Regression, Decision Tree Regressor, Random Forest Regressor, Gradient Boosting Regressor, XGBoost (if justified, see below).
- Linear Regression needs scaling and encoding of categorical features; tree models do not need scaling. Each model uses a `Pipeline` so preprocessing is fitted only on the training window.
- Model scope options to be compared (decision by results):
  - A. One global model per horizon across series, with series identifiers as features.
  - B. One model per commodity (and price type).
  - C. Per-series statistical baseline (optional).
- Tuning: time-aware only, inside the training window before each origin, or on a validation period before the final holdout. A fixed random seed and package versions are saved with every run.
- XGBoost is justified when it can be run with the same features and folds, since the data is tabular with missing values. It is dropped from the final comparison only if it is unavailable or clearly not competitive on the validation results.

### Stage 4: Evaluation
- Rolling-origin evaluation. Origins advance month by month (or every k months if run time requires; document it).
- Metrics: MAE, RMSE, R² **[CONFIRMED]**, plus MASE, MAPE or sMAPE, bias, and interval coverage if applicable **[RECOMMENDED]**.
- Breakdowns: by commodity, by horizon (1 to 6), by price type, by refugee-settlement versus other markets, by market, and by period. Report counts so that small samples are visible.
- Chronological and leave-market-out results are reported separately.
- R² is reported next to the baseline's R² because level shifts over time can make R² look good for a naive forecast.
- Final holdout is scored once, after the selection rule is frozen.

### Stage 5: Selection and the support table
- Selection rule is written before the holdout is scored. Draft: per commodity and horizon, choose the model with the lowest MAE on rolling-origin validation among those that beat the best naive baseline. If none beats it, the baseline is used or the series is marked low reliability.
- The `supported_series` table lists, for each series and horizon: chosen model, validation error, reliability state (supported, low reliability, stale, unsupported) and reasons.
- Uncertainty: derive prediction intervals from out-of-sample residuals per horizon, for example empirical quantiles, and include them only if empirical coverage on held-out data is close to the nominal level **[RECOMMENDED]**.
- This table drives the dropdown options and warnings in the future application.

---

## 4. Proposed prediction workflow (for the later application)

**[CONFIRMED]** Input order: District, Market, Category, Commodity, Unit, Price type, Forecast date. See `docs/PROJECT_REQUIREMENTS.md` section 4.

```
1 District        ← distinct districts present in supported_series
2 Market          ← markets of the district present in supported_series
3 Category        ← categories with supported series at the market
4 Commodity       ← commodities of the category at the market
5 Unit            ← read from the lookup (automatic, read only)
6 Price type      ← shown only if both Retail and Wholesale exist for (market, commodity)
7 Forecast date   ← months 1..6 after the series' last observation (see open decision 4)
          │
          ▼
lookup supported_series[market, commodity, pricetype, h]
   ├─ unsupported → message with reason
   └─ supported or low reliability → return:
        point estimate (UGX per unit), unit, currency,
        historical series, forecast path for h = 1..6 (where supported),
        interval or historical error (where validated),
        model version, last observation date, warnings
```

Notes:
- The path for horizons 1 to 6 is shown only for horizons that are supported for that series. Unsupported horizons are shown as unavailable.
- No free text input. All fields are choices from the lookup.
- Output language states that the figure is a statistical estimate.

---

## 5. Leakage controls and tests

**[CONFIRMED]** Prevent leakage from `usdprice`, future observations, and improperly constructed rolling features.

Automated tests (to be written in the implementation phase):

| Test | What it checks |
|---|---|
| Feature allow-list | `usdprice` and the target are not among the model inputs. |
| Timestamp test | For each row, every source observation used in features has date <= origin. |
| Shift test | Rolling features on a synthetic series change only when past values change. Changing a value after the origin leaves features unchanged. |
| Split test | Training origins are strictly before validation origins. For horizon h, the training targets end at or before the validation origin. |
| Fit-on-train test | Encoders and scalers are fitted on the training window only (checked by refitting with the validation data altered). |
| Pricetype test | No feature mixes Retail and Wholesale of the same series group. |
| Unit test | No pooled computation across different units without scaling. |

Horizon note: for a model trained at origin T and horizon h, training pairs must have their target date at or before T. Using pairs whose target falls after T is a common leak.

---

## 6. Proposed repository layout

Created only when the relevant phase starts. Moving the existing notebook or CSV needs owner approval.

```
PROJECT-57/
├── README.md
├── wfp_food_prices_uga.csv          # existing, unchanged
├── Untitled1.ipynb                  # existing, unchanged
├── requirements.txt                 # Phase 0
├── .gitignore                       # Phase 0
├── docs/
│   ├── audit/PROJECT57_INITIAL_AUDIT.md
│   ├── PROJECT_REQUIREMENTS.md
│   ├── TECHNICAL_IMPLEMENTATION_ROADMAP.md
│   └── DATA_DICTIONARY.md
├── data/
│   ├── interim/                     # Stage 1 outputs
│   └── processed/                   # Stage 2 outputs
├── notebooks/                       # new analysis notebooks, numbered
├── src/project57/
│   ├── data/  features/  models/  evaluation/
├── tests/                           # leakage and unit tests
├── reports/
│   ├── figures/
│   └── metrics/
└── configs/                         # scope, thresholds, seeds
```

Whether raw data stays in the repository root or moves to `data/raw/` is **[OPEN]**.

---

## 7. Phases

Each phase ends with a review. Nothing in phases 6 to 8 starts without explicit owner approval.

| Phase | Goal | Deliverables | Exit criterion |
|---|---|---|---|
| 0. Documentation (this task) | Record decisions | Requirements, roadmap, data dictionary, README | Owner reviews the open decisions |
| 1. Project setup | Reproducible environment | `requirements.txt` with pinned versions, `.gitignore`, folder skeleton, raw-data checksum, source and licence note | Fresh clone installs and runs a smoke test |
| 2. Data scope and quality | Trusted, scoped data | Cleaning rules, series catalogue, lookup tables, anomaly table, scope decisions (open items 1 to 3, 6) | Reviewed anomaly table; rule document committed |
| 3. EDA completion | Understand behaviour | Per-series gaps, per-commodity price distributions, seasonality, trend, inflation effects, market comparisons, refugee versus town markets | Notebook with conclusions |
| 4. Validation framework and baselines | Fair test bench | Rolling-origin splitter, metric functions, baselines, leakage tests | All leakage tests pass; baseline results saved |
| 5. Model comparison | Evidence for model choice | Results for all candidate models by commodity and horizon, ablations (global vs per-commodity, with and without flagged anomalies) | Results reproducible from config and seed |
| 6. Selection, holdout and support table | Final model decision | Frozen selection rule, one-time holdout score, `supported_series`, uncertainty assessment | Report with tables generated from saved outputs |
| 7. Prediction service and farmer interface (later) | Make results usable | Lookup-driven API and interface following section 4 | Requires approval; no work before Phase 6 |
| 8. Hosting (later, optional) | Deploy | Cloud design reviewed for cost and security before anything is created | Requires approval and a budget decision |

### Hosting notes (not started, nothing created)
The audit proposed an architecture (S3 for data, a container or Lambda API, Amplify for a web front end, RDS or DynamoDB for history). The data is about 4 MB and forecasts can be pre-computed monthly, so no always-on training or inference endpoint is needed. These are recommendations only. No AWS resources have been created and none will be without owner approval.

---

## 8. Risks

| Risk | Evidence | Mitigation |
|---|---|---|
| Short history for most series | Row counts per year rise from about 570 in 2018 to 2,900 in 2021 and about 5,000 later **[VERIFIED]** | Report per-series history; restrict horizons by evidence |
| Irregular observations | About 31% of months missing inside series spans **[VERIFIED]** | Past-only feature handling; models that accept missing values |
| Level shifts and inflation (nominal UGX) | Visible rise in 2022 in the notebook output **[VERIFIED]** | Log target, differences, baselines with drift; evaluate across regimes |
| Correlated refugee-settlement markets | 13 markets share 33 commodities and dates **[VERIFIED]** | Group-aware evaluation |
| Anomalous values | 1 implausible price and 488 large jumps **[VERIFIED]** | Investigated flags, results with and without |
| Overstated coverage | 43 markets in 37 districts **[VERIFIED]** | Wording from data; no national claims |
| Misuse as a transaction price | Requirement | Mandatory disclaimer text |
| Data source, date and licence unknown | Not documented in the repository **[VERIFIED]** | Owner to supply (open decision 9) |

---

## 9. Remaining decisions

See `docs/PROJECT_REQUIREMENTS.md` section 11 (items 1 to 10). Items 1 to 4, 6 and 7 must be settled before Phase 2 ends and Phase 5 begins. Item 9 should be answered before anything is published.
