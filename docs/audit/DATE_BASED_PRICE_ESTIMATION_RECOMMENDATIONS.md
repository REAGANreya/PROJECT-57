# PROJECT 57: Date-Based Price Estimation and Forecasting. Assessment and Recommendations (v2, aligned)

Status: technical assessment. No models were trained, no implementation code was written, no dashboard or cloud resource was created, and the dataset was not changed. The only calculations are descriptive statistics on `wfp_food_prices_uga.csv` (section 3), computed with the Python standard library.

This version (v2) is aligned with the confirmed project vision in `docs/PROJECT_REQUIREMENTS.md` (v3). Where v1 of this report recommended something that the owner has since decided differently, v2 follows the decision (section 2 lists the changes).

Labels: **[CONFIRMED]** owner decision; **[VERIFIED]** recomputed from the dataset or read from the repository; **[WORKING]** specification used until an open item is decided; **[RECOMMENDED]** my proposal, untested; **[NOT DOCUMENTED]** the repository does not say.

---

## 0. Summary

| # | Question | Answer |
|---|---|---|
| 1 | Is one date-based estimation and forecasting model appropriate? | A single farmer workflow for historical, current and future dates is confirmed and appropriate. Whether it is served by one model, several specialised models or a hybrid is **not assumed**. It is decided by experiment (section 4). |
| 2 | How do historical, current and future estimation fit together? | Same seven inputs and same output format. Internally the information available differs by date, so evaluation and reliability labels are reported per date case (section 7). |
| 3 | How does the model learn across years? | Same-calendar-month history, seasonal profiles, calendar features, level and trend, all limited to the information legitimately available for the case (sections 5 and 6). |
| 4 | How are dates represented? | As a month index plus calendar features. Day of month is not a feature because every record is dated the 15th (section 6). |
| 5 | How do monthly observations support any calendar date? | The farmer may pick any date. The model estimates the price level of that date's month, and the interface says so. Day-level differences cannot be learned or validated (section 7.1). |
| 6 | Algorithms | The confirmed set, compared against strong baselines, plus time-series comparators (section 5). |
| 7 | Six-month limit | Dates up to six months after today are always selectable. Reliability is evaluated and labelled by distance from the latest data. It is never replaced by a shorter window (section 7.4). |
| 8 | Limitations | Monthly resolution; modest, unstable seasonality; distance from a fixed 2026-07 cutoff; stale series; gaps (section 9). |
| 9 | Evaluation without leakage | Rolling origin for dates after the cutoff, masked-month evaluation for historical dates, final test touched once (section 8). |
| 10 | One model, several, or another architecture? | Decide from results. Candidates and decision rule in section 4. |

---

## 1. Understanding of the intended system

**[CONFIRMED]** A farmer selects a location, a commodity, a price type and a date. The model estimates the commodity price for the selected date using patterns learned from historical data.

**[CONFIRMED]** Historical, current-date and future dates (up to six months after the current date) use the same workflow. For historical dates the system estimates the price with the model. It does not retrieve a recorded price and present it as the prediction.

**[CONFIRMED]** Inputs, in order: District, Market (filtered by district), Category, Commodity (filtered by category), Unit (automatic), Price type (Retail or Wholesale where available), Date (calendar date picker). The website reads the current date. The farmer selects the target date. Any calendar date can be selected, not only the 15th.

**[CONFIRMED]** Scope: all food commodities (processed and unprocessed), all markets in the dataset including refugee-settlement markets, `Maize` and `Maize (white)` kept separate. No mandatory external data and no dataset refresh. The dataset is not modified.

---

## 2. Changes from v1 of this report

