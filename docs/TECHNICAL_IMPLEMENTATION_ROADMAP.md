# PROJECT 57: Technical Implementation Roadmap

This is a plan. Nothing here has been implemented, trained or deployed. Labels ([CONFIRMED], [VERIFIED], [RECOMMENDED], [OPEN]) and the definitions of request month R, target month T, data cutoff D, latest actual observation L, lead k and staleness s are in `docs/PROJECT_REQUIREMENTS.md`. Python 3.12 was the kernel recorded in the existing notebook **[VERIFIED]**.

Priority **[CONFIRMED]**: the modelling and evaluation work is the central academic deliverable. Application and hosting work follow it and need separate approval.

---

## 1. Principles

1. **[CONFIRMED]** Raw data is preserved. Cleaning, feature engineering, training and evaluation are separate stages.
2. **[RECOMMENDED]** Each stage reads files and writes files. A stage never edits its input.
3. **[RECOMMENDED]** Decisions that affect results (scope, thresholds, selection rule, split dates) are committed in writing before the experiments that depend on them.
4. **[RECOMMENDED]** Result tables in reports are generated from saved output files, never typed by hand.
5. **[RECOMMENDED]** Existing files are not renamed or moved without owner approval.
6. **[CONFIRMED]** Missing months are never filled with invented actual observations.

---

## 2. Pipeline overview

```
raw CSV (read only, checksum recorded)
   │ Stage 1: validation and cleaning (food scope, flags, series catalogue)
   ▼
interim/  clean_prices, anomaly_flags, series_catalog, lookups
   │ Stage 2: feature engineering (origin-based, past-only)
   ▼
processed/  training pairs (series, origin, target month, lead k, features, target)
   │ Stage 3: training and tuning (baselines, ML models, time-series models)
   ▼
models/ + predictions/  (out-of-sample forecasts with origin, lead, model)
   │ Stage 4: evaluation (metrics by commodity, lead, price type, market group)
   ▼
reports/metrics/
   │ Stage 5: selection and support table
   ▼
supported_series  (series × lead → model, error, reliability state)
```

The future application reads only `supported_series`, the stored history and the forecasts. It does not train models or compute features at request time except a lookup.

### Stage 1: Validation and cleaning
- Record the SHA-256 of the raw file (in `DATA_DICTIONARY.md`).
- Apply the food scope: `category != non-food` **[CONFIRMED]**. Result on the current file: 24,169 rows, 16 commodities, 360 series **[VERIFIED]**.
- Parse `date` to a month period. All dates are the 15th **[VERIFIED]**.
- Series key (market_id, commodity_id, pricetype). Unit is constant within a series **[VERIFIED]**.
- Series catalogue: first and last month, observation count, missing months inside the span, staleness s relative to D, eligibility flags.
- Lookup tables for the farmer inputs: district to markets, category to commodities, commodity to unit, (market, commodity) to price types.
- Anomaly investigation without deletion. Known: Gulu Maize (white) 2021-06-15 price 2; 488 large month-to-month changes in the whole file **[VERIFIED]** (the in-scope subset is counted here). Flags are classified as confirmed error, plausible shock, or unresolved, with evidence. Any correction is a documented overlay table, never an edit of the raw file. Checks for the audit may look at both sides of a month, because this is a data audit and not a feature.
- Exit criteria: written cleaning rules; row counts before and after; no row removed without a reason code.

### Stages 2 to 5
Described in sections 3 to 8.

---

## 3. Forecast set-up

### 3.1 Origin, lead and staleness
**[RECOMMENDED]** A forecast origin is a calendar month O. Only observations dated at or before O may be used. In deployment O = D (the data cutoff). In evaluation, many historical origins are simulated.

For each series, a training or evaluation case is (series, O, T = O + k), with lead k = 1 to 12 and a target that is an actual observation. This does not require observations at O; the staleness of the series at O (months since its last actual observation) is a feature and a gating variable.

### 3.2 From request date to lead
The farmer selects T. The system uses O = D. Lead k = T − D.

| Request R | Farmer can choose T | k when D = 2026-07 |
|---|---|---|
| 2026-12 | 2027-01 to 2027-06 | 6 to 11 |
| 2026-08 | 2026-09 to 2027-02 | 2 to 7 |
| 2027-01 | 2027-02 to 2027-07 | 7 to 12 |
| 2027-02 or later (no update) | 2027-03 and later | 13 or more: outside the validated range, so "data out of date" |

