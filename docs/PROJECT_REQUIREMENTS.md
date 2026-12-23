# PROJECT 57: Project Requirements

Project: Development and Evaluation of a Machine Learning Model for Agricultural Commodity Price Estimation and Forecasting in Uganda.

Status of this document: planning only. No models have been trained, no application exists, and no cloud resources have been created.

## How to read this document

Every item carries one of three labels.

| Label | Meaning |
|---|---|
| **[CONFIRMED]** | Decision confirmed by the project owner. |
| **[VERIFIED]** | Fact read from the repository or recomputed from `wfp_food_prices_uga.csv`. Re-checkable. |
| **[RECOMMENDED]** | Proposal by the engineering lead. Not yet agreed. |
| **[OPEN]** | Unresolved. Needs a decision. Listed again in section 11. |

Background and evidence are in `docs/audit/PROJECT57_INITIAL_AUDIT.md`. No separate project proposal or other documentation existed in the repository when this was written; the repository contained only `README.md`, `Untitled1.ipynb` and the CSV.

---

## 1. Purpose

**[CONFIRMED]** Estimate and forecast agricultural commodity prices in Uganda to support farmers' marketing and planting decisions.

## 2. Scope

| Item | Decision |
|---|---|
| Geographic coverage | **[CONFIRMED]** Whole Uganda. |
| Market coverage | **[CONFIRMED]** All suitable markets represented in the dataset, including refugee-settlement markets. |
| Forecast frequency | **[CONFIRMED]** Monthly. |
| Maximum horizon | **[CONFIRMED]** Six months ahead. |

### 2.1 Limits on the coverage claim
- **[VERIFIED]** The dataset contains 43 markets in 37 districts (`admin1`), of which 13 are refugee-settlement markets. Many districts of Uganda are not represented. "Whole Uganda" is therefore the intended geographic ambition, not a description of the data.
- **[RECOMMENDED]** All user-facing text must say "markets in the WFP dataset" and must not claim national coverage. The district and market lists in the application must come from the data, never from an external list of Ugandan districts.
- **[VERIFIED]** Coverage is uneven. For example, Plantains have only 2 markets and end in 2018-11. Rice has 1 market and ends in 2022-05. Several commodities exist only in the 13 refugee-settlement markets.
- **[CONFIRMED]** Not every market and commodity will support a six-month forecast (section 7 defines how support is decided).
- **[RECOMMENDED]** "Suitable markets" means markets with at least one series that passes the eligibility rules in section 7. The rules are provisional until the data-scope notebook has been reviewed.

### 2.2 Commodities in scope
- **[OPEN]** The goal says "agricultural commodity". The dataset has 38 commodities, of which 22 are in the `non-food` category (tools, clothing, stationery, charcoal, firewood and similar) **[VERIFIED]**.
- **[RECOMMENDED]** Exclude the `non-food` category from the farmer-facing tool and from model comparison. Food categories remain: cereals and tubers, pulses and nuts, vegetables and fruits, oil and fats, meat/fish/eggs, milk and dairy, miscellaneous food (7 categories, 16 commodities) **[VERIFIED]**.
- **[OPEN]** Whether processed foods (Maize flour, Millet flour, Cassava flour, Vegetable oil) count as "agricultural commodities". They are in the dataset's food categories and are retained in this plan until the owner decides.
- **[OPEN]** Whether `Maize` (to 2022-05, 5 markets) and `Maize (white)` (from 2011-04, 42 markets) are one product. They are separate `commodity_id` values **[VERIFIED]** and are kept separate until decided.

---

## 3. Two prediction tasks

**[RECOMMENDED]** Keep estimation and forecasting separate in code, evaluation and reporting.

| | Estimation | Forecasting |
|---|---|---|
| Question | Price for a month that has no record, using information from the same or earlier months | Price for a future month, using only information up to the forecast origin |
| Relation to farmer input | Secondary. Useful for filling historical gaps in charts. | **Primary.** The farmer selects a future month. |
| Validation | Chronological split and leave-market-out | Rolling-origin, per horizon 1 to 6 |

