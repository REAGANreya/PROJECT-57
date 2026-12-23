# PROJECT 57: Project Requirements

Project: Development and Evaluation of a Machine Learning Model for Agricultural Commodity Price Estimation and Forecasting in Uganda.

Status: planning only. No models have been trained, no application exists, and no cloud resources have been created.

Related documents: `docs/TECHNICAL_IMPLEMENTATION_ROADMAP.md` (how), `docs/DATA_DICTIONARY.md` (what the data contains), `docs/audit/PROJECT57_INITIAL_AUDIT.md` (initial snapshot; see its addendum).

## How to read this document

| Label | Meaning |
|---|---|
| **[CONFIRMED]** | Decision confirmed by the project owner. |
| **[VERIFIED]** | Fact read from the repository or recomputed from `wfp_food_prices_uga.csv`. Re-checkable. |
| **[RECOMMENDED]** | Proposal by the engineering lead. Not yet agreed. |
| **[OPEN]** | Unresolved. Listed again in section 12. |

No separate project proposal existed in the repository. These requirements come from the owner's confirmed instructions and the data.

---

## 1. Objective and academic priority

**[CONFIRMED]** Develop and evaluate a machine-learning model that estimates agricultural commodity prices using historical price patterns, temporal information, market characteristics and other relevant factors, to support farmers' marketing, selling and forward-looking production decisions.

**[CONFIRMED]** The central academic deliverable is the development, comparison and evaluation of the model. Dashboard development, styling and AWS deployment must not take priority over modelling and evaluation. In the plan, application and hosting phases come after the model selection phase and need separate approval.

---

## 2. Scope

### 2.1 Geography and markets
- **[CONFIRMED]** Uganda, across all suitable markets represented in the dataset, including refugee-settlement markets.
- **[CONFIRMED]** Do not claim coverage of markets absent from the dataset.
- **[VERIFIED]** The dataset has 43 markets in 37 districts (`admin1`). 13 are refugee-settlement markets. Many Ugandan districts are not present. Application text and option lists must be generated from the data, not from an outside list of districts.
- **[VERIFIED]** All 43 markets have food observations, but coverage is uneven (section 7.2).
- **[RECOMMENDED]** "Suitable" means the market has at least one series that passes the support rules (section 7.3). Suitability is decided from evaluation results, not assumed.

### 2.2 Commodities
- **[CONFIRMED]** Include all food commodities, processed and unprocessed (for example beans, maize, sorghum, cassava, millet, maize flour, cassava flour, vegetable oil).
- **[CONFIRMED]** Exclude non-food commodities such as clothing, tools and stationery.
- **[VERIFIED]** In the dataset, `category = non-food` contains 22 commodities. The other 7 categories contain 16 commodities, 24,169 rows and 360 series (market, commodity, price type): cereals and tubers, pulses and nuts, vegetables and fruits, oil and fats, meat/fish/eggs, milk and dairy, miscellaneous food. The in-scope commodities are Beans, Cassava (fresh), Cassava flour, Fish (dry), Leafy vegetables, Maize, Maize (white), Maize flour, Milk (fresh), Millet, Millet flour, Oil (vegetable), Plantains, Rice, Salt, Sorghum.
- **[RECOMMENDED]** Scope is set by the dataset's `category` column (everything except `non-food`), so it can be reproduced by code and checked.
- **[OPEN]** Treatment of `Maize` (to 2022-05, 5 markets) and `Maize (white)` (from 2011-04, 42 markets). They are separate `commodity_id` values and are kept separate until the owner decides. Neither is merged by assumption.
- **[VERIFIED]** Several in-scope commodities have little or old data: Rice (1 market, Wholesale only, ends 2022-05), Plantains (2 markets, ends 2018-11), Maize (ends 2022-05). They are in scope as commodities but are expected to fail the support rules (section 7.3) and will be reported as unsupported. This is a data limitation, not an exclusion.

---

## 3. Farmer-facing inputs

