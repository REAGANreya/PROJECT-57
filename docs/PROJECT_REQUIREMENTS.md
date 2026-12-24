# PROJECT 57: Project Requirements

Project: Development and Evaluation of a Machine Learning Model for Agricultural Commodity Price Estimation and Forecasting in Uganda.

Status: planning only. No models have been trained, no application exists, and no cloud resources have been created.

Related documents:
- `docs/TECHNICAL_IMPLEMENTATION_ROADMAP.md`: how the work will be done.
- `docs/DATA_DICTIONARY.md`: what the dataset contains.
- `docs/audit/DATE_BASED_PRICE_ESTIMATION_RECOMMENDATIONS.md`: technical assessment and dataset evidence behind the date design.
- `docs/audit/PROJECT57_INITIAL_AUDIT.md`: initial snapshot of the repository (kept intact; see its addendum).

## How to read this document

| Label | Meaning |
|---|---|
| **[CONFIRMED]** | Decision confirmed by the project owner. |
| **[VERIFIED]** | Fact read from the repository or recomputed from `wfp_food_prices_uga.csv`. |
| **[WORKING]** | Specification used consistently in all documents until the open item it names is decided. |
| **[RECOMMENDED]** | Engineering proposal, not yet agreed. |
| **[OPEN]** | Unresolved. Listed in section 13. |

---

## 1. Vision and objective

**[CONFIRMED]** Project 57 is a machine-learning system that estimates and forecasts agricultural commodity prices in Uganda.

**[CONFIRMED]** A farmer selects a location, a commodity, a price type and a date. The model estimates the commodity price for the selected date using patterns learned from historical data. The same workflow supports:
1. **Historical date estimation** (a date before today),
2. **Current-date estimation** (today),
3. **Future price forecasting** (up to six months after today).

**[CONFIRMED]** The system supports farmers' marketing, selling and forward-looking production decisions.

**[CONFIRMED]** The central academic deliverable is the development, comparison and evaluation of the machine-learning model. Dashboard development, styling and hosting must not take priority over modelling and evaluation.

---

## 2. Scope and data

| Item | Decision |
|---|---|
| Geography and markets | **[CONFIRMED]** All Ugandan markets represented in the dataset, including refugee-settlement markets. No claim for markets absent from the dataset. |
| Commodities | **[CONFIRMED]** All food commodities in the dataset, processed and unprocessed. Non-food commodities are excluded. |
| Maize | **[CONFIRMED]** `Maize` and `Maize (white)` stay separate commodities wherever they appear as separate dataset entries. They are never merged automatically, and the model preserves their individual price patterns. |
| Dataset | **[CONFIRMED]** The existing WFP Uganda food-price file is the basis for development and evaluation. It is not modified. |
| External data | **[CONFIRMED]** None is required. Nothing external is assumed to exist. |
| Dataset refresh | **[CONFIRMED]** No refresh or continuous data collection is required. The data is fixed at its current content. |

### 2.1 Verified facts about the scope
- The file has 31,940 rows and 16 columns, dated 2006-01-15 to 2026-07-15. It has 43 markets in 37 districts (`admin1`), of which 13 are refugee-settlement markets. Many Ugandan districts are absent, so all text must say "markets in the dataset" and never claim national coverage. **[VERIFIED]**
- `category = non-food` has 22 commodities. The 7 food categories have 16 commodities, 24,169 rows and 360 series (market, commodity, price type): 348 Retail and 12 Wholesale. **[VERIFIED]**
- In-scope commodities: Beans, Cassava (fresh), Cassava flour, Fish (dry), Leafy vegetables, Maize, Maize (white), Maize flour, Milk (fresh), Millet, Millet flour, Oil (vegetable), Plantains, Rice, Salt, Sorghum. **[VERIFIED]**
- `Maize` has 5 markets and ends in 2022-05. `Maize (white)` has 42 markets and runs from 2011-04 to 2026-07. They are separate `commodity_id` values. **[VERIFIED]**
- Rice (1 market, Wholesale only, ends 2022-05) and Plantains (2 markets, ends 2018-11) have little or old data. **[VERIFIED]** They stay in scope as commodities. Whether a given series has enough evidence to be offered is decided by the support rules (section 8.2), not by exclusion in advance.

---

## 3. Farmer-facing inputs

**[CONFIRMED]** The seven inputs and their order must not change. No additional farmer inputs and no unnecessary defaults.

