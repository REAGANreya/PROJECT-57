# PROJECT 57: Technical Implementation Roadmap

This is a plan. Nothing here has been implemented, trained or deployed. Labels ([CONFIRMED], [VERIFIED], [WORKING], [RECOMMENDED], [OPEN]) and the definitions of current date R, target date d and month T, data cutoff D, latest actual record L, lead k and staleness s are in `docs/PROJECT_REQUIREMENTS.md` (v3). Dataset evidence is in `docs/audit/DATE_BASED_PRICE_ESTIMATION_RECOMMENDATIONS.md`. Python 3.12 was the kernel recorded in the existing notebook **[VERIFIED]**.

**[CONFIRMED]** Modelling and evaluation are the central academic deliverable. Application work follows model selection and needs separate approval.

---

## Implementation status

The code is a small pandas and scikit-learn project (`src/project57/`: `data.py`, `features.py`, `models.py`, `evaluation.py`) with an anomaly review module, four notebooks (`notebooks/`) and 33 automated tests. A simplified implementation of the plan below exists: food-scope data preparation and checks; leak-free features; baselines; six scikit-learn models; a review of flagged prices and a sensitivity analysis; chronological split and evaluation by horizon, commodity, market type and history. It differs from the plan in these ways: horizons 1, 3, 6, 9 and 12 months instead of every month up to 24; one training cut-off instead of several refits; no ablations; no uncertainty intervals; no architecture comparison (U, S, H). **No architecture and no final model have been selected**, the test period is unused, and the daily date-mapping layer is not implemented. See `docs/ML_EXPERIMENT_RESULTS.md`.

---

## 1. Principles

1. **[CONFIRMED]** Raw data is preserved. Cleaning, feature engineering, training and evaluation are separate stages.
2. **[CONFIRMED]** The dataset is the only required data. No external dataset and no dataset refresh is required.
3. **[CONFIRMED]** For every date, the displayed price is a model estimate, never a retrieved record presented as a prediction.
4. **[RECOMMENDED]** Each stage reads files and writes files; a stage never edits its input.
5. **[RECOMMENDED]** Decisions that affect results (scope, thresholds, selection rule, split dates) are committed in writing before the experiments that depend on them.
6. **[RECOMMENDED]** Report tables are generated from saved output files, never typed by hand.
7. **[CONFIRMED]** Missing months are never filled with invented actual observations.
8. **[RECOMMENDED]** Existing files are not renamed or moved without owner approval.

---

## 2. Pipeline

```
raw CSV (read only, checksum recorded)
   │ Stage 1: validation and cleaning (food scope, series catalogue, anomaly flags, lookups)
   ▼
interim/
   │ Stage 2: feature engineering (information-limited, per case)
   ▼
processed/  cases: (series, target month, information limit, features, target)
   │ Stage 3: training and tuning (baselines, ML models, time-series models; architecture candidates)
   ▼
models/ + predictions/ (held-out estimates with date case, distance or gap length, model)
   │ Stage 4: evaluation (metrics by date case, distance, commodity, price type, market group)
   ▼
reports/metrics/
   │ Stage 5: selection and the support and reliability table
   ▼
support table: series × date case × distance or gap → model, validated error, reliability label
```

The later application reads the support table and the stored history and estimates. It does not train models.

### Stage 1: Validation and cleaning
- Record the SHA-256 of the raw file.
- Food scope: `category != non-food` **[CONFIRMED]**. Current file: 24,169 rows, 16 commodities, 360 series **[VERIFIED]**. `Maize` and `Maize (white)` keep separate `commodity_id` values.
- Parse `date` to a month index. All dates are the 15th **[VERIFIED]**.
- Series key (market_id, commodity_id, pricetype). Unit is constant within a series **[VERIFIED]**.
- Series catalogue: first and last record, number of records, internal gaps (length distribution), staleness s relative to D, support flags.
- Lookup tables for the seven farmer inputs: district to markets, category to commodities, commodity to unit, (market, commodity) to price types.
- Anomalies are flagged in a separate table with reason and status, not deleted. Known: Maize (white), Gulu, 2021-06-15, price 2; 488 large month-to-month changes in the whole file (the in-scope subset is counted here) **[VERIFIED]**. Corrections, if any, are overlays, never edits of the raw file.
- Exit criteria: written cleaning rules; row counts before and after; no row removed without a reason code.

---

## 3. Dates, cases and distances

