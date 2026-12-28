# Model documentation

All numbers below come from the executed notebooks in `notebooks/` (run on GitHub Actions, Python 3.12, pandas 3, scikit-learn current at the time). Notebook 04 holds the evaluation; this page summarises it.

## Task

Estimate the price in UGX per unit of one commodity, in one market, for Retail or Wholesale, for a chosen month. A series is one commodity + market + price type. Maize and Maize (white) are separate commodities; units (KG, L) and price types are never mixed.

## Request-date rule

A request made in month M can ask for target months up to **M + 6**, counted from the request date. A request in February 2027 covers up to August 2027; March 2027 covers up to September 2027 (`project57.forecast.last_supported_month`, tested). Target months do not need to exist in the data.

For each target month T the model starts from the latest recorded month before T (the origin) and predicts the price `T - origin` months later. The record of month T is never read, so an estimate for a month inside the data is a model estimate and not a lookup. Horizons are trained at 1, 2, 3, 4, 5, 6, 9, 12, 15 and 18 months, because the data ends months before a request date. A target more than 18 months after a series' last record gets no estimate.

**Frequency limit.** The data has one price per month (dated the 15th). Estimates are monthly. Daily estimates are not produced: daily interpolation of monthly data has not been approved and is not implemented.

## Data used

Food commodities only (24,169 of 31,940 records). `usdprice` is not used. The target is the log change of the UGX price from the origin month, converted back to UGX. Features: commodity, market, price type; current price level; changes over 1, 3, 6 and 12 months; rolling mean and variability over 3, 6 and 12 months; records so far; calendar month of the target (sine/cosine); the same calendar month in the two latest earlier years; latitude, longitude and a refugee-settlement flag. No external data. Missing months stay missing (median imputation with a "was missing" indicator inside each pipeline, learned from training rows only).

## Candidates

Baselines: `naive_last`, `naive_drift`, `seasonal_naive`, `same_month_mean`. Models: Linear Regression, Ridge, Decision Tree, Random Forest, Gradient Boosting (scikit-learn pipelines). One setting per model was tuned on a time split inside the training data (Ridge alpha, tree depths). Gradient Boosting's best depth (10) is at the edge of the grid tried. Earlier experiments also tried Histogram Gradient Boosting and Extra Trees; they were dropped because they did not beat Gradient Boosting and Random Forest respectively, and are in the git history of `audit/initial-technical-audit`.

## Evaluation design

Chronological split by target month: training up to July 2024; validation origins from July 2024, targets up to July 2025; test origins from July 2025, targets up to July 2026. Features never use records after the origin (tested). Settings were chosen without validation data. The test period was used once, for the selected model only. Metrics: MAE and RMSE in UGX per unit, and R². The comparison with the best baseline uses the MAE ratio with a bootstrap interval over whole series.

## Results (validation, 16,413 rows with all baselines)

| Method | MAE | RMSE | R² |
|---|---|---|---|
| Random Forest | 599.95 | 1,865.78 | 0.86 |
| Ridge | 612.24 | 1,940.15 | 0.85 |
| Decision Tree | 616.55 | 1,881.19 | 0.86 |
| Gradient Boosting | 622.51 | 1,886.48 | 0.86 |
| naive_drift (best baseline) | 650.08 | 2,085.49 | 0.83 |
| naive_last | 650.96 | 2,080.58 | 0.83 |
| Linear Regression | 652.36 | 1,806.52 | 0.87 |
| same_month_mean | 793.56 | 2,107.47 | 0.82 |
| seasonal_naive | 866.41 | 2,180.12 | 0.81 |

- MAE ratio against naive_drift: Random Forest 0.92 (0.89-0.96), Ridge 0.94 (0.93-0.95), Decision Tree 0.95 (0.93-0.97), Gradient Boosting 0.96 (0.91-1.02), Linear Regression 1.00 (0.95-1.08).
- By horizon: Random Forest and Ridge are better than the best baseline at 2-6 months; at 9 and 12 months the advantage is not shown (few validation rows: 1,016 and 260).
- By commodity: Random Forest has a lower MAE than the best baseline for 10 of 13 commodities with validation rows; not for Cassava (fresh), Millet and Oil (vegetable). Maize, Plantains and Rice have no validation rows.
- R² is similar for all methods (0.81 to 0.87), so MAE and the baseline comparison carry the conclusion.

**Selection.** Rule fixed beforehand: bootstrap upper limit below 1 and better than the best baseline in at least 9 of 12 origin months; lowest MAE among eligible models. Ridge (12/12 months) and Random Forest (9/12) are eligible; **Random Forest** is selected. The margin between the two is small. Random Forest was not assumed to win.

**Test period (10,378 rows).** Random Forest: MAE 691.75, RMSE 2,032.10, R² 0.88. Best baseline (naive_last): 801.63, 2,339.20, 0.85. MAE ratio 0.86 (0.82-0.90).

**Final model.** Random Forest (100 trees, depth 14, min leaf 20) refitted on all 163,339 rows and saved to `models/price_model.joblib` (7.2 MB) with `models/model_card.json`. Load it with `project57.models.load_model()`.

## Suspicious prices

224 food records are flagged. Review verdicts: 4 strongly suspected errors, 49 possible, 23 uncertain, 148 plausible movements (`data/processed/flagged_records_review.csv`). The Gulu Maize (white) record of UGX 2 per KG (June 2021) is among the strongly suspected. Nothing is removed from the data. Re-running every model on versions without the strongly suspected errors, and without all flagged records, changed Random Forest MAE by -0.48% and -0.60% (other models between -1.15% and +2.44%) on the same 15,889 rows. The 1.8% of rows that touch a flagged record hold about 11% of the absolute error and 22-24% of the squared error.

## Limitations

- Monthly data only; no daily estimates.
- Horizons of 13-18 months (needed when a request is made long after a series' last record) cannot be validated: the validation and test windows are 12 months long. Such estimates are marked `validated = False`.
- Validation has few rows at 9 and 12 months, and no rows for Maize, Plantains and Rice, which have no recent records. Wholesale exists for five commodities only.
- Most series are short (many start in 2020-21), and prices are nominal UGX.
- The gain over simple baselines is modest (about 8% in MAE on validation, 14% on test) and is not shown at 9-12 months. Errors are large in absolute terms for high-priced commodities.
- One validation and one test window; results may differ in other periods.
- No external factors (weather, transport, policy) are used.
- Flagged records are reviewed with data-internal evidence only; none can be confirmed.