**[OPEN]** Whether the application must offer estimation for past months at all. The confirmed farmer input is a future month, which is forecasting.

---

## 4. Farmer-facing inputs

**[CONFIRMED]** Inputs, in this order. No other manual inputs.

| # | Input | Behaviour | Source in dataset |
|---|---|---|---|
| 1 | District | List of districts that have at least one supported series. | `admin1` |
| 2 | Market | Filtered by the selected district. | `market` (with `market_id`) |
| 3 | Category | Categories available at the selected market. | `category` |
| 4 | Commodity | Filtered by the selected category (and market). | `commodity` (with `commodity_id`) |
| 5 | Unit | Selected automatically for the commodity. Not editable. | `unit` |
| 6 | Price type | Retail or Wholesale. Shown only where the selected market and commodity have both. Selected automatically if only one exists. | `pricetype` |
| 7 | Forecast date | A future month, up to six months ahead. | Derived from the calendar |

### 4.1 Verified facts that support this design
- **[VERIFIED]** Each `market` belongs to exactly one district (`admin1`). No market appears in two districts.
- **[VERIFIED]** Districts with more than one market: Kaabong (Kaabong, Karenga), Nakapiripirit (Nabilatuk, Namalu), Arua (Arua, Imvepi, Rhino Camp), Hoima (Hoima, Kyangwali), Isingiro (Nakivale, Oruchinga). Other districts have one market each.
- **[VERIFIED]** Each `commodity` belongs to exactly one `category`.
- **[VERIFIED]** Each `commodity` has exactly one `unit` across the whole dataset, so the automatic unit selection (input 5) is unambiguous in the current data. No series has more than one unit.
- **[VERIFIED]** Wholesale records exist only in Busia, Owino, Lira and Masindi. All other markets are Retail only, so input 6 is hidden for those markets.
- **[VERIFIED]** The `Rice` commodity is Wholesale only (Owino).

### 4.2 Rules
- **[RECOMMENDED]** The option lists are built from a precomputed "supported series" table generated by the data pipeline, so the application cannot offer a combination the models have not been evaluated on.
- **[RECOMMENDED]** If a list would be empty, the application shows a message instead of an empty control.
- **[RECOMMENDED]** Unit and currency are displayed read-only next to the result.
- **[OPEN]** Meaning of "up to six months ahead". Options: (a) six months after the current calendar month; (b) six months after the last observation in the selected series. The dataset ends in 2026-07 and many series end earlier **[VERIFIED]**, so the two differ. Recommended: use (b) as the model constraint, and show a warning when the series is stale (section 6.4).

---

## 5. Outputs

**[CONFIRMED]** The system should eventually provide:

1. Estimated commodity price for the selected month.
2. Unit of measurement and currency (UGX).
3. Historical price trend.
4. Forecast trend for up to six months.
5. Appropriate uncertainty information where statistically supported.
6. Clear warnings when a requested combination is unsupported or unreliable.

**[CONFIRMED]** Estimates must not be presented as guaranteed transaction prices.

**[VERIFIED]** The dataset has `currency = UGX` for every row.

### 5.1 Recommendations
- **[RECOMMENDED]** Wording: "Estimated price", with the model version, the date of the last observation used, and the sentence "This is a statistical estimate from WFP market monitoring data. Actual prices you are offered may differ."
- **[RECOMMENDED]** Uncertainty: show a prediction interval only if it is validated on rolling-origin results (empirical coverage close to the nominal level). If not validated, show the historical error (for example median absolute error at that horizon) instead of an interval. Do not show an interval whose coverage has not been checked.
- **[RECOMMENDED]** Historical trend: observed prices only, with gaps shown as gaps (not interpolated lines) **[VERIFIED: about 31% of months are missing within series spans]**.