| # | Input | Behaviour | Data source |
|---|---|---|---|
| 1 | District | Districts that have at least one supported series | `admin1` |
| 2 | Market | Filtered by the selected district | `market` |
| 3 | Category | Categories available for the selected market | `category` |
| 4 | Commodity | Filtered by the selected category (and market) | `commodity` |
| 5 | Unit | Populated automatically from the dataset for the commodity | `unit` |
| 6 | Price type | Retail or Wholesale, where available for the market and commodity | `pricetype` |
| 7 | Date | Calendar date picker. The farmer selects the target date. | Not in the dataset |

**[CONFIRMED]** The website determines the current date automatically. The farmer does not enter it.

**[CONFIRMED]** The interface presents only combinations supported by the available data and trained models.

### 3.1 Verified facts supporting this design
- Each market belongs to one district, each commodity to one category, and each commodity has one unit in the whole dataset, so Unit never needs a choice. **[VERIFIED]**
- Wholesale exists only in Busia, Owino, Lira and Masindi. Elsewhere only Retail exists. **[VERIFIED]**
- Districts with more than one market: Kaabong, Nakapiripirit, Arua, Hoima, Isingiro. **[VERIFIED]**

### 3.2 Rules
- **[WORKING]** When a market and commodity have one price type, input 6 shows it read-only. It is not a choice and not a default.
- **[WORKING]** Option lists come from a support table produced by the evaluation (section 8.2). The interface cannot offer a combination the models have not been evaluated on.
- **[WORKING]** The date picker has no default date.
- The calendar picker accepts any day inside the allowed window (section 4.4). It is not limited to the 15th or to month selection.
- Input behaviour for the date picker is defined in section 4. Feature engineering behind it is internal (section 6).

---

## 4. Date handling

### 4.1 Definitions
| Term | Meaning |
|---|---|
| Current date **R** | Today's date, read automatically by the website (Africa/Kampala time zone **[RECOMMENDED]**). |
| Target date **d** | The date the farmer selects. Its calendar month is **T**. |
| Data cutoff **D** | The last month in the dataset. **[VERIFIED]** 2026-07. Fixed, because there is no refresh. |
| Latest actual record **L** | The last month with a record for the selected series. L is at or before D. |
| Lead **k** | Months from D to T (for a date after D). Used to describe how far the estimate is from the latest data. |
| Staleness **s** | Months from L to D for the selected series. |

### 4.2 Estimation, not retrieval
**[CONFIRMED]** For every date, historical, current or future, the displayed price is an **estimate produced by the trained model** from patterns learned in historical data.
- The system does not look up a recorded price and present it as the model's prediction.
- Historical estimates are therefore model outputs and must be evaluated as such. A model that was trained on a recorded month and then "estimates" that same month is reproducing training data. Evidence of historical estimation accuracy must come from months the model did not see (section 9.3).
- Technical handling of this is an open technical question (section 13.2, item T1).
- **[OPEN]** Whether a clearly labelled recorded observation may be shown beside the estimate for context (it would not be presented as the prediction). Default until decided: not shown.