| v1 recommendation | Confirmed decision | v2 treatment |
|---|---|---|
| Show the recorded value for historical months that have one | Historical dates must be model estimates, not retrieved records | The model estimate is the output. Honest evaluation uses hidden months, and cross-fitting is proposed (section 7.2) |
| Snap every date to its month | Any date selectable; limitations documented; no silent restriction to monthly selections | Picker unrestricted. The monthly basis is stated beside the result. A day-varying alternative is described (section 7.1) |
| Cap forecasts at a validated lead range of 12 months; "data out of date" state | Do not shorten the horizon because of the last observation date; evaluate reliability by horizon | No cap. Reliability labels by distance, evaluated to 24 months as far as samples allow (section 7.4) |
| Regime router with specialised estimators as the recommended architecture | Do not assume one or several models; decide by experiment | Architecture candidates and decision rule (section 4) |
| Optional or required refresh | No refresh requirement | Not part of the plan |
| `Maize` versus `Maize (white)` open | Kept separate | Confirmed |
| End of the sixth month as the last allowed date | Up to six months from the current date | Date arithmetic is the working rule; the alternative is open (O3) |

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
- Any day-level distinction inside a month would be small next to this month-scale noise, and it cannot be tested (all records are the 15th).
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
- The pattern is **unstable**: in many years its correlation with the average pattern is near zero or negative. The confirmed idea (learn a January estimate from earlier Januaries) is sound, but the evidence suggests seasonal features will help modestly and unevenly, and will not work as a stand-alone predictor.
- Vegetable oil and cassava flour show a weaker seasonal range than the cereals and beans.
- These are pooled descriptive averages. They do not explain causes and are not model results.

### 3.5 Earlier verified facts that still apply
- 360 in-scope series; 134 have a record in 2026-07, 225 within 6 months, 306 within 12 months, and 54 ended earlier.
- Same-month history: 75.9% of in-scope records have a record 12 months earlier in the same series, 56.5% have 12 and 24 months earlier, 39.6% have 12, 24 and 36 months earlier.
- Refugee-settlement markets start in 2020-12. Rice, Plantains and Maize have few markets and end between 2018 and 2022.
- The dataset ends in 2026-07 (all in `docs/DATA_DICTIONARY.md`).

---

## 4. Architecture: decided by experiment

**[CONFIRMED]** Do not assume that one model, or several specialised models, must be used. The final architecture must support the seven-input workflow for historical, current and future dates.

### 4.1 Why the question is real, from the evidence
**[VERIFIED]** (section 3.3) The error of simple references differs a lot with the information available: about 5% (median) when a month is bracketed by neighbouring records, against 15% to 22% when prices are six to twelve months apart. A model has to handle both situations. A single model can do it only if it knows which situation it is in, and it must not be scored on one pooled figure that hides the difference. This is a hypothesis to test, not a design decision.

### 4.2 Candidates

| Candidate | Description | Strengths | Risks |
|---|---|---|---|
| U | One pooled model with position and availability features (distance to the latest earlier record and to the next later one, if any), trained with masking so it sees both situations | One set of weights; simple interface | Mask design can leak; pooled loss mixes easy and hard cases |
| S | Separate models for dates bracketed by records and for dates after the latest record | Each trained and tuned for its own information | More components |
| H | A shared base model with specialised adjustments | Shares seasonal and identity learning | Complexity |
| Scope variants | Global across series, per commodity (and price type), per series (time-series models) | Per-commodity keeps `Maize` and `Maize (white)` patterns apart | Short series; irregular gaps |

### 4.3 Decision rule **[RECOMMENDED]**
All candidates use the same features, folds and metrics. The criteria are written before the final test: accuracy in each date case and distance, reliability labelling, simplicity, and ability to serve the seven-input workflow. If results are close, the simpler candidate is chosen. The farmer-facing workflow does not change whichever candidate wins.

### 4.4 Interface contract (independent of the architecture)
```
Seven inputs (District → Market → Category → Commodity → Unit → Price type → Date)
        │
        ▼
Series lookup (market, commodity, price type) and support table
        │
        ▼
Date → target month T and date case (historical, current, future);
       distance from the latest data (lead k, staleness s) or gap length
        │
        ▼
Selected architecture → estimate (UGX per unit)
        │
        ▼
Output: estimate, month it refers to, date case, latest actual record date,
        data cutoff, reliability label and validated error, interval if validated, warnings
```

---

## 5. Recommended modelling approach