---

## 6. Warnings and unsupported combinations

**[RECOMMENDED]** The application returns one of four states per request. Thresholds are placeholders to be set from evaluation results.

| State | Condition (provisional) | Behaviour |
|---|---|---|
| Supported | Series passes eligibility and the model beat the baseline at this horizon in rolling-origin testing | Show estimate, trend, uncertainty |
| Low reliability | Series passes minimum history but model did not beat the baseline at this horizon, or recent data is sparse | Show estimate with a prominent warning, or baseline only |
| Stale | Last observation older than a set number of months | Show history, warn, restrict horizon |
| Unsupported | Too little history, or no records for the combination | No estimate; explain why |

### 6.1 Verified examples of limited support
- **[VERIFIED]** Of 646 series (market, commodity, price type), 438 have at least 24 monthly observations, 502 have an observation within the last 6 months of the file (up to 2026-07), and 322 satisfy both. These counts apply the **provisional** thresholds above to the raw data. They are descriptive, not a statement about forecast quality.
- **[VERIFIED]** Some markets stop reporting earlier than the end of the file (for example Kabale 2022-05, Kiboga 2014-04, Mukono and Wakiso 2025-04).

---

## 7. Series eligibility (provisional)

**[RECOMMENDED]** A series is a unique (market_id, commodity_id, pricetype). Unit is constant within a series **[VERIFIED]**.

| Rule | Provisional value | Status |
|---|---|---|
| Minimum number of monthly observations | 24 | [OPEN] confirm by experiment |
| Recent data requirement | Last observation within a set number of months of the dataset end | [OPEN] |
| Maximum share of missing months inside the span | To be set from the data | [OPEN] |
| Support per horizon | A series is supported at horizon h only if evaluation shows it beats the baseline at h | [RECOMMENDED] |

**[CONFIRMED]** Not every series needs to support a six-month forecast. A series may support horizons 1 to 3 only, and the application must show that.

---

## 8. Machine-learning requirements

### 8.1 Candidate models
**[CONFIRMED]** Compare multiple candidates. Do not assume one is best.
- Linear Regression
- Decision Tree Regressor
- Random Forest Regressor
- Gradient Boosting Regressor
- XGBoost, if justified
- Appropriate naive forecasting baselines

**[RECOMMENDED]** Baselines: last observed value; same month in the previous year; seasonal naive with drift. XGBoost is justified for this tabular problem and is recommended to be included, using the same features and folds as the others. The model is retained or dropped on test results.
**[RECOMMENDED]** Optional statistical baseline per series (ETS or ARIMA family), run after the main comparison, for series with sufficient history.

### 8.2 Validation
**[CONFIRMED]** Chronological validation and rolling-origin testing.

**[RECOMMENDED]** Details:
- Origins are calendar months, not row counts, because the file contains many rows per month.
- For each origin, predict horizons 1 to 6.
- A final holdout period is set aside before any tuning and is touched once. Length to be decided **[OPEN]**; 12 months is a candidate. **[VERIFIED]** Observation counts rise sharply from 2021, so a short history before 2021 limits earlier evaluation for most series.
- Hyperparameter tuning uses only data before the origin.
- Group-aware evaluation for new markets (leave-market-out) is reported separately, since refugee-settlement markets share commodities and dates and could inflate results if split randomly.

### 8.3 Metrics
**[CONFIRMED]** MAE, RMSE, R², plus suitable supplementary metrics.

**[RECOMMENDED]** Supplementary: MAPE or sMAPE, MASE (scaled against the naive forecast), bias (mean error), and interval coverage if intervals are produced. Report all metrics on the UGX scale, by commodity and by horizon, never only pooled. Pooled values are dominated by high-priced commodities.

### 8.4 Model selection
**[CONFIRMED]** Choose the best-performing model from actual test results, evaluated by commodity and forecasting horizon.

