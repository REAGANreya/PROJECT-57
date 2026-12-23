# PROJECT 57: Date-Based Price Estimation and Forecasting. Assessment and Recommendations

Status: technical assessment only. No models were trained, no implementation code was written, no dashboard or cloud resource was created, and the dataset was not changed. The only calculations are descriptive statistics on `wfp_food_prices_uga.csv` (section 3), computed with the Python standard library.

Labels used throughout:

| Label | Meaning |
|---|---|
| **[VERIFIED]** | Recomputed from the dataset in this assessment, or read from the repository. |
| **[OWNER]** | Stated by the project owner in the brief. |
| **[RECOMMENDED]** | My proposal. Not tested. |
| **[ASSUMPTION]** | Something I had to assume; flagged so it can be challenged. |
| **[NOT DOCUMENTED]** | The repository does not say. |

---

## 0. Verdict in brief

| # | Question | Short answer |
|---|---|---|
| 1 | Is one unified date-based model appropriate? | One **workflow, interface and feature framework**: yes. One **set of model weights** for every date: no. Historical dates (two-sided information) and future dates (one-sided information) are different statistical problems and should have separate estimators behind one interface. A single model with availability flags is worth testing as an experiment, not as the baseline. |
| 2 | How do historical, current and future estimation fit together? | Route each request by where the target month falls relative to the series' observations and the data cutoff (section 7). The "current date" is a forecast unless the current month is in the data. The dataset ends in 2026-07, so 24 December 2026 is already a 5-month-ahead forecast. |
| 3-4 | How to learn across years, and represent dates? | Use the **month** as the unit of time, with calendar and relative-time features. Never feed the day of month to a model: all 31,940 records fall on the 15th. |
| 5 | How do monthly observations support arbitrary dates? | They support **monthly** estimates only. Day-level differences cannot be learned or tested. Recommended: accept any date in the picker but snap it to its month and say so. |
| 6 | Algorithms | Pooled, regularised models (Linear Regression with seasonal terms, Random Forest, Gradient Boosting, XGBoost) against strong naive baselines, with a per-series state-space or ETS model as a comparator. Reasons in section 5. |
| 7 | Six-month limit | Implement it in calendar months from the server date, **and** cap it by the lead range actually validated from the data cutoff. With a fixed cutoff the second cap becomes binding in 2027 (section 7.4). |
| 8 | Limitations | Seasonal signal is real but unstable across years; naive errors at 6 to 12 months are large; coverage is uneven; the tool has a finite shelf life without new data (sections 3 and 9). |
| 9 | Evaluation without leakage | Separate evaluation per regime (gap-fill, nowcast, forecast), never pooled. Rolling origin for forecasts, masked-gap evaluation for historical estimates, final test touched once (section 8). |
| 10 | Architecture | One interface and pipeline, regime router, two (possibly three) specialised estimators sharing feature code, a support table that tells the interface what may be offered (section 4). |

---

## 1. Understanding of the intended system

**[OWNER]** One model and one farmer-facing workflow that estimates a commodity price for a date chosen by the farmer:
- a historical date (example: 15 June 2022),
- the current date (example: 24 December 2026),
- a future date (example: 25 January 2027), at most six months ahead.

**[OWNER]** The model learns relationships across dates, years, commodities and markets. It estimates prices; it does not retrieve recorded prices. The date picker must not be limited to the 15th.

**[OWNER]** Inputs, in order: District, Market (filtered by district), Category, Commodity (filtered by category), Unit (automatic), Price type (where available), Date (calendar picker). The website reads the current date itself.

**[OWNER]** Constraints: use the existing WFP dataset for development and evaluation; no mandatory dataset-update process; no assumption of external weather, fuel or economic data; no invented observations; no change to the original dataset.

**[ASSUMPTION]** "Six months ahead" means six months after the current date, as in the earlier confirmed example (a December request may reach June). The exact edge rule is an owner decision (section 11).

**[ASSUMPTION]** Scope remains food commodities only, as previously confirmed.