**[CONFIRMED]** The selection sequence is fixed and must not be replaced, removed or complicated:

| # | Input | Behaviour | Data source |
|---|---|---|---|
| 1 | District | Districts that have at least one supported series | `admin1` |
| 2 | Market | Dynamically filtered by district | `market` |
| 3 | Category | Categories available at the selected market | `category` |
| 4 | Commodity | Dynamically filtered by category (and market) | `commodity` |
| 5 | Unit | Populated automatically from the dataset. Not editable. | `unit` |
| 6 | Price type | Retail or Wholesale, shown only where more than one is available for the market and commodity. Selected automatically if only one exists. | `pricetype` |
| 7 | Forecast date | The future month for which the farmer wants an estimate | Calendar, limited by section 4 |

**[CONFIRMED]** The interface presents only combinations supported by the available data and trained models.

### 3.1 Verified facts supporting this design
- Each market belongs to one district. Each commodity belongs to one category. Each commodity has one unit in the whole dataset, so no series has a unit choice.
- Wholesale exists only in Busia, Owino, Lira and Masindi. Everywhere else price type is Retail only, so input 6 is hidden.
- Districts with more than one market: Kaabong, Nakapiripirit, Arua, Hoima, Isingiro.

### 3.2 Rules
- **[RECOMMENDED]** All option lists come from a `supported_series` table produced by the evaluation (roadmap section 8). The interface cannot offer a combination whose model has not been evaluated.
- **[RECOMMENDED]** Option 7 offers only months for which the selected series has a supported forecast (section 4.4). If none exist, the application shows a message with the reason.
- **[RECOMMENDED]** No other inputs are added. Everything else is derived internally (section 5).

---

## 4. Date-driven forecasting

### 4.1 Requirement
**[CONFIRMED]** Date is a major forecasting input. The model must learn historical temporal patterns across multiple years. For a January 2027 estimate, it learns from earlier January observations (2026, 2025, 2024, 2023 and earlier where the dataset has them), from surrounding months, from longer-term trends, seasonal movements and historical fluctuations. It must **not** simply extrapolate the last recorded price.

### 4.2 Definitions
These terms are used in all project documents.

| Term | Meaning |
|---|---|
| Request date, request month **R** | The date on which the farmer uses the system. Taken from the system clock at request time (in experiments, simulated). |
| Target month **T** | The forecast date the farmer selects (input 7). |
| Data cutoff **D** | The last month in the dataset used for training and prediction. **[VERIFIED]** 2026-07 for the current file. |
| Latest actual observation **L** | The last month with an actual record for the selected series. L is at or before D. **[VERIFIED]** 134 of the 360 in-scope series have L = 2026-07. Others end earlier. |
| Lead **k** | Months from D to T. The model's forecast horizon. |
| Staleness **s** | Months from L to D for a series. |

### 4.3 Six months from the request date
**[CONFIRMED]**
- Forecast frequency is monthly.
- The maximum horizon is six months from the farmer's request date, not from the dataset's last observation. A request in December 2026 may ask for January to June 2027, subject to what the system supports.
- The dataset ends in July 2026. The model must handle the gap between the latest observation and the request date, must not pretend the intervening months contain actual observations, must disclose the latest actual observation date, and must never use future actual prices in training or prediction.
- Where necessary, use recursively generated forecasts or another technically justified approach.
- Additional verified data may be added through a documented update process (roadmap section 9).

**Consequence [VERIFIED by arithmetic on the current data]:** the request-date rule makes the effective lead longer than six months.

For a December 2026 request and the current cutoff D = 2026-07:

| Target month T | Lead k = T − D |
|---|---|
| January 2027 | 6 |
| February 2027 | 7 |
| March 2027 | 8 |
| April 2027 | 9 |
| May 2027 | 10 |
| June 2027 | 11 |

