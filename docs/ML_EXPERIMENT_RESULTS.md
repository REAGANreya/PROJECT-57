# Machine-learning experiment: results and recommendation (validation period)

Summary of notebooks 03 and 04 (`notebooks/`). The notebooks hold the tables and charts; their outputs were produced by executing them on GitHub Actions (`.github/workflows/ci.yml`) with pandas, scikit-learn, matplotlib and seaborn, and are stored in the notebook files. `reports/validation_predictions.csv.gz` contains every validation prediction.

**Status:** first model comparison, validation period only (targets 2024-08 to 2025-07; 8,997 comparable rows, 323 series, 13 commodities, 41 markets, horizons 1, 3, 6, 9 and 12 months). The test period has not been used. **No final model is selected.** Split dates are provisional.

*History.* An earlier version of this project used from-scratch implementations of the models (repository state `98d5017`). They were replaced by scikit-learn. The earlier experiment reached a broadly similar conclusion (small gains at short horizons, no gain at long horizons, staples such as `Maize (white)` and `Maize flour` worse than simple rules at longer horizons), but its numbers are not reproducible with the current code and are not used here.

## Setup
- Food scope; `Maize` and `Maize (white)` and Retail and Wholesale separate; original units; target = price in UGX per unit (models learn the log change from the current price, converted back to UGX; all errors are in UGX).
- One row per series, origin month and horizon; features only from the origin month and earlier (checked by a leakage test): recent changes, rolling averages, the same month in earlier years, calendar position, horizon, commodity, market, price type, location. `usdprice` is not used.
- Chronological split: training rows have targets up to 2024-07; validation rows have origins from 2024-07 and targets up to 2025-07. Preprocessing is fitted inside scikit-learn pipelines on training rows only.
- Models: Ridge, RandomForestRegressor, ExtraTreesRegressor, HistGradientBoostingRegressor (default-style settings, not tuned except the ridge penalty, chosen on a chronological split inside the training data). Baselines: `naive_last`, `naive_drift` (average training growth), `seasonal_naive`, `same_month_mean`.

## Results

| Model | MAE (UGX/unit) | RMSE | R² | MAE vs best baseline (95% interval) | Months better than the best baseline |
|---|---|---|---|---|---|
| random_forest | 594 | 1,849 | 0.863 | 0.927 (0.896 to 0.961) | 10 of 12 |
| extra_trees | 595 | 1,863 | 0.860 | 0.928 (0.896 to 0.957) | 10 of 12 |
| ridge | 619 | 1,977 | 0.843 | 0.966 (0.959 to 0.973) | 12 of 12 |
| hist_gradient_boosting | 629 | 1,909 | 0.853 | 0.982 (0.936 to 1.029) | 6 of 12 |
| naive_drift (baseline) | 641 | 2,071 | 0.828 | n/a | n/a |
| naive_last (baseline) | 642 | 2,065 | 0.829 | n/a | n/a |
| same_month_mean (baseline) | 799 | 2,117 | 0.820 | n/a | n/a |
| seasonal_naive (baseline) | 871 | 2,192 | 0.807 | n/a | n/a |

The intervals resample series and ignore shocks shared by all series in a month, so they are too narrow; the count of months is a safer check.

- **Horizon:** the forests beat the best baseline at 1, 3 and 6 months (ratios 0.91 to 0.95) but not at 9 and 12 months (1.01 to 1.08). Ridge helps up to 6 months and is worse at 9 and 12. Histogram gradient boosting is not clearly better at any horizon.
- **Commodities:** better than baselines for beans, dried fish, leafy vegetables, milk and maize flour; similar for cassava, millet flour, oil, sorghum; worse for millet. Against the best baseline for each horizon range, the random forest is clearly worse for `Maize (white)` at 4 to 12 months (1.28 and 1.43) and for `Maize flour` at 7 to 12 months (1.15).
- **Markets:** the gain is concentrated in refugee-settlement markets (ratios 0.89 to 0.96); other markets show no clear gain for the forests.
- **Evidence gaps:** all validation rows are Retail; 37 of 360 series (all Wholesale series, `Maize`, `Rice`, `Plantains`, several short series) have no validation rows.

## Recommendation for the next stage
1. Do not select a final model yet. Keep random forest, extra trees and ridge as candidates (boosting after tuning) with the baselines.
2. Select by commodity and horizon, using a model only where it beats the best baseline for that horizon range.
3. Add more validation years before touching the test period; a single year is too little evidence.
4. Tune the tree models and ridge with chronological validation inside the training data; add prediction intervals.
5. Treat Wholesale series, `Maize`, `Rice`, `Plantains` and series without validation rows as unsupported until evaluated.
6. The daily estimation method remains unimplemented and awaits the project owner's approval.

## Limits of this evidence
One validation year and one split; settings not tuned; horizons 9 and 12 have few rows (1,039 and 260 validation rows); the horizons the six-month requirement needs (about 6 to 12 months, because the data end months before today) are where models show no reliable advantage; nominal prices with a 2022 level shift.
