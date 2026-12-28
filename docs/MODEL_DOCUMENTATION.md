# Model documentation

All numbers below come from the executed notebooks in `notebooks/` (run on GitHub Actions, Python 3.12, pandas 3, scikit-learn current at the time). Notebook 04 holds the evaluation; this page summarises it. Only XGBoost, scikit-learn, pandas and the other libraries in `requirements.txt` are used.

## Task

Estimate the price in UGX per unit of one commodity, in one market, for Retail or Wholesale, for a chosen month. A series is one commodity + market + price type. Maize and Maize (white) are separate commodities; units (KG, L) and price types are never mixed.

## Which months can be estimated

For each target month T the model starts from the latest recorded month before T (the origin) and predicts the price `T - origin` months later. The record of month T is never read, so an estimate for a month inside the data is a model estimate and not a lookup. Target months do not need to exist in the data.

What can be estimated depends on the model and on the series' own history, not on a calendar rule (`project57.forecast.unsupported_reason`, tested):

- the series needs at least 12 records before T, and
- T may be at most 18 months after the latest earlier record, the longest horizon the model was trained on (horizons 1-6, 9, 12, 15 and 18).

Otherwise no estimate is produced and the app says why. Only horizons of 1-6, 9 and 12 months were scored on held-out data (validation and test windows are 12 months long). Other horizons (7, 8, 10, 11 and 13-18) are estimated but marked `validated = False`.

**Frequency limit.** The data has one price per month (dated the 15th). Estimates are monthly. Daily estimates are not produced: daily interpolation of monthly data has not been approved and is not implemented.

## Data used

Food commodities only (24,169 of 31,940 records). `usdprice` is not used. The target is the log change of the UGX price from the origin month, converted back to UGX. Features: commodity, market, price type; current price level; changes over 1, 3, 6 and 12 months; rolling mean and variability over 3, 6 and 12 months; records so far; calendar month of the target (sine/cosine); the same calendar month in the two latest earlier years; latitude, longitude and a refugee-settlement flag. No external data. Missing months stay missing (median imputation with a "was missing" indicator inside each pipeline, learned from training rows only).

## Candidates