### 5.1 Common choices **[RECOMMENDED]**
- **Unit of time:** the calendar month. Series key (market_id, commodity_id, pricetype); unit constant within a series **[VERIFIED]**. Retail and Wholesale are never mixed. `Maize` and `Maize (white)` keep separate identities.
- **Target:** compare log price, and log ratio to an anchor (an earlier record or the same month a year earlier). Report errors in UGX per unit. Tree models do not extrapolate beyond the training price range, and nominal prices trend upward.
- **Pooled training** across series with identity features, so short series borrow strength from long ones; compare with per-commodity models.
- **Information only from the dataset.** No external data is required or assumed.

### 5.2 Models
**[CONFIRMED list]** naive and seasonal-naive baselines; Linear Regression; Decision Tree Regressor; Random Forest Regressor; Gradient Boosting; XGBoost if justified; suitable time-series models where feasible.

**[RECOMMENDED]** details:
- Baselines: last value; same month last year; mean of the same month over earlier years; seasonal naive with drift; linear interpolation in log price for bracketed dates.
- Linear Regression with month terms and series effects (interpretable reference); Decision Tree as a diagnostic reference; Random Forest, Gradient Boosting and XGBoost as the pooled non-linear candidates. XGBoost is justified for tabular data with many missing lags, and kept or dropped on results.
- ETS or state-space (local level plus seasonal) per series where there are enough records and few gaps. State-space models handle missing months naturally. They are comparators, because they do not learn across series.
- Direct versus recursive strategies for dates after the cutoff. Direct is the default hypothesis because recursion compounds errors at long distances.
- Deep sequence models are not a priority: with 360 short, irregular series and noise of this size there is no evidence they would justify their complexity. This is not excluded by the evidence, only deprioritised.

### 5.3 Uncertainty **[RECOMMENDED]**
Intervals from held-out residuals by date case and distance or gap length (empirical quantiles, conformal-style calibration, or quantile loss). Shown only if empirical coverage is close to the stated level. Otherwise the validated typical error is shown and the interface says no interval is available. Expect wide intervals at long distances.

### 5.4 Expectation management
The evidence in sections 3.3 and 3.4 means the model may improve only modestly on the baselines at long distances. That is a legitimate academic outcome if reported honestly and carried into the reliability labels.

---

## 6. Date feature engineering

### 6.1 What the date is in this dataset
All records are dated the 15th **[VERIFIED]**, so for modelling the date is a **month index** t = 12 × (year − 2006) + (month − 1). The farmer's calendar date selects a target month T. Day of month is not a feature: it is constant in training and has no information.

### 6.2 Features of the target month (known in advance)
| Feature | Notes |
|---|---|
| Month of year, sine and cosine | Core seasonal feature |
| Quarter | Optional |
| Calendar year, time index | Use with care. Trees cannot extrapolate to later years. Test with and without |
| Months since the series' first record | Series maturity |
| Seasonal indicators | Derived from the data's own seasonal profile. Not hard-coded rainy or harvest seasons, which would need outside information |

### 6.3 Position and information
| Feature | Historical, bracketed | After the latest record or after the cutoff |
|---|---|---|
| Distance to the earlier and later records, and their prices | both | earlier only |
| Lead from the cutoff, staleness of the series | n/a | yes |
| Prices at T−12, T−24, T−36 and neighbours T−13, T−11 | yes if recorded | yes if at or before the information limit. For distances up to 12 months from the cutoff, T−12 is always an actual record |
| Seasonal profile (per series, pooled per commodity) | yes | yes, from data available at the limit |
| Rolling mean, standard deviation, changes, volatility | around T, never including T | past only, after a shift |
| Same-month values of other series | yes, where they legitimately exist | no |

### 6.4 Learning multi-year patterns
- Same-month features give the model the earlier Januaries (and their neighbours) when estimating a January date.
- The seasonal profile pools information across years. Pool across markets within a commodity (never across `Maize` and `Maize (white)`) to help short series, with shrinkage where profiles disagree.
- Include the number of years behind each seasonal feature so the model can discount thin profiles. **[VERIFIED]** limits: seasonal profiles are unstable across years (section 3.4).
- The previous year's movement into T captures how last year moved over the same stretch.