---

## 2. What this changes in earlier project documents

This brief differs from the earlier documents in four ways. The report below follows the brief. The documents themselves have **not** been edited in this task (section 10 lists the edits needed).

1. **Historical dates are now required.** `PROJECT_REQUIREMENTS.md` v2 stated that estimation of past months was not requested.
2. **Any calendar date is selectable.** The earlier documents assumed a forecast month.
3. **No mandatory data update.** The roadmap's section 9 treats an update process as required for the system to stay usable.
4. **Unified date-based model.** The earlier documents separated forecasting from estimation.

---

## 3. Evidence from the dataset

Method: food scope (non-food excluded), computed from the CSV. Items marked "diagnostic" are descriptive differences between recorded prices. They are **not** model results and are not a claim about what any model achieves.

### 3.1 Dates
- **[VERIFIED]** All 31,940 records are dated the 15th of a month. Day of month carries no information.
- **[NOT DOCUMENTED]** What the dated value represents (a single observation, a monthly average, a survey-round value). The 15th looks like a nominal date for the month.

### 3.2 Gaps inside series (in-scope series, 360)
- **[VERIFIED]** Missing months inside the span of a series (between first and last record): 17.1%. (The 31% figure in earlier documents is for all 646 series including non-food, as those documents state.)
- **[VERIFIED]** Of 23,809 consecutive pairs of records, 92.6% have no missing month between them, 3.9% have a single missing month, 2.3% have 2 to 3, and 1.2% have 4 or more.
- **[VERIFIED]** The 4,999 missing months inside spans, by length of the gap they belong to:

| Gap length | Missing months | Share |
|---|---|---|
| 1 month | 933 | 18.7% |
| 2 to 3 months | 1,257 | 25.1% |
| 4 to 6 months | 690 | 13.8% |
| 7 to 12 months | 718 | 14.4% |
| More than 12 months | 1,401 | 28.0% |

Interpretation: historical estimation is mostly easy-to-bracket for short gaps, but over a quarter of the missing months sit in gaps longer than a year, where neighbouring records are far away.

### 3.3 Month-to-month noise and distance (diagnostic)
Series used: 325 Retail series with at least 24 records. Median absolute difference between two recorded prices, as a percentage:

| Comparison | Median | Mean | Cases |
|---|---|---|---|
| Price vs previous month | 5.6% | 10.6% | 20,467 |
| Price vs midpoint of both neighbouring months (equals linear interpolation across a one-month gap) | 4.6% | 8.6% | 18,991 |
| Price vs 3 months earlier | 11.5% | n/a | n/a |
| Price vs 6 months earlier (equals a naive "last value" forecast at lead 6) | 16.4% | 21.1% | n/a |
| Price vs 12 months earlier (equals seasonal naive) | 21.9% | 25.9% | 17,002 |

For target months from 2023 on, the values are close (1 month 5.6%, midpoint 4.9%, 6 months 15.1%, 12 months 21.1%).

What this shows:
- Monthly prices are noisy. Interpolating between neighbours is only slightly better than carrying the previous month (4.6% against 5.6%).
- A day-level distinction inside a month is far smaller than this month-scale noise and cannot be tested (all records are the 15th).
- Naive forecasts at 6 to 12 months differ from the realised price by 15% to 22% (median). A model must beat these numbers to be useful, and the room for improvement is unknown.
- The same month a year earlier is **not** a good predictor by itself (21.9%), because year-to-year level changes are large.

### 3.4 Seasonality (diagnostic)
Method: within each series-year with at least 9 recorded months, log price minus the year's mean log price, averaged by calendar month (Retail, in scope).

| Commodity | Seasonal range (log points) | Within-year deviation (std) | Peak / trough month | Median year-to-pattern correlation* |
|---|---|---|---|---|
| Maize (white) | 21.0% | 23.3% | July / February | 0.33 |
| Beans | 19.8% | 15.6% | May / January | 0.56 |
| Sorghum | 15.7% | 19.4% | June / February | 0.40 |
| Millet | 18.1% | 15.9% | June / February | 0.36 |
| Maize flour | 10.1% | 13.6% | July / March | 0.25 |
| Cassava flour | 7.6% | 18.5% | December / March | 0.44 |
| Oil (vegetable) | 6.9% | 8.6% | July / January | 0.53 |