So for this example the model is needed at leads 6 to 11 months, not 1 to 6. A series with staleness s needs the model to bridge k + s months from its last actual value. For example, a series whose last record is 2026-01 (s = 6) requested for June 2027 spans 17 months from its last actual price. **[VERIFIED]** Staleness of the 360 in-scope series: 134 have s = 0, 225 have s ≤ 6, 306 have s ≤ 12, and 54 have s > 12 (25 of them ended before 2025-01).

The gap grows by one month for every month that passes without a data update. The validated range of k therefore sets how long the system stays usable between updates (section 4.5).

**[OPEN]** Whether the request month itself can be selected. The confirmed example (December request, January to June targets) is read as T = R + 1 ... R + 6. This is the working definition.

### 4.4 Supported forecasts
**[RECOMMENDED]** A forecast for (series, T) is offered only if:
1. The series passes the minimum history rules (section 7.3).
2. The lead k = T − D is within the range evaluated for that series, and rolling-origin results show the selected model is better than the best naive and seasonal-naive baselines at that lead.
3. The series' staleness s is within the range covered by evaluation (series with very old last observations are unsupported).

Otherwise the application shows a clear warning (section 6). Whether a series supports the full six-month window can vary by series. This is expected and must be shown to the farmer.

### 4.5 Validated lead range
**[RECOMMENDED]** Evaluate k = 1 to 12 months. Reasons:
- A request up to about six months after the cutoff D, asking up to six months ahead, needs k up to 12.
- For k ≤ 12 the same calendar month one year earlier (T − 12) is always at or before D, so the strongest seasonal anchor is always an actual observation, never a forecast.
- Beyond a request about six months after D, the system should display "data out of date" until the dataset is updated.

**[OPEN]** Confirm the range, and the maximum acceptable gap between the cutoff and a request.

### 4.6 How historical patterns are learned
**[RECOMMENDED]** The model is trained on many pairs of (forecast origin, target month), where the target is an actual observation and every input was known at the origin. This teaches it how prices in a given calendar month relate to earlier months and years, and how the relation changes with lead k.

Design:
1. **Calendar of the target month** (known in advance): month, quarter, year, cyclic month encoding.
2. **Same-month history:** actual prices in the same calendar month of earlier years (T − 12, T − 24, T − 36, ...), and the nearby months T ± 1 of those years. They are used only if at or before the origin.
3. **Seasonal profile:** per series and calendar month, the average deviation of log price from its trailing 12-month level, computed only from data up to the origin. Pooling across markets for each commodity is evaluated to help short series.
4. **Level and trend:** last actual price, recent rolling averages, 3, 6, 12-month changes, percentage changes, volatility. The last price is one input among many and a baseline for comparison. The model must beat it.
5. **Lead k and staleness s** are inputs, so the model learns that long leads are less certain and which seasonal anchors are available.
6. **Missing months** are explicit. No actual value is invented for the months between L and D, or between D and R.
7. **Forecast strategies compared:** direct (one model per lead, or lead as an input) and recursive (a one-step model whose own forecasts are fed back). Recursive forecasts are labelled as forecasts everywhere and never appear as actual history.

Verified limits on seasonal learning: among the 24,169 in-scope observations, 75.9% have an actual observation 12 months earlier in the same series, 56.5% have both 12 and 24 months earlier, and 39.6% have 12, 24 and 36 months earlier. About 207 series have at least 60 observations. Many series have only 2 to 5 years of data, so seasonal estimates for them are weak. Pooled approaches and shrinkage towards commodity-level patterns are therefore part of the comparison.

---

## 5. Farmer inputs versus internal model features

**[CONFIRMED]** Keep them separate.

| | Farmer-facing inputs | Internally engineered features |
|---|---|---|
| Who supplies them | The farmer, by selection | The pipeline, from stored data |
| Number | 7, fixed | Many, can change between experiments |
| Purpose | Identify a series and a target month | Give the model the information it needs |
| Examples | District, market, category, commodity, unit, price type, forecast date | Year, month, quarter, same-month prior-year prices, lags, rolling means, changes, volatility, lead, staleness, commodity and market identity |
| Visibility | Shown in the interface | Not shown, not editable |
| Relation | The 7 inputs select a series and a month T. The pipeline then looks up that series' history, builds the features at the cutoff D and runs the model. |