### 3.1 Date handling **[WORKING]**
- The picker accepts any date in the allowed window (section 9). The date is converted to a month index t = 12 × (year − 2006) + (month − 1) for the model.
- The dataset has one value per series per month, always dated the 15th **[VERIFIED]**. The day of month cannot be learned. The estimate is the price level for the month containing the date, and the interface says so. A smooth path through mid-month estimates is documented as an alternative (owner decision O1).

### 3.2 Date cases and information
| Case | Target month T | Information the model may use |
|---|---|---|
| Historical, bracketed | Inside the series span, before today | Records before T and after T (never T itself) |
| Historical, after the latest record | After the series' last record but at or before D | Records up to L |
| Current or future | After D, today or up to six months after today | Records up to D |

Cross-series records for the same month are allowed only where they legitimately exist (historical dates). They are not used after D.

### 3.3 Distance from the latest data
For dates after D, lead k = T − D. For a series with staleness s, the effective distance from its last record is k + s. Gap length is the number of consecutive missing months around T for bracketed dates.

Confirmed example (D = 2026-07): 24 December 2026 → k = 5. 25 January 2027 → k = 6. The latest selectable date for a request on 24 December 2026 (24 June 2027) → k = 11.

**[CONFIRMED]** The six-month window is not shortened because the data ends earlier. Distance only determines the reliability label (section 8). The evaluation range is provisionally 1 to 24 months **[OPEN]** (T3).

### 3.4 Producing a historical estimate **[OPEN]** (T1)
The estimate for a historical date must be an estimate, not a retrieved value.
- **H1:** the final model fitted on all data. The estimate for a recorded month is partly a refit of training data.
- **H2:** cross-fitted estimates: the month is held out (with its group) when the model that produces its estimate is fitted.
- **[RECOMMENDED]** Compare H1 and H2 in Phase 5 and prefer H2 if its cost is acceptable, because the displayed estimate then behaves like the evaluated one. Accuracy is always reported from hidden months.

### 3.5 Target definition **[OPEN]** (T5)
Compare log price, log ratio to an anchor (for example the price 12 months before T, or the latest earlier record), and raw UGX as reference. Report errors in UGX per unit. Reason: tree models do not extrapolate beyond the training price range, and nominal prices trend upward.

---

## 4. Feature catalogue (internal)

The seven farmer inputs are fixed (requirements section 3). The features below are internal and never entered by the farmer. Status `Data` = computable from the dataset. All features obey the information rules in section 3.2.

### 4.1 Temporal features of the target month T

| Feature | Definition | Status |
|---|---|---|
| Year | Calendar year of T. Use with care: trees cannot extrapolate to 2027. Test with and without | Data |
| Month | Calendar month of T, plus sine and cosine | Data |
| Quarter | Quarter of T | Data |
| Seasonal indicators | Month indicators or seasonal profile values derived from the data (no hard-coded outside seasons) | Data |
| Time trend | Month index, or months since the series' first record | Data |
| Day of month | **Not used.** Always 15 in training | n/a |

### 4.2 Position relative to the information
| Feature | Definition |
|---|---|
| Months to the latest earlier record, and to the next later record (if allowed) | Distance and gap length |
| Lead k and staleness s | For dates after D |
| Count of records and missing months in past windows | Missingness descriptors |

### 4.3 Historical price features (series level)
| Feature | Definition |
|---|---|
| Latest earlier price (and next later price where allowed) | In log |
| Lags | Prices 1, 2, 3, 6, 12 months before the information limit (missing allowed) |
| Rolling mean, minimum, maximum, standard deviation | Windows of 3, 6, 12 months, computed after the shift so windows never include T |
| Price changes and percentage changes | Over 1, 3, 6, 12 months |
| Historical volatility | Standard deviation of monthly log changes over past 6 and 12 months |

### 4.4 Same-month and seasonal features
| Feature | Definition |
|---|---|
| Same-month prior-year prices | Records at T−12, T−24, T−36 (only if allowed by the case; missing otherwise) |
| Adjacent seasonal prices | T−13, T−11, T−25, T−23 |
| Mean of the same month over earlier years | In log, with the number of years used |
| Seasonal profile | Mean deviation of log price from the yearly level by calendar month, per series, and pooled per commodity where it helps short series |
| Prior-year movement into T | Log change over the same stretch in the previous year |

For a distance up to 12 months from D, T−12 is at or before D, so the one-year anchor is an actual record. **[VERIFIED]** 75.9% of in-scope records have a record 12 months earlier, 56.5% have 12 and 24, 39.6% have 12, 24 and 36. Longer distances need the anchor from a forecast or an older year; this is a limitation, not a restriction on dates.