\* Each year's average monthly profile correlated with the profile of all other years (leave-one-year-out). Individual years range from about -0.8 to +0.96.

What this shows:
- There is a seasonal pattern in the cereals and beans (lowest in January to March, highest between May and July in the pooled averages), of the same order as within-year noise.
- The pattern is **unstable**: in many years its correlation with the average pattern is near zero or negative. The owner's idea (learn January from earlier Januaries) is sound, but the evidence suggests seasonal features will help modestly and unevenly, and not as a stand-alone predictor.
- Processed or imported-type commodities (vegetable oil, cassava flour) show weaker seasonality.
- These are pooled descriptive averages. They do not explain causes and are not model results.

### 3.5 Earlier verified facts that still apply
- 360 in-scope series; 134 have a record in 2026-07, 225 within 6 months, 306 within 12 months, and 54 ended earlier.
- Same-month history: 75.9% of in-scope records have a record 12 months earlier in the same series, 56.5% have 12 and 24 months earlier, 39.6% have 12, 24 and 36 months earlier.
- Refugee-settlement markets start in 2020-12. Rice, Plantains and Maize have few markets and end between 2018 and 2022.
- The dataset ends in 2026-07 (all in `docs/DATA_DICTIONARY.md`).

---

## 4. Recommended architecture

### 4.1 Answer to "unified or specialised?" (question 10)

| Option | Strengths | Weaknesses | Verdict |
|---|---|---|---|
| A. One model, date as a feature, trained on all records | Simple. Matches the brief literally | A model fitted on every month will mostly reproduce the recorded prices it was trained on, so a historical "estimate" is in-sample and cannot be evaluated honestly. It also cannot tell "I have records on both sides" from "I only have the past". Forecast skill would be hidden inside an average dominated by easy cases | **Not recommended** |
| B. One interface and pipeline, regime router, specialised estimators sharing one feature framework | Each regime has its own information set, metrics and support rules. Honest evaluation. One farmer workflow, as required | More components to maintain | **Recommended** |
| C. One model trained with random masking and availability flags (distance to the nearest earlier and later record) | Single set of weights. Learns both regimes | Harder to diagnose; mask design is a leakage risk; pooled loss mixes easy and hard cases | **Test as an experiment against B**, adopt only if it matches B in every regime |
| D. Per-series statistical models (state-space or ETS) as the system | Naturally handle gaps. Smoothing, filtering and forecasting come from the same model | 360 short, irregular series with no cross-series learning. The brief asks for learning across commodities and markets | Use as a **comparator**, not the main system |

Why the regimes differ **[VERIFIED reasoning, with evidence from 3.2 and 3.3]**:
- A historical month with records on both sides can use both neighbours. A future month can use only the past.
- The naive error differs: about 5% for a one-month gap (midpoint), 15% to 22% at 6 to 12 months.
- Reporting one pooled accuracy figure would hide this.

### 4.2 Components **[RECOMMENDED]**
```
Farmer inputs (unchanged: District → Market → Category → Commodity → Unit → Price type → Date)
        │
        ▼
Series lookup (market, commodity, price type) → series history, first month, last month,
                                               data cutoff D, support table
        │
        ▼
Date handling: server date R (Africa/Kampala) → allowed dates → target month T
        │
        ▼
Regime router
   ├─ T before the series' first record ............ unsupported (no back-casting)
   ├─ T in the series' span, month has a record .... recorded value shown (see Q1, section 11)
   ├─ T in the series' span, no record, both sides .. Estimator G (gap-fill / historical)
   ├─ T after the series' last record, T ≤ D ........ Estimator F (forecast, stale tail)
   ├─ T after D, within validated lead range ......... Estimator F (forecast)
   └─ T beyond the validated range or beyond R+6 months ... not offered
        │
        ▼
Output: estimate (UGX per unit), month it refers to, regime label,
        latest actual record date, data cutoff D, error/uncertainty if validated, warnings
```
- The **support table** (series × regime × lead or gap length → model, validated error, reliability state) is generated by the evaluation. The interface reads it, so it cannot offer what was not evaluated. This is the existing design, extended with regimes.
- Shared code: data cleaning, series definition, feature builders (with an "information cutoff" argument), metric functions.
- A "nowcast" (current date) is not a separate model; it is a forecast at a short lead (section 7.2).