Because k reaches 11 in the December 2026 example, the evaluation emphasis is leads 6 to 12. Leads 1 to 5 are still evaluated because they apply to earlier requests and give diagnostic information. An earlier plan to evaluate horizons 1 to 6 only is superseded.

Series with staleness: a series last observed at L < D has an effective distance k + s from its last actual price. The model sees s as a feature, and the support rules limit s.

### 3.3 Handling the gap between the last observation and the request date
**[CONFIRMED]** Do not pretend that missing months are actual observations; disclose the latest actual date; use recursion or another technically justified method.

**[RECOMMENDED]** Strategies, to be compared on results:

| Strategy | Description | Main risk |
|---|---|---|
| Direct | The model predicts T from information at O with lead k as an input (or one model per lead). No intermediate forecasts are needed. | More models or more complex features; fewer training pairs at long leads |
| Recursive | A one-step model forecasts O+1, then uses that forecast as an input to forecast O+2, and so on up to T. | Errors accumulate; forecast values must be flagged as such in features |
| Seasonal-anchor model | A model that adjusts a seasonal-naive forecast (same month last year) using trend and level features | Needs at least one year of history; weak for short series |
| Time-series per series | ETS, seasonal ARIMA or Theta on the series | Irregular and short series; may not run for many series |

Rules for any recursion: intermediate values are stored with a flag `is_forecast = True`; they are never shown as history; they are never used to compute evaluation metrics as if observed; uncertainty must widen with the lead.

### 3.4 Target definition
**[RECOMMENDED]** Compare, by out-of-sample results: (a) log price, (b) log ratio of the target to a seasonal anchor (for example the price 12 months before T), and (c) raw UGX price (as a reference). Metrics are always reported in UGX per unit. Reason: tree-based models do not extrapolate beyond the training price range, and nominal prices trend upward.

---

## 4. Feature catalogue

Farmer-facing inputs (district, market, category, commodity, unit, price type, forecast date) are fixed by the owner and listed in the requirements document. The features below are internal. Status column: `Data` = computable from the dataset; `External` = needs data not in the repository.

All features are computed from observations dated at or before the origin O. The target month's calendar attributes are allowed because the calendar is known in advance.

### 4.1 Temporal features (target month T)

| Feature | Definition | Status |
|---|---|---|
| Year | Calendar year of T | Data |
| Month | Calendar month of T, plus sin/cos encoding | Data |
| Quarter | Quarter of T | Data |
| Seasonal indicators | Month-of-year indicators or seasonal profile values (section 4.3) | Data |
| Time trend | Months from a fixed origin to T, or to O. Handle with care in tree models | Data |
| Lead k | T − O | Data |
| Staleness s | Months from the series' last actual observation to O | Data |
| Months since last observation, gap count in past window | Missingness descriptors | Data |

### 4.2 Historical price features (series level)

| Feature | Definition | Status |
|---|---|---|
| Last actual price | Most recent price at or before O | Data |
| Lags | Prices at O, O−1, O−2, O−3, O−6, O−12 (missing allowed) | Data |
| Rolling mean, min, max, standard deviation | Windows of 3, 6, 12 months ending at O (computed after the shift, so they never include T) | Data |
| Price changes | Differences of log price over 1, 3, 6, 12 months | Data |
| Percentage changes | Same horizons, as percentages | Data |
| Historical volatility | Standard deviation of monthly log changes in past 6 and 12 months | Data |

### 4.3 Same-month and seasonal features

| Feature | Definition | Status |
|---|---|---|
| Same-month prior-year prices | Actual price at T−12, T−24, T−36, ... (only if dated at or before O; missing otherwise) | Data |
| Adjacent same-season prices | Actual prices at T−13, T−11, T−25, T−23, ... | Data |
| Mean of the same month over prior years | Average of available same-month prices, in log, with the number of years used | Data |
| Seasonal profile | Per series and calendar month: mean deviation of log price from its trailing 12-month mean, using data up to O. Variant pooled across markets for each commodity | Data |
| Prior-year change into T | Log change from month T−12−k to T−12 (how the same-calendar movement went last year) | Data |