Notes:
- Unit and price type are inputs that also define the series (a model for one unit and price type is never fed another).
- Commodity, market, district, category, price type and unit are also model features (identity), but they are not "extra inputs" from the farmer.
- The forecast date is both an input and the source of the calendar features.
- Feature catalogue and leakage rules: roadmap sections 4 and 6. Dataset columns and their roles: `docs/DATA_DICTIONARY.md`.

---

## 6. Prediction output

**[CONFIRMED]** For every supported prediction:
- Estimated commodity price.
- Currency (UGX) and unit.
- Selected market and commodity.
- Requested forecast month.
- Latest actual historical observation date.
- Historical and forecast trend where supported.
- Appropriate uncertainty information where it can be reliably estimated.

**[CONFIRMED]** Clear warnings for unsupported or unreliable combinations. Estimates are not guaranteed transaction prices.

**[RECOMMENDED]** Additional disclosures, derived from the same data: the dataset cutoff D; the series' latest actual observation date L (when it is earlier than D); a statement that the months between L and the target month are forecasts; model name and version; the lead k and the validated error at that lead.

**[RECOMMENDED]** Uncertainty: show a prediction interval only if empirical coverage on held-out forecasts at that lead is close to the nominal level. Otherwise show the historical error at that lead and say no interval is available. An unvalidated interval is not shown.

**[RECOMMENDED]** States per request:

| State | Condition (provisional) | Output |
|---|---|---|
| Supported | Meets section 4.4 | Estimate, trend, uncertainty if validated |
| Low reliability | Passes minimum history but does not clearly beat baselines at this lead, or the series is stale | Estimate with prominent warning, or baseline only |
| Data out of date | Request implies leads beyond the validated range | No forecast. Show history and last data date |
| Unsupported | Too little history or no records | No estimate, with the reason |

---

## 7. Data coverage and support rules

### 7.1 Facts [VERIFIED]
- 31,940 rows in the file; 24,169 are in scope after excluding non-food.
- In-scope price types: Retail 22,721 rows, Wholesale 1,448 rows. In-scope series: 348 Retail and 12 Wholesale.
- 8,821 in-scope rows are from refugee-settlement markets.

### 7.2 Uneven coverage [VERIFIED]
- Commodity breadth by number of markets: Beans, Maize flour, Maize (white), Sorghum 42; Oil (vegetable) 41; Cassava flour 29; Millet 28; Cassava (fresh), Millet flour, Fish (dry), Milk (fresh), Salt, Leafy vegetables 13 (refugee settlements only); Maize 5; Plantains 2; Rice 1.
- Of 360 series: 337 have at least 24 observations, 311 at least 36, 242 at least 48, 207 at least 60. 221 have at least 24 observations and a record within 6 months of the cutoff; 294 have at least 24 and a record within 12 months.
- 30 markets have at least one in-scope series with a record within 6 months of the cutoff.
- The refugee-settlement markets begin in 2020-12, so they have at most about 5.5 years of history.

These counts apply provisional thresholds and describe the data. They are not statements about forecast quality.

### 7.3 Provisional support rules
| Rule | Provisional value | Status |
|---|---|---|
| Minimum actual observations per series | 24 (consider 36 for seasonal models) | [OPEN] set by experiment |
| Maximum staleness s | To be set (the data suggests 12) | [OPEN] |
| Maximum share of missing months inside the span | To be set from the data | [OPEN] |
| Lead support | Lead k supported only if the selected model beats the baselines at that lead in rolling-origin results | [RECOMMENDED] |
| Series key | (market_id, commodity_id, pricetype). Unit is constant within a series. | [VERIFIED] |

**[CONFIRMED]** Do not assume every market and commodity supports a six-month forecast.

---

## 8. Machine-learning requirements