### 4.3 The three date cases
| Case | Target date | What the model has |
|---|---|---|
| Historical | Before R | Records before T, and usually records after T in the same series (unless T is after the series' last record) |
| Current | Today (R) | Records only up to D, so the current date is typically a forecast from the latest data. **[VERIFIED]** With D = 2026-07, 24 December 2026 is 5 months after D |
| Future | After R, up to R plus six months | Records only up to D |

The farmer sees one workflow. Internally the information available differs, and evaluation is reported by date case and by lead or gap length (section 9).

### 4.4 Allowed dates
- **Latest date [CONFIRMED]:** up to six months from the current date (R plus six calendar months).
- **[CONFIRMED]** The six-month window is not shortened because of the dataset's last observation date. Reliability at different distances from the latest data is evaluated and shown instead (section 4.7).
- **Earliest date [WORKING]:** the first month with a record for the selected series. A model has no data basis for earlier dates, and back-casting is extrapolation. Earlier dates are shown as unavailable with the reason stated. **[OPEN]** (item O4).
- Every date in the window is selectable, including dates that are not the 15th.

**Illustration for the confirmed example (R = 24 December 2026, D = 2026-07):**

| Selected date | Case | Month T | Distance from D |
|---|---|---|---|
| 15 June 2022 | Historical | 2022-06 | Inside the series span (if the series covers it) |
| 24 December 2026 | Current | 2026-12 | k = 5 |
| 25 January 2027 | Future | 2027-01 | k = 6 |
| 24 June 2027 (latest selectable) | Future | 2027-06 | k = 11 |

### 4.5 Arbitrary calendar dates and monthly observations
**[VERIFIED]** All 31,940 records are dated the 15th of a month, so the model sees one value per series per month. **[NOT DOCUMENTED]** whether that value is a single observation or a monthly average.

Consequences, stated openly:
1. The data contains no information about price differences between days inside a month. Neither a model nor a test can learn or verify them. A day-of-month feature would be constant in training and would carry no information.
2. The model's native resolution is the **monthly price level**.
3. The median absolute change between consecutive monthly records is about 5.6% **[VERIFIED]**, which is larger than any day-level adjustment that could be justified.

**[WORKING]** Specification until the open item is decided (O1):
- The picker allows any date.
- The date is converted to its calendar month T and the model estimates the price level for T.
- The interface states the basis in plain words next to the result, for example: "Estimate for January 2027. WFP prices are monthly, so this value does not change by day within the month." This is a disclosed limitation, not a silent restriction.
- An alternative, a smooth path through the model's mid-month estimates so that different days give different values, is documented in the assessment report. It produces day-to-day variation that cannot be validated. It is not adopted unless the owner chooses it. **[OPEN]** (O1).

### 4.6 How the date is used by the model
The date selects the target month. Internally the model uses features of that month (calendar month, seasonal profile, same-month history in earlier years, position relative to the latest data, and others). Feature definitions are in the roadmap, section 4, and the farmer never enters them.

### 4.7 Reliability at different horizons
**[CONFIRMED]** Evaluate and document forecast reliability at different horizons.

**[WORKING]** Reliability is shown, not used to remove dates from the picker:
- Evaluation measures error by distance from the latest data (lead k and staleness s), by commodity, price type and market group.
- Each result carries a reliability label (section 7.2) taken from the evaluation.
- Where a requested distance lies beyond what the evaluation covered, the result is labelled "not validated at this distance" and warns clearly. It is not removed on the sole ground that the data ends earlier.
- Series-level support (section 8.2) is a different matter. It is decided from the amount of history and from the evaluation evidence for that series, not from the date asked.

**Genuine technical concern:** the further the target is from the latest data, the less the data can say about it. The evidence in the assessment report shows naive forecasts differ from realised prices by a median of 15% to 22% at 6 to 12 months. Estimates far beyond the evaluated range may be of little value even when labelled. This is recorded as a limitation (section 12), and the evaluation range is set in section 9.2.

---

## 5. How historical seasonal patterns inform estimation

**[CONFIRMED]** The model learns historical relationships and seasonal price patterns across multiple years. For an estimate for January 2027, it can learn from the January observations of earlier years together with other historical price movements.

**[RECOMMENDED]** Mechanism (details in roadmap section 4):
1. **Same-calendar-month history:** recorded prices in the same month of earlier years (T−12, T−24, T−36, ...) and the adjacent months, whenever dated at or before the information limit of the case.
2. **Seasonal profile:** for each series (and, where it helps short series, each commodity), the average deviation of log price from its yearly level for each calendar month, built from data available at the information limit.
3. **Calendar features of the target month:** month of year (cyclic), quarter.
4. **Level, trend and volatility:** recent prices, rolling averages, changes, percentage changes, volatility.
5. **Position features:** distance to the latest earlier record and, where one exists, the next later record.
6. **Identity features:** commodity (`Maize` and `Maize (white)` stay distinct), market, district, category, price type, unit.

**[VERIFIED]** limits (details in the assessment report, section 3):
- Seasonal range in the pooled data is 7% to 21% (log points) depending on the commodity, similar to within-year noise.
- The pattern is unstable: the median correlation of a year's pattern with the pattern of the other years is 0.25 to 0.56, and individual years vary from about −0.8 to +0.96.
- Among the 24,169 in-scope records, 75.9% have a record 12 months earlier in the same series, 56.5% have 12 and 24 months earlier, and 39.6% have 12, 24 and 36 months earlier.
- Same-month-last-year alone differs from the realised price by a median of 21.9%, so it is a reference baseline and not a solution.

---

## 6. Farmer inputs versus internal model features

**[CONFIRMED]** They are kept separate.

| | Farmer-facing inputs | Internally engineered features |
|---|---|---|
| Who supplies them | The farmer, by selection (the current date is read by the website) | The pipeline, from stored data and the selected date |
| Number | 7, fixed | Many; can change between experiments |
| Purpose | Identify a series and a target date | Give the model the information it needs |
| Examples | District, market, category, commodity, unit, price type, date | Year, month, quarter, same-month prior-year prices, lags, rolling means, changes, volatility, distance from the latest data, commodity and market identity |
| Visibility | Shown in the interface | Not shown, not editable |

Unit and price type define the series and are never mixed. Commodity, market, district and category are also model features, but they are not additional inputs.

---

## 7. Outputs and warnings

### 7.1 Outputs
**[CONFIRMED]** For every supported prediction: estimated commodity price; currency (UGX) and unit; selected market and commodity; the selected date (and the month it refers to); latest actual historical observation date; historical and forecast trend where supported; uncertainty information where it can be reliably estimated; clear warnings when a requested combination is unsupported or unreliable. Estimates are not guaranteed transaction prices.

**[RECOMMENDED]** Additional disclosures: the model name and version, whether the date is historical, current or future, the data cutoff D, the distance from the latest record, the monthly basis (section 4.5), and the validated typical error for that case.

### 7.2 Reliability labels **[WORKING]**
| Label | Meaning |
|---|---|
| Validated | Evaluation covers this case (series type, date case, distance), and the selected model beat the baselines there. The validated typical error is shown. |
| Low reliability | Evaluation covers the case, but the model did not clearly beat the baselines or the evidence is thin. |
| Not validated at this distance | The distance from the latest data or the gap length lies beyond what the evaluation covered. An estimate is shown with a prominent warning. |
| Not offered | The combination has too little data or no evaluated model (section 8.2). It does not appear in the option lists, and the interface explains why if it is reached otherwise. |

**[RECOMMENDED]** Uncertainty: show a prediction interval only if its empirical coverage on held-out cases is close to the stated level. Otherwise show the validated typical error and say no interval is available.

---

## 8. Data coverage and support rules

### 8.1 Uneven coverage **[VERIFIED]**
- Markets per commodity: Beans, Maize flour, Maize (white), Sorghum 42; Oil (vegetable) 41; Cassava flour 29; Millet 28; Cassava (fresh), Millet flour, Fish (dry), Milk (fresh), Salt, Leafy vegetables 13 (refugee settlements only); Maize 5; Plantains 2; Rice 1.
- Of 360 series: 337 have at least 24 records, 311 at least 36, 242 at least 48, 207 at least 60.
- Staleness: 134 series have a record in 2026-07, 225 within 6 months, 306 within 12 months, and 54 ended earlier (25 before 2025-01).
- 17.1% of months inside series spans are missing. 28% of those missing months sit in gaps longer than 12 months.
- Refugee-settlement markets start in 2020-12.

### 8.2 Support rules for a series **[RECOMMENDED; thresholds OPEN]**
A series (market, commodity, price type) is offered only if the evidence supports it.

| Rule | Provisional value | Status |
|---|---|---|
| Minimum records | 24 (maybe 36 for seasonal features) | [OPEN] set by evaluation |
| Evidence that a trained model can be evaluated for the series | Enough cases for rolling-origin and masked-month tests | [OPEN] |
| Handling of very old series (for example Maize and Rice, which end in 2022-05) | Offered only if evaluation evidence exists for that staleness, otherwise "not offered" with the reason | [OPEN] (O5) |
| Series key | (market_id, commodity_id, pricetype). Unit is constant within a series | [VERIFIED] |

**[CONFIRMED]** Not every market and commodity will support every date. These are series-level data limits, decided from history and evaluation. They are not a shorter forecast horizon.

---

## 9. Machine-learning requirements

### 9.1 Architecture
**[CONFIRMED]** Do not assume that one model or several specialised models must be used. The architecture is chosen from experimentation and evaluation, and the final architecture must support the farmer-facing workflow.

**[RECOMMENDED]** Candidates to compare, all behind the same workflow:
- **U:** a single pooled model with date-position features, trained so that it sees both bracketed and forward-only situations (for example by masking).
- **S:** separate models for different information situations (dates bracketed by records, and dates after the latest record).
- **H:** a shared base model with specialised adjustments.
- Global (all series), per-commodity, and per-series variants of the above.

The choice criteria are written down before the final test: accuracy in every date case, reliability labelling, simplicity, and ability to serve all seven inputs. If results are close, the simpler design is chosen.

### 9.2 Models and horizons
**[CONFIRMED]** Compare, without assuming a winner: naive and seasonal-naive baselines, Linear Regression, Decision Tree Regressor, Random Forest Regressor, Gradient Boosting, XGBoost if justified, and suitable time-series models where feasible.

**[RECOMMENDED]** Baselines: last value; same month last year; mean of the same month over earlier years; seasonal naive with drift; linear interpolation in log price for dates between records. Time-series candidates: ETS or state-space per series where there are enough records and few gaps.

**[RECOMMENDED]** Evaluate distances from the information limit of 1 to 24 months, as far as sample sizes allow, reporting the number of cases behind every figure. The longer range is chosen so that the six-month window remains evaluated for a long period after the data cutoff. **[OPEN]** (T3).

### 9.3 Validation
**[CONFIRMED]** Chronological train, validation and test splitting; rolling-origin evaluation where appropriate; no random splitting of time series.

**[RECOMMENDED]**
- Forecasting and current-date estimation: rolling-origin evaluation. Training cases for an origin use only targets at or before it.
- Historical estimation: masked-month evaluation. Recorded months are hidden from all features and from model fitting and then estimated from the remaining data, in blocks that match real gap lengths. The score on a model's own training months is never reported as accuracy.
- A final test period is held out and scored once, after the selection rule is frozen.
- Leave-market-out and group-aware folds, because related series (Retail and Wholesale of one market and commodity, refugee-settlement markets, `Maize` and `Maize (white)`) could otherwise reveal the answer. Grouping for evaluation does not merge them for modelling.
- Results are reported separately by date case, by distance or gap length, by commodity, price type and market group.

### 9.4 Metrics
**[CONFIRMED]** MAE, RMSE, R² where appropriate, and additional suitable metrics. **[RECOMMENDED]** MASE, sMAPE or MAPE, bias, interval coverage and pinball loss. Report on the UGX scale; pooled metrics are secondary to per-commodity results, and R² is shown beside the baseline's R².

### 9.5 Selection
**[CONFIRMED]** Select the best-performing model from actual test results, by commodity and forecast horizon. **[RECOMMENDED]** The selection rule is frozen before the final test; a model is used for a case only if it beats the best baseline there.

### 9.6 Leakage prevention
**[CONFIRMED]** Prevent: data leakage; random splitting of time series; mixing Retail and Wholesale; mixing units; use of `usdprice` (derived from `price`) as a predictor; use of future observations to construct historical features.

**[RECOMMENDED]** Implementation:
1. `usdprice` and any ratio of `price` to `usdprice` are never features.
2. Every feature for a case uses only observations that are legitimately available for that case. For forecasts that is records at or before the information limit. For historical estimates, records on both sides of the target are allowed, but never the target month itself.
3. Rolling statistics are shifted so a window never includes the target.
4. Encoders, scalers and imputers are fitted on training data only.
5. Same-month values of other series are allowed only where they are legitimately known (historical dates), never for dates after the data cutoff.
6. Retail and Wholesale are never mixed. Units stay separate.
7. Automated tests check timestamps, windows, splits and masks (roadmap section 6).

---

## 10. External factors

**[CONFIRMED]** No external dataset is required, and none is assumed to exist. The model is developed from the WFP dataset: date, price, market and commodity attributes.

**[VERIFIED]** The dataset contains no weather, fuel, exchange-rate, inflation, production or supply fields.

**[RECOMMENDED]** Rainfall, harvest seasons, transport and fuel costs, inflation, exchange rates and supply-demand information are treated as possible future extensions only. They are not part of the baseline plan. Any such data would need a verified source and licence, and values known at the time of the estimate. Values for the target date are unknown for future dates, so using actual future values would be leakage. Seasonal effects are learned from the dataset's own history.

---

## 11. Technical safeguards

**[CONFIRMED]** Preserve original raw data; separate cleaning, feature engineering, training and evaluation; do not mix Retail and Wholesale; keep units separate unless valid conversions exist; investigate anomalous prices instead of silently deleting them; do not assume every market and commodity supports every date; do not claim coverage beyond the dataset.

| Safeguard | Implementation **[RECOMMENDED]** |
|---|---|
| Raw data | `wfp_food_prices_uga.csv` is never edited. SHA-256 recorded in the data dictionary. |
| Stage separation | Separate code and output folders for cleaning, features, training and evaluation. |
| Retail and Wholesale | Part of the series key. Never averaged. |
| Units | Part of the series. All in-scope commodities have one unit each (KG, or L for Milk and Oil). |
| Anomalies | **[VERIFIED]** 224 food records are flagged and each is reviewed with evidence (notebook 02): 4 strongly suspected errors (including `Maize (white)`, Gulu, 2021-06, 2 UGX/KG), 49 possible errors, 23 uncertain, 148 plausible movements. Nothing is deleted or changed; records are left out only in sensitivity runs, which show no material effect on MAE or RMSE through training (notebooks 03 and 04). Full table: `reports/flagged_records_review.csv`. |
| Maize | Never merged. Commodity identity is a model feature and results are reported separately. |
| Coverage claims | Text derived from the data. |

---

## 12. Genuine technical limitations

1. **Monthly resolution.** No information exists on prices between the 15ths. Day-level estimates cannot be validated (section 4.5).
2. **Distance from the latest data.** The dataset ends in 2026-07 and is not refreshed. The six-month window is always offered, but its distance from the data grows each month. Reliability falls with distance and is shown by label. Estimates far beyond the evaluated range may be of little value (section 4.7).
3. **Seasonal signal is modest and unstable**, and many series have only a few years of history (section 5).
4. **Historical estimates are model outputs for months that may be in the training data.** Honest evidence requires hidden-month evaluation (section 4.2, T1).
5. **Gaps.** 28% of missing months sit in gaps longer than 12 months, where neighbouring records are far away.
6. **Stale series.** Maize, Rice, Plantains and several markets stopped reporting before 2026.
7. **Level shifts.** Nominal prices rose strongly (for example in 2022); the 12-month median difference between prices is about 21% to 22%.
8. **Data density changes over time** (whole-file rows per year: 567 in 2018, 2,925 in 2021, about 5,000 from 2023).
9. **Meaning of the dated value is not documented**, and the dataset's source, retrieval date and licence are not recorded.
10. **Anomalies.** One implausible price and 488 large month-to-month changes in the file.

---

## 13. Decisions

### 13.1 Confirmed
Vision and three date cases; estimation not retrieval; arbitrary date picker; six-month horizon from the current date with no shortening based on the last observation; seasonal learning across years; architecture decided by experiment; `Maize` and `Maize (white)` separate; food-only scope; all markets including refugee settlements; no mandatory external data; no refresh; the seven inputs.

### 13.2 Technical questions to be settled by experiment
| # | Question |
|---|---|
| T1 | How historical estimates are produced so that they are genuine estimates: a model fitted on all data (the estimate for a recorded month is then partly a refit), or cross-fitted models in which the target month was held out. Compare in evaluation. Cross-fitting is the recommended default because it makes the displayed estimate behave like the evaluated one. |
| T2 | Architecture (U, S, H and variants) |
| T3 | Evaluated distance range (provisionally 1 to 24 months) and how reliability labels are assigned beyond it |
| T4 | Minimum records, staleness and gap thresholds for offering a series |
| T5 | Target definition (log price, log ratio to an anchor) and feature set |
| T6 | Chronological split dates |

### 13.3 Owner decisions still open
| # | Decision | Working specification / recommendation |
|---|---|---|
| O1 | Within-month representation of an arbitrary date | Estimate the price level of the date's month, disclose it (4.5). Alternative: smooth path between mid-month estimates |
| O2 | Show a labelled recorded observation next to a historical estimate? | Not shown until decided |
| O3 | Exact six-month edge | Date arithmetic: R plus six calendar months. Alternative: end of the sixth month |
| O4 | Dates before a series' first record, and dates beyond the evaluated range | Before the first record: shown unavailable with the reason. Beyond the evaluated range: estimate with a warning (not removed) |
| O5 | Offering very old series (Maize, Rice, Plantains and markets that stopped reporting) | By evaluation evidence (8.2) |
| O6 | Source, retrieval date and licence of the dataset | Owner to supply |

---

## 14. Revision log
- v1 (commit 6fb2e9c): first version.
- v2 (commit 8e9a24c): food-only scope, request-date horizon, features versus inputs.
- v3: aligned with the confirmed project vision. Changes from v2: historical, current and future dates in one workflow; estimation (not retrieval) for historical dates; calendar date picker with any day and a documented monthly limitation; six-month window never shortened by the data cutoff, replaced by reliability by distance; architecture decided by experiment; `Maize` and `Maize (white)` confirmed separate; no mandatory dataset refresh or external data; the earlier "data out of date" state, fixed 1-to-12 lead cap and required update process are removed; the input 7 label is "Date".