For k ≤ 12, T−12 ≤ O, so the one-year seasonal anchor is always actual. For k > 12 it would need to be a forecast, which is why the validated lead range ends at 12. **[VERIFIED]** Among the 24,169 in-scope observations, 75.9% have an actual value 12 months earlier in the same series, 56.5% have 12 and 24 months earlier, and 39.6% have 12, 24 and 36 months earlier. Seasonal learning is therefore uneven across series.

### 4.4 Identity features

| Feature | Notes | Status |
|---|---|---|
| Commodity identity | Encoded (category, commodity). One unit per commodity | Data |
| Market identity | Encoded. Optional latitude and longitude | Data |
| District (`admin1`) | Regional grouping | Data |
| Category | | Data |
| Price type | Series key. Models are trained per price type, or price type enters as a feature only if evaluation shows no harm. No mixing of Retail and Wholesale values | Data |
| Unit | Series key. Pooled models use unit-free targets | Data |
| Refugee-settlement flag | Derived from the market name text "(refugee settlement)". Not a column in the dataset | Data (derived) |

### 4.5 Excluded
`usdprice` and any ratio derived from `price / usdprice`; any value dated after O; same-month values of other commodities or markets; `priceflag` and `currency` (constant).

---

## 5. External data register

**[CONFIRMED]** Investigate where reliable data can be obtained. Do not invent or assume. **[VERIFIED]** No external data exists in the repository, and the dataset has no weather, fuel, exchange-rate, production or supply fields.

**Verification status:** On the date of this document, attempts to open the homepages of three candidate sources (a satellite rainfall data centre, a NASA climate data service, and the Uganda Bureau of Statistics) returned HTTP 403 from the working environment. No source has been checked for access, coverage, licence, format or update schedule. Entries below are candidate **types** of information, not confirmed sources.

| Factor | Why it may matter | Candidate data type | Availability | Main limitations |
|---|---|---|---|---|
| Rainfall and weather | Affects harvest and supply | Gridded rainfall and temperature by location and month | **Not verified** | Needs market coordinates (available in the dataset) to extract values. Future values are unknown at forecast time, so only lagged values or climatology are allowed. Rain effects reach prices with delays. |
| Agricultural production and harvest seasons | Strong seasonal driver | Crop calendars, production statistics by region | **Not verified** | Seasons differ by region of Uganda. Production statistics are often annual and not at market level. The model may already capture seasons through calendar features. |
| Transportation and fuel costs | Marketing margin and market linkage | Pump prices, transport costs | **Not verified** | National figures may not match local conditions. Frequency unknown. |
| Inflation | Nominal prices rise over time | Consumer price index | **Not verified** | Overall CPI may include the food prices being forecast (circularity). Publication lag. |
| Exchange rate | Imported inputs and traded commodities | Official UGX/USD series | **Not verified** | Must be independent of `usdprice`. Future values unknown. |
| Supply and demand indicators | Direct price determinants | Stocks, imports and exports, population, refugee numbers | **Not verified** | Probably not available monthly by market. |

Admission rule for any external feature: (a) a documented source, licence and access method; (b) a value that is known at the origin (lagged or an actual forecast product); (c) improvement over the same model without it in rolling-origin tests; (d) a documented update process. Otherwise it stays out and is recorded as a limitation.

---

## 6. Leakage controls and tests

**[CONFIRMED]** Prevent leakage from `usdprice`, future observations, and improperly constructed rolling features. Also prevent random splitting and mixing of Retail/Wholesale or units.

| Test | What it checks |
|---|---|
| Feature allow-list | `usdprice`, any `price/usdprice` quantity and the target are not model inputs |
| Timestamp test | Every observation used in the features of a case has date ≤ O |
| Shift test | On a synthetic series, changing a value dated after O leaves all features unchanged; rolling windows never include T |
| Split test | Training cases have target month ≤ the first validation origin; validation origins are after all training targets; no random split function is used |
| Fit-on-train test | Encoders and scalers fitted only on training data (altering validation data does not change fitted parameters) |
| Recursion test | In recursive forecasts, a value flagged `is_forecast` is never counted as an actual in features that claim to use actuals, and is never used as evaluation truth |
| Pricetype test | No feature or aggregation mixes Retail and Wholesale of a series |
| Unit test | No pooled computation across units without unit-free scaling |
| Same-month seasonal anchor test | For lead k ≤ 12, anchors T−12, T−24... are ≤ O |