**Baselines** (time-series benchmark rules, nothing is fitted except the drift): `naive_last` (the last price stays), `naive_drift` (last price grown by the average training change for that horizon), `seasonal_naive` (same calendar month in the latest earlier year, scaled to today's level), `same_month_mean` (average of that month in the two latest earlier years).

**Models** (ordinary regression on lag features, one pooled model for all series, with the horizon as an input): Linear Regression, Decision Tree, Random Forest, Gradient Boosting and XGBoost, as scikit-learn pipelines. They are not statistical time-series models (no ARIMA, ETS or similar); they forecast through lagged-price, rolling and seasonal features. All five use the same features and fixed settings defined in `src/project57/models.py`. Only Random Forest had a search (see below); the other four keep conventional settings. This gives Random Forest a small tuning advantage, not a disadvantage.

**Random Forest search.** Depth (8, 12, 16) and minimum leaf size (10, 20, 40) were compared on a time split inside the training data: fit on rows with targets up to January 2024 (91,813 rows), check on rows with targets February to July 2024 (5,895 rows). Validation and test data were not used. Depth 8 was clearly worse (MAE 508-510). All other combinations were within 1% (490.66 to 495.43). The best, depth 16 with minimum leaf 10, is at the edge of the grid and is used; the flat result means further search is unlikely to matter.

## Evaluation design

Chronological split by target month: training up to July 2024; validation origins from July 2024, targets up to July 2025; test origins from July 2025, targets up to July 2026. Features never use records after the origin (tested). The test period was used once, for the selected model only. Metrics: MAE and RMSE in UGX per unit, and R². The comparison with the best baseline uses the MAE ratio with a bootstrap interval over whole series.

## Results (validation, 16,413 rows with all baselines)

| Method | MAE | RMSE | R² | Fit time |
|---|---|---|---|---|
| Gradient Boosting | 600.91 | 1,871.13 | 0.86 | 30 s |
| Random Forest | 602.50 | 1,877.16 | 0.86 | 12 s |
| XGBoost | 606.47 | 1,863.94 | 0.86 | 1 s |
| Decision Tree | 614.65 | 1,868.49 | 0.86 | 1 s |
| naive_drift (best baseline) | 650.08 | 2,085.49 | 0.83 | |
| naive_last | 650.96 | 2,080.58 | 0.83 | |
| Linear Regression | 652.36 | 1,806.52 | 0.87 | 1 s |
| same_month_mean | 793.56 | 2,107.47 | 0.82 | |
| seasonal_naive | 866.41 | 2,180.12 | 0.81 | |

- MAE ratio against naive_drift (bootstrap interval): Gradient Boosting 0.92 (0.89-0.95), Random Forest 0.93 (0.89-0.96), XGBoost 0.93 (0.90-0.97), Decision Tree 0.95 (0.92-0.97), Linear Regression 1.00 (0.95-1.08, similar).
- Origin months (of 12) in which the model beats naive_drift: Gradient Boosting 10, Random Forest 9, Decision Tree 8, XGBoost 7, Linear Regression 5.
- By horizon: the three ensembles are better than the best baseline at 2-6 months and not shown to be better at 1, 9 and 12 months (validation has 1,016 rows at 9 months and 260 at 12). Linear Regression has the lowest MAE at 9 and 12 months but is not better than the baselines elsewhere.
- By commodity (Gradient Boosting, ratio to the best baseline, point estimates): below 1 for 9 of 13 commodities, 1.00 for Cassava (fresh), above 1 for Cassava flour (1.03), Oil (vegetable) (1.05) and Millet (1.07). Maize, Plantains and Rice have no validation rows.
- R² is between 0.81 and 0.87 for every method, so it does not separate them. Linear Regression has the lowest RMSE but no MAE gain.

**Selection.** The rule was fixed before looking at the test period: a model is eligible if the upper limit of its bootstrap MAE ratio is below 1 and it beats the best baseline in at least 9 of 12 origin months; the eligible model with the lowest MAE is selected. Random Forest (9/12) and Gradient Boosting (10/12) are eligible; XGBoost (7/12), Decision Tree (8/12) and Linear Regression (5/12) are not. **Gradient Boosting** has the lower MAE (600.91 against 602.50) and is selected. The gap is 0.3% and the bootstrap intervals overlap almost entirely, so Gradient Boosting and Random Forest are effectively tied; the rule decides, not a proven difference. An earlier run of this project, before the Random Forest search, used untuned Random Forest settings (depth 12, minimum leaf 20), scored 595.18 on validation and selected Random Forest. The searched settings were kept because they were chosen without validation data; choosing the earlier setting afterwards because it scored better on validation would be selection on the validation set.

**Test period (10,378 rows).** Gradient Boosting: MAE 699.49, RMSE 2,051.88, R² 0.88. Best baseline (naive_last): 801.63, 2,339.20, 0.85. MAE ratio 0.87 (0.83-0.91). Ahead of the best baseline at every horizon from 1 to 12 months.

**Final model.** Gradient Boosting (100 trees, depth 3, learning rate 0.08, subsample 0.7, minimum leaf 40) refitted on all 163,339 rows and saved to `models/price_model.joblib` (about 0.05 MB). Load it with `project57.models.load_model()`. The dashboard's estimate tab uses this file.

## Suspicious prices

224 food records are flagged. Review verdicts: 4 strongly suspected errors, 49 possible, 23 uncertain, 148 plausible movements (`data/processed/flagged_records_review.csv`). The Gulu Maize (white) record of UGX 2 per KG (June 2021) is among the strongly suspected. Nothing is removed from the data. Re-running every model on versions without the strongly suspected errors, and without all flagged records, changed model MAE by between -1.29% and +0.89% on the same 15,889 rows (Gradient Boosting +0.52% and +0.63%). The 1.8% of rows that touch a flagged record hold about 11% of the absolute error and 22-24% of the squared error.

## Limitations

- Monthly data only; no daily estimates.
- Horizons of 13-18 months (a month far after a series' last record) cannot be validated, and horizons of 7, 8, 10 and 11 months were not scored on their own. Such estimates are marked `validated = False`.
- Validation has few rows at 9 and 12 months, and no rows for Maize, Plantains and Rice, which have no recent records. Wholesale exists for five commodities only.
- Most series are short (many start in 2020-21), and prices are nominal UGX.
- The gain over simple baselines is modest (about 8% in MAE on validation, 13% on test) and is not shown at 9-12 months. Errors are large in absolute terms for high-priced commodities.
- One validation and one test window; results may differ in other periods.
- No external factors (weather, transport, policy) are used.
- Flagged records are reviewed with data-internal evidence only; none can be confirmed.