---

## 5. Recommended modelling approach

### 5.1 Common choices **[RECOMMENDED]**
- **Unit of time:** the calendar month. Series key (market_id, commodity_id, pricetype); unit is constant within a series **[VERIFIED]**. Retail and Wholesale are never mixed.
- **Target:** compare log price, and log ratio to an anchor (a recent or same-month-previous-year price). Report errors in UGX per unit. Reason: tree models cannot extrapolate beyond the training price range, and nominal prices trend up. A level target alone would fail on 2027 dates.
- **Pooled training** across series with identity features (commodity, market, district, price type), so short series borrow strength from long ones. Evaluate per-commodity models as an alternative.
- **Information only from the dataset** (prices, dates, market attributes). No external data is assumed.

### 5.2 Estimator G (historical gap-fill)
Information available: records before and after the target month in the same series, and records of other series in the same month (same commodity in other markets, other commodities in the same market).
- Baselines: linear interpolation in log price; interpolation adjusted by the seasonal profile; "same commodity, nearby markets, same month" level transfer.
- Models: Linear Regression, Random Forest, Gradient Boosting, XGBoost on features from both neighbours, distance to each neighbour, seasonal terms and cross-series values.
- Comparator: state-space (local level plus seasonal) smoothing per series, where there are enough records.

Caution: cross-series same-month values are legitimate here, because the farmer is asking about a past month and those values exist. They must be excluded for forecasting (not known at the cutoff). Near-duplicate series (Retail and Wholesale of the same market and commodity; `Maize` and `Maize (white)`; refugee settlements that share commodities and dates) must be handled as groups so that a "neighbour" does not simply reveal the target.

### 5.3 Estimator F (forecast and nowcast)
Information available: records at or before the cutoff only.
- Baselines (mandatory): last value; seasonal naive; same-month mean over prior years; drift variants.
- Models: Linear Regression (with month terms and series effects), Decision Tree (diagnostic reference), Random Forest, Gradient Boosting, XGBoost. XGBoost is justified for pooled tabular data with many missing lags, and is kept or dropped on results.
- Comparator: ETS or state-space per series where there are enough records and few gaps.
- Strategy: direct (lead as an input, or one model per lead) versus recursive. Direct is the default recommendation because recursion compounds errors and the leads of interest (6 to 12) are long. Compare both.
- Not recommended as a priority: deep sequence models. With 360 short irregular series and noise of this size, there is no evidence they would justify their complexity; they are not excluded by the evidence, only deprioritised.

### 5.4 Uncertainty **[RECOMMENDED]**
Intervals from out-of-sample residuals, by regime and by lead or gap length (empirical quantiles, conformal-style calibration, or quantile loss in boosting). Shown only if empirical coverage on held-out data is close to the stated level. Otherwise show the validated typical error and say no interval is available. Given 3.3, expect wide intervals at long leads.

### 5.5 Expectation management
The evidence in 3.3 and 3.4 means a model may only modestly improve on the baselines at long leads. That is a legitimate academic outcome if reported honestly and handled by the support table.

---

## 6. Date feature engineering

### 6.1 What the date is, in this dataset
- The dataset has monthly records, all on the 15th **[VERIFIED]**. The date therefore reduces to a **month index**: t = 12 × (year − 2006) + (month − 1).
- The farmer's calendar date is mapped to a target month T. Day of month does not enter the model.