Horizon note: a model trained for origin O must not use training pairs whose target date is after O. This is a common leak at long leads.

---

## 7. Validation and evaluation design

**[CONFIRMED]** Chronological train, validation and test splitting; rolling-origin evaluation; no random splitting.

### 7.1 Splits **[RECOMMENDED; dates OPEN]**
- Final test: the last 12 target months of the data (2025-08 to 2026-07 for the current file), scored once after the selection rule is frozen.
- Validation: a block of target months before the test, used for tuning and model choice.
- Training: cases with target months before the validation block, built from data before their origins.
- Purging: no training pair has a target month inside the validation or test period. Origins and targets are kept apart accordingly.
- Dates are decided in Phase 2, when the scale of the usable history by series is known. **[VERIFIED]** Whole-file row counts are low before 2021 (45 in 2006 to 957 in 2019) and about 5,000 per year from 2023, so the earlier years constrain how much history exists for training and for holding out.

### 7.2 Rolling-origin evaluation
- Origins advance by one month. At each origin, models are refit (or updated) on data up to that origin and predict leads 1 to 12.
- If run time requires, refit every few origins. Document it.
- Report separately: all leads, leads 1 to 5, leads 6 to 12 (the leads that matter for the December 2026 example).
- Leave-market-out (grouped) evaluation measures performance on markets with no history. Refugee-settlement markets share commodities and dates, so groups are formed carefully.

### 7.3 Models
- Baselines: last value; seasonal naive (same month last year); mean of same month over prior years; seasonal naive with drift.
- Linear Regression (with encoded categories, scaling in a pipeline).
- Decision Tree Regressor (depth-limited).
- Random Forest Regressor.
- Gradient Boosting Regressor.
- XGBoost, if justified (same features and folds).
- Time-series models (ETS, seasonal ARIMA or Theta) for series with enough history and few gaps. Record which series cannot be fitted.
- Model scopes: (A) global per lead across series; (B) per commodity (and price type); (C) per series (time-series models). Selected by results.
- Hyperparameters tuned only inside training windows. Fixed seeds and package versions saved with every run.

### 7.4 Metrics
- **[CONFIRMED]** MAE, RMSE, R² where appropriate, additional forecasting metrics.
- **[RECOMMENDED]** MASE (seasonal naive scaling, period 12), sMAPE or MAPE, bias, and if intervals are produced, empirical coverage and pinball loss.
- Breakdowns: by commodity, by lead, by price type, by market, by market group (refugee settlement or not), by series length, by staleness. Report the number of cases behind every figure.
- R² is shown next to the baseline's R². Pooled MAE and RMSE across commodities are secondary to per-commodity results.

### 7.5 Uncertainty
Derive intervals from out-of-sample residuals by commodity and lead (for example empirical quantiles or conformal methods). Include them in outputs only if coverage on held-out data is close to nominal. Intervals must widen with the lead and account for staleness.

---

## 8. Model selection and the support table

- **[CONFIRMED]** The best model is chosen from actual test results, evaluated by horizon and by supported market-commodity combination.
- **[RECOMMENDED]** The selection rule is committed before the final test. Draft: for each commodity and lead, among models that beat the best baseline on validation, take the one with the lowest MAE. Test results then confirm or reject, and are not used to choose.
- If no model beats the baselines for a series and lead, the series is marked low reliability or unsupported at that lead. A baseline-only result is not hidden.
- **`supported_series` table:** one row per (series, lead k): selected model, validation error, test error, interval coverage (if any), staleness s, state (supported, low reliability, data out of date, unsupported) and reasons. It drives the farmer options and warnings.
- Selection can differ by commodity, market group and lead. No single algorithm is assumed to be best.

---

## 9. Data update process **[RECOMMENDED]**

The current data ends in 2026-07. Without updates the usable window closes (section 3.2). A documented process is required so that the cutoff D can move forward.