### 8.1 Models to compare
**[CONFIRMED]** Compare and do not assume one is best:
- Naive baseline (last value) and seasonal-naive baseline (same month last year).
- Linear Regression.
- Decision Tree Regressor.
- Random Forest Regressor.
- Gradient Boosting (scikit-learn).
- XGBoost, if technically justified.
- Suitable time-series models where feasible.

**[RECOMMENDED]**
- Additional baselines: seasonal naive with drift, and mean of the same month over prior years.
- XGBoost is justified for tabular data with missing lags and many series. Retain or drop it from the final comparison based on results.
- Time-series models (ETS, seasonal ARIMA or Theta) per series, only for series with enough history and few gaps. Irregular observations (about 31% of months are missing within series spans, **[VERIFIED]** on all 646 series in the file) limit these models. Document the series on which they could not run.
- Tree models cannot extrapolate beyond the price range seen in training, and prices are nominal and rising. Compare target definitions (log price, log ratio to a seasonal anchor) in the experiments.

### 8.2 Validation
**[CONFIRMED]** Chronological train, validation and test splitting; rolling-origin evaluation where appropriate; no random splitting.

**[RECOMMENDED]** Details are in roadmap section 7. Summary:
- Origins are calendar months; each origin evaluates leads 1 to 12.
- Training pairs for an origin O use only targets that are at or before O.
- Tuning uses only data before the validation origins. A final test period is held out and scored once, after the selection rule is frozen.
- Leave-market-out evaluation is reported separately.
- Evaluation results are reported by commodity, by lead, by price type, and for refugee-settlement versus other markets.

### 8.3 Metrics
**[CONFIRMED]** MAE, RMSE, R² where appropriate, and additional suitable forecasting metrics.

**[RECOMMENDED]** Supplementary: MASE (scaled with a seasonal naive forecast), sMAPE or MAPE, bias, and interval coverage and pinball loss when intervals are produced. Report on the UGX scale. Pooled values across commodities are dominated by high-priced items, so per-commodity and per-lead results are the primary evidence. R² is shown with the baseline's R² because level shifts can inflate it.

### 8.4 Model selection
**[CONFIRMED]** Select the best model from actual test results; evaluate by forecast horizon and by supported market-commodity combination.

**[RECOMMENDED]** The selection rule is written down before the final test is scored. Selection can differ by commodity and lead. A model is eligible only if it beats the best baseline at that lead.

### 8.5 Leakage prevention
**[CONFIRMED]** Prevent: data leakage; random splitting of time series; mixing Retail and Wholesale; mixing units; use of `usdprice` as a predictor; use of future observations to build historical features.

**[RECOMMENDED]** Implementation:
1. `usdprice` is excluded from every feature set. **[VERIFIED]** It is a conversion of `price`. A UGX/USD rate calculated as `price / usdprice` is also excluded because it is computed from the target and contains rounding information. Exchange rates, if used, must come from an independent source (section 9).
2. Every feature for target T is computed from observations at or before the origin.
3. Rolling statistics use a shift before the window. Windows never include the target month.
4. Encoders, scalers and imputers are fitted on training data only.
5. Same-month values of other commodities or markets are not used, because they are unknown at the origin.
6. Retail and Wholesale series are never mixed. `pricetype` is part of the series key.
7. Unit is part of the series. Pooled models must use unit-free targets or scaling, and results are reported per commodity.
8. Automated tests check timestamps, windows and splits (roadmap section 6).

---

## 9. Additional external factors

**[CONFIRMED]** Investigate rainfall and weather, agricultural production and harvest seasons, transportation and fuel costs, inflation and exchange rates, and supply and demand indicators, where reliable data can be obtained. Do not invent or assume unavailable information.

**[VERIFIED]** The dataset contains none of these (section 7 of the data dictionary). Nothing external has been obtained. An attempt to open three candidate source websites from the working environment returned HTTP 403, so their availability, coverage, licence and format are **not verified**.