### 6.2 Features of the target month T (known in advance)

| Feature | Notes |
|---|---|
| Month of year, plus sine and cosine encoding | Core seasonal feature. Linear models need sin/cos or month indicators; trees can use either |
| Quarter | Redundant with month, optional |
| Calendar year | **Use with care.** Trees cannot extrapolate to 2027. Prefer level and trend features. Test with and without |
| Time index t | Same caution |
| Months since the series' first record | Series maturity |
| Season indicators defined from the data | Derived from the seasonal profile, not hard-coded rainy or harvest seasons, which would need outside information that the brief says not to assume |

### 6.3 Position relative to the information (regime-specific)

| Feature | G | F |
|---|---|---|
| Months to the previous record and next record | yes | previous only |
| Previous and next recorded prices (log) | yes | previous only |
| Lead from the data cutoff, and staleness of the series | n/a | yes |
| Prices 12, 24, 36 months before T, and neighbours T−13, T−11 | yes (if recorded) | yes, only if dated at or before the cutoff. For lead ≤ 12 the T−12 value is always at or before the cutoff |
| Seasonal profile (per series or per commodity, from deviations from a yearly level) | yes | yes, built only from data before the cutoff |
| Rolling mean, standard deviation, changes, volatility | around T, both sides | past only, after a shift so windows never contain T |
| Same-month values of other series | yes (past dates only) | **no** |

### 6.4 Learning multi-year patterns
- The same-month features above give the model the earlier Januaries (and their neighbours).
- The seasonal profile pools information across years. Pool across markets within a commodity to help short series, and use shrinkage where profiles disagree.
- Given the instability in 3.4, include the number of years behind each seasonal feature so the model can discount thin profiles.
- A 12-month change into T in the previous year captures "how last year moved over the same stretch".

### 6.5 Excluded
`usdprice`, and any ratio of `price` to `usdprice` (derived from the target); any value after the information cutoff; the day of month (constant); `priceflag` and `currency` (constant).

---

## 7. Historical, current and future estimation strategy

### 7.1 Date picker rules **[RECOMMENDED; edge rules need owner decisions]**

| Rule | Detail |
|---|---|
| Selectable dates | Any calendar date inside the allowed window (not only the 15th) |
| Mapping | A date maps to its calendar month. The output is stated as the monthly estimate for that month |
| Earliest date | The first month with a record for the selected series. Earlier dates are disabled (back-casting is extrapolation with no evidence) |
| Latest date | The last day of the month that is six months after the current month, and not beyond the validated lead range (7.4) |
| Disabled dates | Shown disabled with a reason, not hidden silently |
| Time zone | Current date from the server in the Africa/Kampala time zone (a small point, but "today" differs near midnight for UTC servers) |

Why snap to the month: 25 January and 5 January 2027 cannot be told apart by any model or test, because the training data has one value per month on the 15th. A linear blend between the mid-month estimates of two adjacent months would give different numbers for different days, but it implies an accuracy that cannot be checked. With a typical month-to-month change of about 5.6% (median) it would also be small compared with the model error. The estimate for a mid-month date and for a later date in the same month should therefore be identical, and the interface should say "monthly estimate".

Why the last allowed day is the end of the sixth month: with "exact date plus six months", 24 June 2027 would be allowed and 25 June not, although they have the same estimate.

### 7.2 Historical dates (before or at the data cutoff D, within the series span)

| Situation | Treatment |
|---|---|
| The month has a recorded value | **Show the recorded value, labelled as recorded**, rather than a model estimate. A model value for a month it was trained on is a refit, not an independent estimate. Optionally show a model value labelled "model fit" (owner decision 1) |
| The month has no record, records exist on both sides | Estimator G. Reliability depends on the gap length (section 3.2) and on cross-series information |
| The month is after the series' last record but ≤ D | A forecast from the last record (stale tail), by Estimator F. Labelled as a forecast |