### 4.5 Identity features
Commodity (`Maize` and `Maize (white)` separate), market, district, category, price type, unit, optional latitude and longitude, and a refugee-settlement flag derived from the market name text "(refugee settlement)" (not a dataset column).

### 4.6 Cross-series features (historical dates only)
Same-month values of other markets for the same commodity, and of other commodities in the same market. Not available after D.

### 4.7 Excluded
`usdprice` and any ratio involving it; any value after the information limit; day of month; `priceflag` and `currency` (constant); external data (not required).

---

## 5. Architecture experiment **[CONFIRMED]** decided by evidence

**[CONFIRMED]** Do not assume one model or several. The final architecture must serve the seven-input workflow for historical, current and future dates.

| Candidate | Description | What to watch |
|---|---|---|
| U | One pooled model with position and availability features, trained with masking so it sees bracketed and forward-only situations | Mask design is a leakage risk; pooled loss mixes easy and hard cases |
| S | Separate models for bracketed historical dates and for dates after the latest record | More components |
| H | Shared base model with specialised adjustments | Complexity |
| Scope variants | Global, per-commodity (and price type), per-series (time-series models) | Short series; irregular gaps |

Decision procedure: all candidates use the same features, folds and metrics; the selection rule and the criteria (accuracy in each date case, reliability labelling, simplicity, ability to serve the workflow) are committed before the final test; if results are close, the simpler candidate wins. The hypothesis that bracketed and forward-only dates differ in difficulty is supported by descriptive evidence (naive differences of about 5% for a one-month gap against 15% to 22% at 6 to 12 months), but it is a hypothesis for the experiment, not a design decision.

### 5.1 Models and baselines **[CONFIRMED list]**
- Baselines: last value; seasonal naive; mean of the same month over earlier years; seasonal naive with drift; linear interpolation in log price (bracketed dates).
- Linear Regression (month terms and series effects, scaling and encoding in a pipeline), Decision Tree Regressor (depth-limited), Random Forest Regressor, Gradient Boosting Regressor, XGBoost if justified (same features and folds; kept or dropped on results).
- Time-series models where feasible (ETS or state-space per series with enough records and few gaps). Record the series on which they cannot run.
- Direct versus recursive strategies for dates after D; direct is the default hypothesis because recursion compounds errors at long distances.
- Hyperparameters are tuned only inside training windows. Seeds and package versions are saved with every run.

### 5.2 Uncertainty
Intervals from held-out residuals by date case and distance or gap length (empirical quantiles, conformal-style calibration, or quantile loss). Shown only if empirical coverage is close to the stated level; otherwise show the validated typical error.

---

## 6. Leakage controls and tests

**[CONFIRMED]** Prevent leakage from `usdprice`, future observations and improperly constructed rolling features; random splitting of time series; mixing Retail and Wholesale; mixing units.

| Test | What it checks |
|---|---|
| Feature allow-list | `usdprice`, any `price/usdprice` quantity and the target are not model inputs |
| Information-limit test | Every record used for a case is allowed for that case: at or before the information limit for dates after D; never the target month for historical dates |
| Shift test | On a synthetic series, changing a value that is not allowed leaves features unchanged; rolling windows never contain T |
| Split test | Training targets precede the validation origins; no random split function is used |
| Mask test | A hidden month (and its group) appears in no feature and in no training row of the model that estimates it |
| Fit-on-train test | Encoders and scalers fitted on training data only |
| Pricetype test | No feature mixes Retail and Wholesale of a series |
| Unit test | No pooled computation across units without unit-free scaling |
| Maize test | `Maize` and `Maize (white)` keep separate identities and are never merged in features or labels; they may be grouped for evaluation folds |
| Cross-series test | Same-month other-series features are absent for dates after D |
| Seasonal-anchor test | T−12, T−24 anchors used only when allowed by the case |

---

## 7. Validation and evaluation design

**[CONFIRMED]** Chronological train, validation and test splits; rolling-origin evaluation; no random splitting of time series.

### 7.1 Splits **[RECOMMENDED; dates OPEN, T6]**
- Final test: the last 12 target months of the data, scored once after the selection rule is frozen.
- Validation block before the test for tuning and model choice.
- Training: cases whose target months precede the validation block, built from data before their information limits.
- **[VERIFIED]** Whole-file row counts are low before 2021 (45 in 2006 to 957 in 2019) and about 5,000 per year from 2023, which constrains the history available for training and for holdout.