**[RECOMMENDED]** Selection may differ by commodity or horizon. A model is eligible for a series and horizon only if it beats the best naive baseline on the rolling-origin results. The selection rule is written down before running the tests.

### 8.5 Data leakage controls
**[CONFIRMED]** Prevent leakage, particularly from `usdprice`, future observations and improperly constructed rolling features.

**[RECOMMENDED]** Implementation:
1. `usdprice` is excluded from every feature set. **[VERIFIED]** It is a conversion of `price`. It is also a candidate target only if the project later decides to forecast in USD, which is not in scope.
2. No random train/test splits.
3. Lag and rolling features are computed per series from observations strictly before the forecast origin (shift before roll).
4. Encoders, scalers and imputers are fitted on the training window only.
5. Same-month values of other commodities are not used as features in forecasting, because they are not known at the forecast origin.
6. Retail and Wholesale values of the same market, commodity and month are never used as inputs for each other.
7. Automated tests check that for every training row, all feature timestamps are earlier than the origin.

---

## 9. Technical safeguards

**[CONFIRMED]**
- Preserve original raw data.
- Separate data cleaning, feature engineering, model training and evaluation.
- Do not mix Retail and Wholesale observations indiscriminately.
- Keep different measurement units separate unless valid conversions exist.
- Investigate anomalous prices instead of silently deleting them.
- Do not assume every market and commodity supports a six-month forecast.
- Do not claim complete national market coverage beyond the actual dataset coverage.

**[RECOMMENDED]** How each is applied:

| Safeguard | Implementation |
|---|---|
| Preserve raw data | `wfp_food_prices_uga.csv` is never edited. Later it moves to `data/raw/` only with owner approval. A checksum is recorded in the data dictionary. |
| Separation of stages | Separate modules and outputs for cleaning, features, training, evaluation. Each stage reads files from the previous stage and writes to its own folder. |
| Retail vs Wholesale | `pricetype` is part of the series key. Models are trained per price type, or `pricetype` is a feature only if evaluation shows it helps. Never averaged. |
| Units | Unit is part of the series definition. **[VERIFIED]** Each food commodity has one unit (KG, or L for Milk and Oil), so no conversion is needed now. Pooling commodities in one model uses unit-free scaling (for example log price or price relative to the series history) and is evaluated per commodity. |
| Anomalies | Flag in a separate table with reason and source check. Examples already found: one Maize (white) price of 2 UGX/KG in Gulu on 2021-06-15, and 488 month-to-month changes above 2x or below 0.5x **[VERIFIED]**. Each is classified as confirmed error, plausible, or unresolved. Model runs report results with and without unresolved flags. |
| Support per series | Eligibility table (section 7), generated by code and versioned. |
| Coverage claims | Application and report text derived from the data. |

---

## 10. Out of scope for this phase

**[CONFIRMED]** Model training, dashboard or application development, AWS resource creation or cloud costs, and any change to the original dataset.

---

## 11. Open decisions

| # | Decision | Recommendation |
|---|---|---|
| 1 | Is `non-food` excluded? | Exclude. |
| 2 | Are processed foods (flours, oil) in scope? | Include until told otherwise. |
| 3 | Are `Maize` and `Maize (white)` one product? | Keep separate. |
| 4 | Meaning of "up to six months ahead" (from today or from the last observation)? | From last observation, with a stale-data warning. |
| 5 | Does the application need estimation for past months? | Forecasting only for the first release. |
| 6 | Minimum history, recency and gap thresholds for eligibility | Start at 24 observations. Confirm by experiment. |
| 7 | Final holdout length | 12 months. |
| 8 | Are the 13 refugee-settlement markets evaluated and shown with the other markets? | Include in the application, report their metrics separately. |
| 9 | Source and retrieval date of the CSV, and its licence/attribution terms | Owner to supply. The file runs to 2026-07. |
| 10 | Target users' devices and languages (for later design) | Not needed before modelling. |