The brief says the model estimates rather than retrieves. That is right for months without records, which is what the model can add. For months with records, an estimate that disagrees with the recorded value would be a worse answer, and one that reproduces it adds nothing.

### 7.3 Current date
- **[VERIFIED]** The dataset ends in 2026-07-15. A current date of 24 December 2026 therefore lies 5 months after the cutoff (lead 5). The "current-date" estimate is a **nowcast by forecasting**.
- It is produced by Estimator F at the lead from D. Series with an earlier last record have a longer effective distance.
- Its accuracy cannot be better than that of the forecast model at that lead, so it must be labelled as an estimate and shown with the latest actual record date.
- The distinction matters for the farmer: "today" is not a measured price.

### 7.4 Future dates and the six-month limit

Two limits apply together:
1. **Product limit [OWNER]:** target month ≤ month of the current date + 6 months.
2. **Evidence limit [RECOMMENDED]:** lead from the data cutoff k = T − D must be inside the range validated in evaluation for that series (proposed maximum K = 12, to be confirmed by results).

The allowed window is the intersection. Example for D = 2026-07, K = 12:

| Current date | Months offered (future) | Highest lead | Comment |
|---|---|---|---|
| 24 Dec 2026 | Jan to Jun 2027 | 11 | Full six months |
| Jan 2027 | Feb to Jul 2027 | 12 | Full six months |
| Mar 2027 | Apr to Jul 2027 | 12 | Window shortened by the evidence limit |
| Jul 2027 | none | n/a | The current month is lead 12; no future month is validated |
| Aug 2027 or later | none, and the current date itself is outside the validated range | ≥ 13 | Needs new data or an owner decision |

Consequence of "no mandatory update" **[VERIFIED by arithmetic]**: with the fixed cutoff 2026-07, the tool's validated life is about one year. The owner can accept this (and state it as a limitation of the academic project), or choose an optional, non-mandatory refresh. Not offering unvalidated dates is a design requirement, not an option.

Implementation notes (design only):
- The six-month rule is computed from calendar months, not 183 days.
- The limit is applied by the interface using the support table. The model is never asked for an unsupported date.
- Within the allowed window, reliability still varies by series (a stale series may have fewer supported leads).

---

## 8. Evaluation methodology

**[CONFIRMED earlier]** chronological splits, rolling origin, no random splitting of time series. **[RECOMMENDED]** details below.

### 8.1 Principle
Evaluate **each regime separately** and report them separately: gap-fill (G), nowcast (F at short lead), forecast (F at long lead). Never pool them. Within each, report by commodity, by lead or gap length, by price type, by market group (refugee settlement or other), and the number of cases behind each figure.

### 8.2 Forecast regime (F): rolling origin
- Origins are calendar months. At origin O, use only records at or before O. Targets are actual records at O+1 … O+12.
- Training cases for a given origin must have target months at or before O. Using cases whose target is later is a leak at long leads.
- Tuning on a validation block of target months. Final test: the last 12 target months, scored once after the selection rule is frozen. Split dates fixed in advance (owner decision 5 in the earlier list).
- Baselines at every origin and lead: last value, seasonal naive, same-month mean, drift.
- Results by lead, with emphasis on leads 5 to 12, which are what a request in late 2026 needs.

### 8.3 Historical gap-fill regime (G): masked-month evaluation
This is not a forecasting test, so time order is not the constraint; **leakage control is**.
- Choose recorded months, hide them from every feature and from training, and estimate them from the remaining data. This reproduces a real gap.
- Hide months in **blocks** of 1, 2–3, 4–6, 7–12 months to match the real gap lengths in 3.2. Single random months would be too easy.
- Models are refitted with the hidden months removed (grouped by time blocks), so no trained parameter has seen the hidden month. Hyperparameter tuning stays outside the final hidden set.
- Group handling: when a month is hidden for a series, also hide it for its near-duplicate series (Retail and Wholesale of the same market and commodity, `Maize` and `Maize (white)`), and use series-group folds, so that a neighbour cannot reveal the answer.
- Evaluate separately: gaps inside the series, and the stale tail (which belongs to F).
- Never describe a masked-gap score as forecast skill, and never score a model on months it was trained on.