### 6.5 Excluded
`usdprice` and any ratio of `price` to `usdprice`; any record not legitimately available for the case; day of month; `priceflag` and `currency` (constant); external data (not required).

---

## 7. Estimation strategy for historical, current and future dates

### 7.1 Arbitrary calendar dates **[WORKING; O1 open]**
The picker accepts any date in the allowed window and is not restricted to the 15th or to months.

What the data permits **[VERIFIED]**: one value per series per month, always dated the 15th. The model cannot learn or be tested on price differences between days of a month. The median absolute change between consecutive monthly records is about 5.6%, which is larger than any day-level adjustment that could be justified.

Working specification:
- The model estimates the price level for the month containing the date.
- The interface states the basis in plain words beside the result, for example: "Estimate for January 2027. WFP prices are monthly, so this value does not change by day within the month."
- This is a disclosed limitation. It is not a restriction on selection.

Alternative (owner decision O1): a smooth path through the model's mid-month estimates, so that 5 January and 25 January give different values. It produces day-to-day variation that cannot be validated and implies a precision the data does not have. For dates after the 15th it needs the next month's estimate, which may lie just beyond the six-month window. It is described here and not adopted unless the owner chooses it.

### 7.2 Historical dates
**[CONFIRMED]** The price shown is the model's estimate. A recorded value is not retrieved and presented as the prediction.

The honest-estimation problem **[RECOMMENDED]**:
- If the final model was fitted on a recorded month and is asked about that month, its estimate largely reproduces training data. Its closeness to the record is then not evidence of accuracy.
- Accuracy evidence must come from months hidden from the model (section 8.3).
- To make the displayed estimate behave like the evaluated one, estimates for historical months can be produced by **cross-fitted** models in which the month (and its group) was held out. This is the recommended default. The alternative, one model fitted on all data, is cheaper but in-sample for recorded months. Compare both in the experiments (technical question T1).
- Whether a clearly labelled recorded observation may be shown beside a historical estimate for context is an owner decision (O2). Default: not shown.

Date cases inside history:

| Situation | Treatment |
|---|---|
| Month inside the series span with records on both sides | Estimate using both sides. Reliability depends on the gap length (section 3.2) |
| Month after the series' last record but at or before the cutoff | Estimate from earlier records only. Labelled with its distance from the last record |
| Month before the series' first record | No data basis. Shown unavailable with the reason (O4) |

### 7.3 Current date
**[VERIFIED]** The dataset ends in 2026-07-15. For 24 December 2026 the model has no record for the current month: the estimate is made 5 months after the latest data. It is an estimate by forecasting, labelled as such with the latest actual record date.

### 7.4 Future dates and the six-month window
**[CONFIRMED]** Dates up to six months after the current date are selectable. The window is not shortened because of the dataset's last observation date.

| Request date | Latest selectable date (working rule: six calendar months) | Distance from the cutoff 2026-07 |
|---|---|---|
| 24 Dec 2026 | 24 Jun 2027 | 11 months |
| 24 Mar 2027 | 24 Sep 2027 | 14 months |
| 24 Dec 2027 | 24 Jun 2028 | 23 months |

With a fixed dataset the distance grows with calendar time. The response is evaluation and labelling, not removal:
- Evaluate reliability for distances of 1 to 24 months from the information limit, as far as sample sizes allow, reporting the number of cases (technical question T3).
- Show the label (Validated, Low reliability, Not validated at this distance) and the validated typical error for the distance. Beyond the evaluated range the estimate is shown with a prominent warning (O4).
- Series-level support (enough history and an evaluated model) is a different matter from the date window. It decides whether a combination is offered at all.

**Genuine technical concern.** The further the target is from the latest data, the less the data can say about it, and an estimate with a warning may still mislead. The evaluation will measure how fast accuracy deteriorates. If it shows that estimates beyond some distance are no better than a seasonal naive value, the owner may want to reconsider how such results are shown. This report does not pre-empt that decision.