### 7.2 Dates after the cutoff (current and future)
- Rolling origin. Origins are calendar months. At each origin only records up to the origin are used. Targets are records at 1 to 24 months after the origin, as far as samples allow.
- Report by distance, with emphasis on distances 5 to 11 (the confirmed example) and on the full 1 to 24 range.
- Baselines at every origin and distance.

### 7.3 Historical dates (bracketed)
- Masked-month evaluation: hide recorded months from every feature and from fitting, and estimate them from the rest, in blocks of 1, 2 to 3, 4 to 6, 7 to 12 and more than 12 months matching the real gap structure **[VERIFIED]** (of the 4,999 missing in-scope months: 18.7% in 1-month gaps, 25.1% in 2 to 3, 13.8% in 4 to 6, 14.4% in 7 to 12, 28.0% in longer gaps).
- Group masking: hide the same month for near-duplicate series (Retail and Wholesale of one market and commodity; refugee-settlement markets sharing commodities and dates; `Maize` and `Maize (white)` in markets where both exist) so a neighbour cannot reveal the answer. Grouping is for evaluation only.
- Historical dates after the latest record are evaluated as dates after the cutoff.
- The score on a model's own training months is never reported as accuracy.

### 7.4 Metrics **[CONFIRMED + RECOMMENDED]**
MAE, RMSE, R² where appropriate; MASE, sMAPE or MAPE, bias; interval coverage and pinball loss if intervals are produced. UGX scale. Breakdowns: by date case, distance or gap length, commodity, price type, market, market group (refugee settlement or not), series length and staleness, with the number of cases. R² beside the baseline's R². Block resampling by series and period for uncertainty of the metrics.

### 7.5 Selection
The selection rule is frozen before the final test. Selection can differ by commodity, case and distance. A model is used for a case only if it beats the best baseline there; otherwise the case receives a lower reliability label.

---

## 8. Reliability labels and the support table

The evaluation produces a table, one row per (series, date case, distance or gap length): selected model, validated error, interval coverage (if any), staleness, number of cases, and a reliability label.

| Label | Use |
|---|---|
| Validated | Evaluation covers the case and the model beat the baselines |
| Low reliability | Covered, but no clear gain over baselines or thin evidence |
| Not validated at this distance | Distance or gap lies beyond the evaluated range. An estimate is still shown, with a warning |
| Not offered | The series lacks history or an evaluated model. Excluded from the option lists |

**[CONFIRMED]** Distance from the latest data changes the label. It does not remove dates from the six-month window.

---

## 9. Prediction workflow for the later application

**[CONFIRMED]** Seven inputs, unchanged.

```
1 District   ← districts present in the support table
2 Market     ← markets of the district present in the support table
3 Category   ← categories with offered series at the market
4 Commodity  ← commodities of the category at the market
5 Unit       ← looked up (automatic)
6 Price type ← Retail or Wholesale where available for (market, commodity)
7 Date       ← calendar date picker, any day in the allowed window
```

Allowed window **[CONFIRMED / WORKING]**: from the first record of the series (earlier dates shown unavailable, reason given; owner decision O4) to six months after the current date, which the website reads automatically. The window is not shortened because of the data cutoff. No default date.

For the selected date the application returns: the model's estimate in UGX per unit, the month it refers to and the note on the monthly basis; the date case (historical, current, future); the latest actual record date and cutoff D; the reliability label and validated typical error (and an interval if validated); history and forecast trend; the model version; warnings. It never presents a recorded value as the model's prediction. Whether a clearly labelled recorded observation may appear beside a historical estimate is owner decision O2 (default: not shown).

This section is a design only. No application is built.

---

## 10. Not required

- **Dataset refresh or continuous data collection:** not required **[CONFIRMED]**. The data is fixed; the six-month window stays available and reliability is described by distance. If the owner later chooses to add data, it would be a separate decision with its own validation.
- **External data (weather, fuel, exchange rate, inflation, production, supply):** not required and not assumed **[CONFIRMED]**. Possible future extensions only. Any would need a verified source and licence and values known at the time of the estimate. Using realised future values would be leakage.
- **Hosting:** not part of this plan until after model selection and approval.

---

## 11. Proposed repository layout

Created when the relevant phase starts. Moving existing files needs owner approval.

```
PROJECT-57/
├── README.md
├── wfp_food_prices_uga.csv          # existing, unchanged
├── Untitled1.ipynb                  # existing, unchanged
├── requirements.txt                 # Phase 1
├── .gitignore                       # Phase 1
├── docs/  (audit/, PROJECT_REQUIREMENTS.md, TECHNICAL_IMPLEMENTATION_ROADMAP.md, DATA_DICTIONARY.md)
├── notebooks/
├── src/project57/  data.py features.py models.py evaluation.py
├── tests/
└── reports/
```