1. New verified data is saved as a new file with the retrieval date and source. The original file is never overwritten.
2. Record the checksum, the source, and the licence or attribution terms.
3. Validate schema (columns, types, allowed values) against the data dictionary.
4. Compare with the previous file: report new rows, removed rows and **changed historical values**. Changed values are investigated before use.
5. Apply the same cleaning rules and anomaly checks. New anomalies are flagged, not deleted.
6. Set the new cutoff D. Rerun the pipeline and the rolling-origin evaluation. Regenerate `supported_series`.
7. Version everything (data version, code version, model version). The application shows the cutoff D and the latest actual observation per series.
8. Verified additional data may be incorporated only through this process. Data of unknown origin is not added.

**[OPEN]** Who supplies updates, from which source, and how often.

---

## 10. Prediction workflow for the later application

**[CONFIRMED]** Input order: District, Market, Category, Commodity, Unit, Price type, Forecast date. Not changed.

```
1 District        ← districts present in supported_series
2 Market          ← markets of that district present in supported_series
3 Category        ← categories with supported series at the market
4 Commodity       ← commodities of that category at the market
5 Unit            ← looked up (automatic)
6 Price type      ← shown only if more than one exists for (market, commodity)
7 Forecast date   ← months T = R+1 .. R+6 for which supported_series has k = T − D
          │
          ▼
lookup supported_series[market, commodity, pricetype, k]
   ├─ unsupported / data out of date → message and reason
   └─ supported or low reliability → return:
        estimated price (UGX per unit), selected market and commodity,
        requested month, latest actual observation date (series) and cutoff D,
        history and forecast trend for supported months,
        uncertainty (if validated), model version, warnings
```

Notes:
- Months between L and T are shown as forecast, not as actual.
- All forecasts are statistical estimates, not transaction prices.
- This section is a design only. The application is not built.

---

## 11. Proposed repository layout

Created when the relevant phase starts. Moving the existing notebook or CSV needs owner approval.

```
PROJECT-57/
├── README.md
├── wfp_food_prices_uga.csv          # existing, unchanged
├── Untitled1.ipynb                  # existing, unchanged
├── requirements.txt                 # Phase 1
├── .gitignore                       # Phase 1
├── docs/
│   ├── audit/PROJECT57_INITIAL_AUDIT.md
│   ├── PROJECT_REQUIREMENTS.md
│   ├── TECHNICAL_IMPLEMENTATION_ROADMAP.md
│   └── DATA_DICTIONARY.md
├── data/
│   ├── interim/                     # Stage 1 outputs
│   └── processed/                   # Stage 2 outputs
├── notebooks/
├── src/project57/
│   ├── data/  features/  models/  evaluation/
├── tests/
├── reports/
│   ├── figures/
│   └── metrics/
└── configs/                         # scope, thresholds, split dates, seeds
```

Whether the raw file stays at the repository root or moves to `data/raw/` is **[OPEN]**.

---

## 12. Phases

Each phase ends with a review. Phases 8 and 9 do not start without owner approval and come after model selection.

| Phase | Goal | Deliverables | Exit criterion |
|---|---|---|---|
| 0. Documentation | Record confirmed requirements | Audit, requirements, roadmap, data dictionary, README | Owner reviews open decisions |
| 1. Setup | Reproducible environment | `requirements.txt` (pinned), `.gitignore`, folder skeleton, checksum, source and licence note | Fresh clone installs and passes a smoke test |
| 2. Data scope and quality | Trusted food-scope data | Cleaning rules, series catalogue, lookups, anomaly table, thresholds and split dates fixed | Rules committed; anomaly table reviewed |
| 3. EDA and external data feasibility | Understand behaviour; test external sources | Seasonality by commodity and market, trend and level shifts, refugee versus other markets, external data register updated with verified sources or "not available" | Notebook with conclusions; register complete |
| 4. Validation framework and baselines | Fair test bench | Rolling-origin splitter, metrics, baselines, leakage tests | All tests pass; baseline results saved |
| 5. Model comparison | Evidence | All candidate models by commodity, lead and series; direct vs recursive; target definitions; with and without flagged anomalies; with and without external features if available | Reproducible from config and seed |
| 6. Selection and test | Final decision | Frozen rule, one-time test, `supported_series`, uncertainty assessment | Report tables from saved outputs |
| 7. Dissertation writing support | Academic write-up | Methods, results, limitations | Owner review |
| 8. Prediction service and farmer interface (later) | Make results usable | Lookup-driven service and interface following section 10 | Requires approval; starts only after Phase 6 |
| 9. Hosting (later, optional) | Deploy | Design reviewed for cost and security first | Requires approval and a budget decision. No AWS resources exist or will be created without it |

