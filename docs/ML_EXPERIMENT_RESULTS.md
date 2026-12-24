# Machine-learning experiment: results and recommendation (validation period)

Summary of notebooks 04 and 05. Details, tables and charts are in `notebooks/05_model_evaluation_and_comparison.ipynb`; every number can be regenerated from `reports/ml/validation_predictions.csv.gz`.

**Status:** first model comparison on the validation period (targets 2024-08 to 2025-07, leads 1 to 24 months, 78,071 cases in 328 series). The test period has not been used. **No final model is selected.** Split dates are provisional.

## Protocol
- Monthly series per (market, commodity, price type); food scope; `Maize` and `Maize (white)` and Retail and Wholesale kept separate; original units.
- 54 leak-free features from records at or before the origin (calendar, recent history, rolling windows, trend, same-month history, seasonal profile, density, identity); `usdprice` never used.
- Target: log change from the latest record. Models are refitted at cutoffs 2022-07, 2023-07 and 2024-07; each validation case is predicted by the latest model fitted at or before its origin. 60,000 sampled training cases per fit.
- Candidates: linear regression, ridge, lasso, decision tree, random forest, extra trees, histogram gradient boosting, against `naive_last`, `seasonal_naive` and `same_month_mean`. Models are from-scratch implementations (no scientific packages could be installed); trees are untuned.
- Skill = MAE divided by the MAE of the best baseline in the same group, with a bootstrap over series.

## Results

| Model | MAE (UGX/unit) | RMSE | R² | MAE vs best baseline (95% interval) |
|---|---|---|---|---|
| extra_trees | 775 | 1,838 | 0.863 | 0.980 (0.949 to 1.022) |
| gradient_boosting | 781 | 1,852 | 0.861 | 0.987 (0.956 to 1.033) |
| random_forest | 789 | 1,833 | 0.864 | 0.997 (0.958 to 1.043) |
| ridge | 796 | 1,843 | 0.862 | 1.007 (0.957 to 1.071) |
| lasso | 799 | 1,854 | 0.861 | 1.010 (0.948 to 1.077) |
| linear_regression | 810 | 1,863 | 0.859 | 1.024 (0.949 to 1.099) |
| decision_tree | 833 | 1,916 | 0.851 | 1.053 (1.012 to 1.106) |
| naive_last (baseline) | 791 | 1,994 | 0.84 | n/a |
| same_month_mean (baseline) | 826 | 2,091 | 0.82 | n/a |

- **Overall:** no model is clearly better than the best baseline; only the decision tree is clearly worse.
- **Horizon:** tree ensembles beat the best baseline at leads 1 to 12 (extra trees 0.92, 0.92, 0.94 in the buckets 1-3, 4-6, 7-12), with the advantage gone by about lead 11 to 12. At 13 to 24 months no model beats `same_month_mean`. Ridge and lasso are 18 to 19% worse than `naive_last` at 1 to 3 months.
- **Commodities:** better than baselines for `Fish (dry)` and `Millet flour` (and `Beans`, `Leafy vegetables` with gradient boosting); similar for `Milk`, `Cassava flour`, `Millet`, `Sorghum`; **worse for `Maize (white)`, `Maize flour`, `Oil (vegetable)`, `Salt` and `Cassava (fresh)`**, mostly at longer leads.
- **Markets and density:** per-market intervals are wide (35 of 40 markets `similar`, 5 worse, none individually better). Refugee-settlement markets as a group show a gain (extra trees 0.94); other markets do not. More history does not give a significant advantage.
- **Evidence gaps:** all validation cases are Retail. 32 of 360 series (all Wholesale series, `Maize`, `Plantains`, `Rice`, several short series) have no validation cases.
- **Features (ablation, one seed):** seasonal features help modestly (removing them raises MAE by 1.4% to 4%); a time index is harmful (up to +37%); the level target is worse than the log change; recent-history and identity features did not help.

## Recommendation for the next stage
1. Do not select a final model yet. Keep `extra_trees`, `gradient_boosting` and `ridge` as candidates with the baselines `naive_last` and `same_month_mean`; drop `decision_tree` and `linear_regression`.
2. Select **per commodity and lead bucket**, using a learned model only where it beats the best baseline with confidence on more than one period; otherwise use the baseline and say so. Evaluate a blend of a tree model with `naive_last`.
3. Add earlier validation years (with refits) and several seeds before touching the test period.
4. Investigate the staple failures (`Maize (white)`, `Maize flour`, `Oil`): per-commodity models, the 2022 spike, with and without flagged records, alternative targets.
5. Tune trees on chronological inner validation, test dropping identity features for linear models, and repeat with scikit-learn when it can be installed.
6. Derive and check prediction intervals from out-of-sample errors.
7. The daily estimation layer stays separate and awaits owner approval.

## Limits of this evidence
One validation year and one seed; untuned trees; penalties chosen on a noisy six-month window; from-scratch model implementations not compared with scikit-learn; no Wholesale or stale-series evidence; nominal prices with a 2022 level shift; leads 6 to 12 (the ones the six-months-from-today requirement needs for a late-2026 request) show a real but small gain (about 5 to 8%) over the baselines.