---

## 12. Phases

| Phase | Goal | Deliverables | Exit criterion |
|---|---|---|---|
| 0. Documentation | Aligned requirements | Audit, requirements v3, roadmap, data dictionary, README, date assessment | Owner reviews open decisions |
| 1. Setup | Reproducible environment | `requirements.txt` (pinned), `.gitignore`, folders, checksum, source and licence note | Fresh clone installs and passes a smoke test |
| 2. Data scope and quality | Trusted food-scope data | Cleaning rules, series catalogue, gap table, lookups, anomaly table, thresholds and split dates fixed | Rules committed; anomalies reviewed |
| 3. EDA | Understand behaviour | Seasonality by commodity and market, trend and level shifts, refugee versus other markets, Maize versus Maize (white), series ends | Notebook with conclusions |
| 4. Evaluation framework and baselines | Fair test bench | Rolling-origin splitter, masked-month generator with group handling, metrics, baselines, leakage tests | All tests pass; baseline results saved |
| 5. Model and architecture comparison | Evidence | All candidate models and architectures U, S, H by date case, distance or gap, commodity; H1 versus H2; target definitions; with and without flagged anomalies | Reproducible from config and seed |
| 6. Selection and test | Final decision | Frozen rule, one-time test, support and reliability table, uncertainty assessment | Report tables from saved outputs |
| 7. Dissertation support | Write-up | Methods, results, limitations | Owner review |
| 8. Prediction service and farmer interface (later) | Make results usable | Service and interface following section 9 | Requires approval; starts only after Phase 6 |

---

## 13. Risks and unresolved limitations

| # | Risk or limitation | Evidence | Mitigation |
|---|---|---|---|
| 1 | Monthly data cannot support day-level estimates | All 31,940 records on the 15th **[VERIFIED]** | Estimate the month's level, disclose it; O1 |
| 2 | Estimates far from the latest data may have little value | Naive differences: 11.5% at 3 months, 16.4% at 6, 21.9% at 12 (median) **[VERIFIED]** | Reliability labels; interval only if validated; evaluate to 24 months |
| 3 | Distance grows with calendar time because the data is fixed | Cutoff 2026-07, no refresh **[CONFIRMED]** | Label by distance; state as a limitation |
| 4 | Historical estimates may reproduce training data | Method property | H2 cross-fitting; hidden-month evaluation |
| 5 | Seasonal signal modest and unstable | Range 7% to 21%; median year correlation 0.25 to 0.56 **[VERIFIED]** | Pooled profiles with year counts; honest reporting |
| 6 | Short seasonal history | 39.6% of records have 12, 24, 36-month history; refugee markets start 2020-12 **[VERIFIED]** | Pooling and shrinkage |
| 7 | Stale series | 134 of 360 end in 2026-07; 54 ended more than 12 months before. Maize and Rice end 2022-05 **[VERIFIED]** | Series-level support evidence; owner decision O5 |
| 8 | Long gaps | 28% of missing months in gaps over 12 months **[VERIFIED]** | Gap-specific error and labels |
| 9 | Neighbour leakage in historical estimation | Retail/Wholesale pairs, refugee markets, Maize and Maize (white) | Group masking |
| 10 | Level shifts, inflation | Large 12-month differences **[VERIFIED]** | Log or ratio targets |
| 11 | Change in data density | Whole-file rows per year 567 (2018), 2,925 (2021), about 5,000 (2023 to 2025) **[VERIFIED]** | Evaluate by period and market |
| 12 | Uneven coverage | Six commodities only in 13 refugee markets; Rice 1 market; Plantains 2 **[VERIFIED]** | Support table; no national claims |
| 13 | Anomalies | One price of 2 UGX/KG; 488 large changes **[VERIFIED]** | Investigate; with and without flags |
| 14 | Meaning of the monthly value and the dataset's provenance are not documented | **[NOT DOCUMENTED]** | Owner to supply; state in the dissertation |
| 15 | Misuse as a transaction price | Product risk | Disclaimer and labels |
| 16 | Clock dependence of the window | Window depends on the current date | Pass the date explicitly in tests |
| 17 | Application work crowding out modelling | Owner priority | Phase 8 after Phase 6 |

---

## 14. Remaining decisions

Technical questions T1 to T6 are settled by experiment; owner decisions O1 to O6 are in `docs/PROJECT_REQUIREMENTS.md` section 13. O1 to O4 should be answered before Phase 8. O5 and O6 do not block Phases 1 to 3.