Hosting notes (a recommendation only): data is about 4 MB and forecasts can be computed in batch after each data update, so an always-on training or inference endpoint is not needed. Candidate services in the audit (S3, a container or Lambda API, Amplify for a front end, RDS or DynamoDB) remain proposals.

---

## 13. Risks and unresolved data limitations

| # | Risk or limitation | Evidence | Mitigation |
|---|---|---|---|
| 1 | Request-date horizon forces long leads. A December 2026 request needs k = 6 to 11 from D = 2026-07 | Arithmetic from confirmed rule; **[VERIFIED]** D = 2026-07 | Evaluate k = 1 to 12; emphasise 6 to 12; show unsupported or low reliability where no skill |
| 2 | Skill at long leads is unknown and may be no better than seasonal naive | No models trained | Baselines as a hard test; report honestly; allow "low reliability" |
| 3 | Series are stale | 134 of 360 series end in 2026-07; 306 end within 12 months; 54 end earlier; 25 ended before 2025-01 **[VERIFIED]** | Staleness feature and limit; disclose L |
| 4 | Usable window closes as time passes without data | k grows with R − D | Update process (section 9); "data out of date" state |
| 5 | Little same-month history | 39.6% of in-scope observations have 12, 24 and 36 months earlier; refugee markets begin 2020-12 **[VERIFIED]** | Pooled seasonal profiles; compare shrinkage; state limits |
| 6 | Uneven coverage | Cassava (fresh), Fish, Milk, Salt, Leafy vegetables, Millet flour only in 13 refugee markets; Rice 1 market; Plantains 2 markets ending 2018 **[VERIFIED]** | Support table; no national claims |
| 7 | About 31% of months missing inside series spans (all 646 series in the file) **[VERIFIED]** | | Explicit missing handling; time-series models only where feasible |
| 8 | Level shifts and inflation; prices are nominal | 2022 rise visible in the notebook output **[VERIFIED]** | Log or ratio targets; drift baselines; test across periods |
| 9 | Change in data density in 2021 | Whole-file rows per year: 567 (2018), 2,925 (2021), about 5,000 (2023 to 2025) **[VERIFIED]** | Check whether new series (new markets) drive apparent shifts; evaluate by market |
| 10 | Refugee-settlement markets may behave differently and are correlated with each other | 13 markets, same commodities and dates **[VERIFIED]**. Reasons for differences are not known from the data | Report separately; grouped validation; no causal claims |
| 11 | Anomalous prices | 1 price of 2 UGX/KG; 488 large changes in the file **[VERIFIED]** | Investigate; with and without flags |
| 12 | Repeated prices | About 21% of consecutive observations are identical **[VERIFIED]** (cause not known) | Test sensitivity; do not assume carry-forward |
| 13 | Retail and Wholesale | Wholesale only in 4 markets; 12 in-scope Wholesale series **[VERIFIED]** | Separate series; wholesale results reported with small-sample caution |
| 14 | Recursive error accumulation | Method property | Compare direct vs recursive; widen uncertainty |
| 15 | External data unavailable or unverified | Source checks returned HTTP 403 from this environment; nothing obtained | Phase 3 feasibility; do not assume; document limitations |
| 16 | External values for the future are unknown | Weather, fuel and exchange rate for T not known at O | Lagged values or climatology only |
| 17 | Clock dependence | Request month comes from the system clock | Pass R explicitly in tests; simulate |
| 18 | Dataset provenance unknown | Source, date and licence not in the repository | Owner to supply before publication |
| 19 | Overstated coverage or certainty | 43 markets in 37 districts | Data-derived text; disclaimers |
| 20 | Scope creep into application and hosting | Owner priority | Phases 8 and 9 after Phase 6 |

---

## 14. Remaining decisions

See `docs/PROJECT_REQUIREMENTS.md` section 12.2. Items 1 to 5 must be settled before Phase 2 ends. Item 6 should be answered before any publication. Item 7 is investigated in Phase 3.