### 7.5 Edge rule for the last date **[WORKING; O3 open]**
The latest selectable date is the current date plus six calendar months (clamped to the end of a shorter month). Under the monthly basis, the last days of the sixth month and the days just beyond it have the same estimate. Allowing the whole sixth month is a possible alternative.

---

## 8. Evaluation methodology

**[CONFIRMED]** Chronological train, validation and test splitting; rolling-origin evaluation; no random splitting of time series. Details **[RECOMMENDED]**:

### 8.1 Principle
Report results separately for each date case and by distance or gap length: bracketed historical dates, historical dates after the latest record, and dates after the cutoff (current and future). Also by commodity, price type, market and market group (refugee settlement or not), with the number of cases. A single pooled figure would hide the differences shown in section 3.3.

### 8.2 Dates after the cutoff: rolling origin
- Origins are calendar months. At origin O only records at or before O are used.
- Training cases for an origin have targets at or before O. Using cases whose target is later is a leak at long distances.
- Targets are records 1 to 24 months after the origin, as far as samples allow. Emphasis on distances 5 to 11 (the confirmed example) and the full range.
- Baselines at every origin and distance.
- Tuning on a validation block of target months. Final test: the last 12 target months, scored once after the selection rule is frozen (split dates: technical question T6).

### 8.3 Historical dates: masked months
- Hide recorded months from every feature and from fitting, and estimate them from the remaining data. This reproduces a real gap. A model never gets credit for months it was trained on.
- Hide months in **blocks** of 1, 2 to 3, 4 to 6, 7 to 12 and more than 12 months, matching the real gap structure (section 3.2), not only single random months.
- Group masking: hide the same month for near-duplicate series (Retail and Wholesale of one market and commodity, refugee settlements that share commodities and dates, and `Maize` with `Maize (white)` where both exist), so a neighbour cannot reveal the answer. Grouping is for evaluation. It does not merge the commodities for modelling.
- Time order is not the constraint for bracketed dates. Leakage control is.
- Never describe a masked-month score as forecast skill.

### 8.4 Metrics
**[CONFIRMED]** MAE, RMSE, R² where appropriate, additional forecasting metrics. **[RECOMMENDED]** MASE, sMAPE or MAPE, bias, interval coverage and pinball loss. Report on the UGX scale. Per-commodity results are primary because pooled MAE and RMSE are dominated by high-priced commodities. R² is shown with the baseline's R². Block resampling by series and period gives uncertainty for the metrics.

### 8.5 Leakage checklist
`usdprice` and ratios built from it excluded. No feature uses a record not legitimately available for the case. Rolling windows never contain the target. Encoders and scalers are fitted on training data only. Retail and Wholesale are never mixed. Units are separate (one unit per commodity here, **[VERIFIED]**). Cross-series same-month features exist only for historical dates. Masks and group folds are generated by code and tested (roadmap section 6).

### 8.6 Selection
The rule is written down before the final test. The choice can differ by commodity, date case and distance. A model is used for a case only if it beats the best baseline there; otherwise the reliability label is lower. No algorithm is assumed to be best.

---

## 9. Technical limitations, risks and trade-offs