### 8.4 Current-date (nowcast) regime
Evaluated as the forecast regime at leads 0 to 6 from the cutoff and by series staleness. Series with a record in the cutoff month are scored at lead 0.

### 8.5 Metrics
- **[CONFIRMED]** MAE, RMSE, R² where appropriate, plus additional metrics.
- **[RECOMMENDED]** MASE (scaling by a seasonal naive or interpolation baseline, matching the regime), sMAPE or MAPE, bias, and interval coverage and pinball loss when intervals are produced.
- Report on the UGX scale. Pooled MAE and RMSE across commodities are dominated by high-priced commodities; per-commodity results are the primary evidence.
- R² is shown next to the baseline's R²; level shifts can make R² look high for a naive forecast.
- Uncertainty of the metrics: cases from one series and one period are dependent, so use block resampling by series and by period rather than treating cases as independent.

### 8.6 Leakage checklist
`usdprice` and ratios built from it are excluded. No feature uses a record after the information cutoff. Rolling windows are shifted so they never contain T. Encoders and scalers are fitted on training data only. Retail and Wholesale are never mixed. Units are separate (one unit per commodity here, **[VERIFIED]**). Cross-series same-month features exist only in G. Masks and group folds are generated by code and tested. Automated tests check timestamps, windows, splits and masks (extending the roadmap section 6).

### 8.7 Selection
The rule is written down before the final test. The choice can differ by regime, commodity and lead. A model is used for a (series, regime, lead or gap) combination only if it beats the best baseline there; otherwise the support table marks it low reliability or unsupported. No algorithm is assumed best.

---

## 9. Technical limitations, risks and trade-offs

| # | Risk | Evidence or reasoning | Mitigation |
|---|---|---|---|
| 1 | False precision from a day-level date picker | All records are the 15th; month-to-month median change 5.6% **[VERIFIED]** | Snap to month; state "monthly estimate" |
| 2 | In-sample "estimates" for recorded months overstate accuracy | A model fitted to a month it saw reproduces it | Show recorded values; evaluate only on hidden months |
| 3 | Forecasts at leads 6 to 12 may not beat baselines | Naive differences of 15% to 22% (median); seasonal pattern unstable **[VERIFIED]** | Baselines as hard tests; honest reporting; low-reliability state |
| 4 | Seasonal learning has little history | 39.6% of records have 12, 24 and 36-month history; refugee markets start 2020-12 **[VERIFIED]** | Pooled seasonal profiles with year counts; shrinkage |
| 5 | Finite shelf life without new data | Cutoff 2026-07; validated lead range ends | Support table caps dates; owner chooses to accept or refresh optionally |
| 6 | Long gaps make historical estimates unreliable | 28% of missing months are in gaps longer than 12 months **[VERIFIED]** | Gap-length-specific error; unsupported beyond a threshold |
| 7 | Neighbour leakage in gap-fill | Near-duplicate series (Retail/Wholesale, Maize/Maize (white), refugee markets) | Group masking and group folds |
| 8 | Level shifts and inflation (nominal UGX) | Large 12-month differences **[VERIFIED]** | Log or ratio targets; level and trend features |
| 9 | Change in data density over time | Rows per year rise from 567 (2018) to about 5,000 (2023 to 2025) in the whole file **[VERIFIED]** | Evaluate by period and by market; check whether apparent shifts come from new markets |
| 10 | Uneven coverage | Several food commodities exist only in 13 refugee markets; Rice, Plantains, Maize old and thin **[VERIFIED]** | Support table; no national claims |
| 11 | Unknown meaning of the monthly value | **[NOT DOCUMENTED]** | Say so in outputs and the dissertation |
| 12 | Anomalous prices | One price of 2 UGX/KG; 488 large month-to-month changes in the file **[VERIFIED]** | Investigate; results with and without flags |
| 13 | Complexity of several estimators | Design choice | Shared features and metrics; test the unified-with-flags variant |
| 14 | Misuse as a transaction price | Product risk | Disclaimer; show regime, record date and cutoff |
| 15 | Clock dependence | Window depends on the server date | Pass the date explicitly in tests; use Africa/Kampala |
| 16 | Dataset provenance unknown | Source, retrieval date, licence not documented | Owner to supply |