**[RECOMMENDED]** Each factor is recorded in the external data register (roadmap section 5) with relevance, availability status and limitations, and is used in a model only if (a) a reliable source with documented licence is obtained, (b) its value at the forecast origin is known (lagged or known-in-advance), and (c) it improves out-of-sample results. A key limitation: values of weather, fuel and exchange rate for the target month are unknown at the forecast time. Using realised future values would be leakage. Only lagged values, or genuinely available forecasts, are allowed.

---

## 10. Technical safeguards

**[CONFIRMED]**
- Preserve original raw data.
- Separate data cleaning, feature engineering, model training and evaluation.
- Do not mix Retail and Wholesale observations indiscriminately.
- Keep different measurement units separate unless valid conversions exist.
- Investigate anomalous prices instead of silently deleting them.
- Do not assume every market and commodity supports a six-month forecast.
- Do not claim complete national market coverage beyond the dataset.

**[RECOMMENDED]** Application:

| Safeguard | Implementation |
|---|---|
| Raw data | `wfp_food_prices_uga.csv` is never edited. SHA-256 recorded in the data dictionary. New data is added as a new versioned file. |
| Stage separation | Separate code and output folders for cleaning, features, training, evaluation. |
| Retail vs Wholesale | Part of the series key. Never averaged. |
| Units | Part of the series. All in-scope commodities have one unit each (KG, or L for Milk and Oil), so no conversion is needed now. |
| Anomalies | Flagged in a separate table with reason and status. Known: one Maize (white) price of 2 UGX/KG in Gulu on 2021-06-15, and 488 month-to-month changes above 2x or below 0.5x across all commodities in the file **[VERIFIED]**. Results are reported with and without unresolved flags. The in-scope subset of flags is counted when the cleaning stage runs. |
| Support | `supported_series` table generated by code. |
| Coverage claims | Text derived from the data. |

---

## 11. Out of scope for this phase

**[CONFIRMED]** Model training, application or dashboard development, AWS resource creation or cloud cost, changes to the original dataset.

---

## 12. Decisions

### 12.1 Resolved by the owner since the first version of this document
| Item | Earlier status | Now |
|---|---|---|
| Non-food commodities | Recommended exclusion | **Confirmed excluded** |
| Processed foods (flours, oil) | Open | **Confirmed included** |
| Horizon anchor | Recommended "from the last observation" | **Superseded.** Six months from the request date |
| Estimation of past months | Open | Not requested. Forecasting of the selected future month is the requirement. Months between the cutoff and the request date are forecast and labelled so |
| Refugee-settlement markets | Open | **Confirmed in scope** |

### 12.2 Still open
| # | Decision | Recommendation |
|---|---|---|
| 1 | `Maize` versus `Maize (white)` | Keep separate |
| 2 | Can the request month itself be selected? | No. Working definition T = R + 1 to R + 6 |
| 3 | Evaluated lead range and maximum gap between D and R | k = 1 to 12 |
| 4 | Minimum observations, maximum staleness, maximum missing share | Start at 24 observations, s ≤ 12. Confirm by experiment |
| 5 | Chronological split dates (train, validation, test) | Test = last 12 months of target months. Confirm in Phase 2 |
| 6 | Source, retrieval date and licence of the CSV. Process and owner for supplying updates | Owner to supply |
| 7 | Which external data sources are permitted and available | Investigate in Phase 3, only with documented licences |
| 8 | Handling of series that no longer report (Rice, Plantains, Maize, markets that ended earlier) | Report as unsupported |
| 9 | Language and device requirements for the interface | Not needed before modelling |

---

## 13. Revision log
- v1 (commit 6fb2e9c): first version.
- v2: updates for confirmed forecasting requirements: food-only scope, request-date horizon, lead and staleness definitions, date-driven learning, farmer inputs versus features, external factors, academic priority. Contradictions with v1 (recommended exclusion, horizon from last observation, separate estimation task, horizons 1 to 6) removed.