| # | Risk | Evidence or reasoning | Mitigation |
|---|---|---|---|
| 1 | No day-level information | All records on the 15th; median monthly change 5.6% **[VERIFIED]** | Month-level estimate disclosed beside the result |
| 2 | Historical estimates may reproduce training data | Method property | Hidden-month evaluation; cross-fitting (T1) |
| 3 | Long-distance estimates may be no better than baselines | Naive differences 15% to 22% at 6 to 12 months; unstable seasonality **[VERIFIED]** | Reliability labels; baselines as the hard test; honest reporting |
| 4 | Distance grows over time because the data is fixed | Cutoff 2026-07, no refresh **[CONFIRMED]** | Reliability by distance; limitation stated |
| 5 | Little same-month history | 39.6% of records have 12, 24 and 36-month history; refugee markets start 2020-12 **[VERIFIED]** | Pooled profiles with year counts; shrinkage |
| 6 | Long gaps | 28% of missing months are in gaps over 12 months **[VERIFIED]** | Gap-specific error and labels |
| 7 | Neighbour leakage | Retail/Wholesale pairs, refugee markets, Maize with Maize (white) | Group masking |
| 8 | Level shifts and inflation | Large 12-month differences **[VERIFIED]** | Log or ratio targets; level and trend features |
| 9 | Change in data density | Whole-file rows per year 567 (2018), 2,925 (2021), about 5,000 (2023 to 2025) **[VERIFIED]** | Evaluate by period and market |
| 10 | Uneven coverage | Several food commodities exist only in 13 refugee markets; Rice, Plantains, Maize old and thin **[VERIFIED]** | Support table; no national claims |
| 11 | Stale series | `Maize` and Rice end 2022-05; Plantains 2018-11; 54 series ended more than 12 months before the cutoff **[VERIFIED]** | Offer only with evaluation evidence (O5) |
| 12 | Meaning of the monthly value is not documented | **[NOT DOCUMENTED]** | State it in outputs and the dissertation |
| 13 | Anomalous prices | One price of 2 UGX/KG; 488 large month-to-month changes in the file **[VERIFIED]** | Investigate; results with and without flags |
| 14 | Misuse as a transaction price | Product risk | Disclaimer; show date case, record date and cutoff |
| 15 | Complexity of architecture candidates | Design choice | Same features and metrics; simplicity as a tie-break |
| 16 | Dataset provenance unknown | Source, retrieval date and licence not documented | Owner to supply |

---

## 10. Documentation alignment status

The following documents describe one system, as confirmed by the owner, and were reconciled together with this report:

| Document | Alignment |
|---|---|
| `README.md` | Vision, three date cases, any date selectable, six-month window, status |
| `docs/PROJECT_REQUIREMENTS.md` (v3) | Authoritative requirements, decisions and open items |
| `docs/TECHNICAL_IMPLEMENTATION_ROADMAP.md` | Date cases, features, architecture experiment, evaluation, phases |
| `docs/DATA_DICTIONARY.md` | Input 7 is Date; `Maize` and `Maize (white)` separate; optional external data |
| `docs/audit/PROJECT57_INITIAL_AUDIT.md` | Kept intact. Addendum lists superseded recommendations |

---

## 11. Open decisions

Owner decisions (same numbering as `PROJECT_REQUIREMENTS.md` section 13.3):
- **O1** Within-month representation of an arbitrary date. Working: monthly level, disclosed. Alternative: smooth path between mid-month estimates.
- **O2** Show a clearly labelled recorded observation beside a historical estimate? Default: not shown.
- **O3** Last allowed date: current date plus six calendar months (working), or the end of the sixth month.
- **O4** Dates before a series' first record (working: shown unavailable with the reason), and dates beyond the evaluated distance (working: estimate with a warning).
- **O5** Offering very old series (`Maize`, Rice, Plantains, markets that stopped reporting).
- **O6** Dataset source, retrieval date and licence.

Technical questions settled by experiment: T1 (how historical estimates are produced), T2 (architecture), T3 (evaluated distance range and labels beyond it), T4 (series thresholds), T5 (target definition and feature set), T6 (split dates).

---

## 12. Recommended next development steps

No model code is part of the current stage.

1. Owner answers O1 to O6 where possible (O1 to O4 before any application work).
2. **Setup:** pinned environment, `.gitignore`, folders, raw-data checksum, source and licence note.
3. **Data scope and quality:** food scope, series catalogue (first and last record, staleness, gap profile), anomaly table, lookup tables for the seven inputs.
4. **Evaluation framework before models:** rolling-origin splitter, block-masking generator with group handling, metrics, leakage tests. Run the baselines only.
5. **Model and architecture comparison:** the confirmed models across date cases, distances and gap lengths. Compare U, S and H, H1 against H2, and target definitions.
6. **Selection, one-time test, support and reliability table, uncertainty assessment.**
7. Only then: prediction service and farmer interface following the workflow in the roadmap, after approval.

Steps 4 to 6 are the academic core of the project.