Trade-offs of the proposed design: it is more work than one model, and a farmer sees a regime label and warnings rather than one uniform number. In return, every number shown has a validated error for its regime, and the evaluation can be defended academically.

---

## 10. Documents needing reconciliation (not edited in this task)

| Document | Statement to revise |
|---|---|
| `PROJECT_REQUIREMENTS.md` §3, §12.1 | "Estimation of past months not requested". Replace with: historical dates are required, with regimes |
| `PROJECT_REQUIREMENTS.md` §3 input 7, §4 | Forecast date is a calendar date picker, any day, mapped to a month |
| `PROJECT_REQUIREMENTS.md` §3 (input 7 text), §4.3 | Add the interval rule, and the historical, current and future routing |
| `PROJECT_REQUIREMENTS.md` §4.5, `TECHNICAL_IMPLEMENTATION_ROADMAP.md` §9 | The update process is described as required; the brief says it must not be mandatory. Make it optional and document the finite shelf life |
| `TECHNICAL_IMPLEMENTATION_ROADMAP.md` §3, §7 | Add Estimator G, masked-gap evaluation and per-regime reporting |
| `TECHNICAL_IMPLEMENTATION_ROADMAP.md` §4 | Remove calendar day features; add relative-position features |
| `DATA_DICTIONARY.md` §4 | State the in-scope missing-month share (17.1%) next to the whole-file figure (31%) |
| `README.md` | Mention historical and current-date estimation |

---

## 11. Decisions that need the project owner

1. **Recorded months.** For a historical date that has a recorded price, show the recorded value (recommended), the model estimate, or both with labels?
2. **Day-level dates.** Snap every date to its month and say "monthly estimate" (recommended), or blend between adjacent months for display only, knowing the blend cannot be tested?
3. **Six-month edge.** Last allowed day = end of the sixth calendar month (recommended), or exactly six months after today?
4. **Fixed cutoff.** Accept that, with a fixed cutoff of 2026-07 and no update, forecasts become unavailable during 2027, and state it as a limitation. Or allow an optional, non-mandatory refresh.
5. **Gaps and series ends.** Should dates inside very long gaps, or before a series' first record, be disabled (recommended) or offered with a low-reliability warning?
6. **Maize.** Treat `Maize` and `Maize (white)` as separate commodities (current assumption), or as one product? (Still open from earlier.)

Items that do not need an owner decision and will be set by evidence: maximum lead K, minimum observations per series, maximum gap length, model choice.

---

## 12. Recommended next development steps

No code is part of this task. Order of work:

1. **Reconcile the documents** listed in section 10, after the owner answers section 11 (documentation only).
2. **Project setup:** pinned environment, `.gitignore`, folders, raw-data checksum. Record that the dataset's source is unknown.
3. **Data scope and quality:** food scope, series catalogue (first record, last record, staleness, gap profile), anomaly table, lookup tables for the farmer inputs, a gap-length table.
4. **Evaluation framework before models:** rolling-origin splitter, block-masking generator with group handling, metric functions, leakage tests. Run the baselines only.
5. **Estimator F:** baselines, then the candidate models and comparators across leads 1 to 12. Compare direct and recursive, and target definitions.
6. **Estimator G:** baselines, then candidate models across gap lengths.
7. **Unified-with-flags experiment (option C)** against the separate estimators.
8. **Selection, one-time test, support table, uncertainty assessment.**
9. Only then: prediction service and farmer interface (the workflow in section 4 and the date rules in section 7), and any hosting. These come after model selection and need separate approval.

Steps 4 to 8 are the academic core of the project.
