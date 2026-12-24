# Data anomaly investigation and model selection: results and recommendation (validation period)

Summary of notebooks 02 to 04 (`notebooks/`). The notebooks hold the tables and charts; their outputs were produced by executing them on GitHub Actions (`.github/workflows/ci.yml`) with pandas, scikit-learn, matplotlib and seaborn, and are stored in the notebook files. `reports/` holds the validation predictions, the settings used, the sensitivity-run predictions and the review table of flagged records.

**Status:** validation period only (targets 2024-08 to 2025-07; 8,997 comparable rows, 323 series, 13 commodities, 41 markets, horizons 1, 3, 6, 9 and 12 months). The test period has not been used. **No final model is selected.** Split dates are provisional.

## 1. Suspicious records

224 food records were flagged (a price more than doubling or halving against the previous month, or more than five times above or below the median of its series). Each was reviewed with evidence from its own series (neighbouring months, whether the change persists) and from other markets in the same month (notebook 02, `src/project57/anomalies.py`, `reports/flagged_records_review.csv`).

| Verdict | Records |
|---|---|
| strongly suspected error | 4 |
| possible error (cross-check missing or inconclusive) | 49 |
| uncertain | 23 |
| plausible movement (the price stayed at its new level, or other markets moved the same way) | 148 |
| confirmed | 0 (the original WFP reports are not available) |

- **The 2 UGX/kg record** (`Maize (white)`, Gulu, June 2021) is a **strongly suspected error**: the series is about 1,160 UGX/kg in the surrounding months (1,222 before, 1,086 after), the other 23 markets in that month ranged from 600 to 1,319, and the next lowest Gulu price ever is 530. It cannot be confirmed without the source and the original value is kept.
- Other strongly suspected errors: `Cassava (fresh)` Palabek 2022-12 (100 against about 910), `Milk (fresh)` Imvepi 2024-01 (7,700 UGX/L against about 1,400), `Leafy vegetables` Palorinya 2026-05 (26,111 against about 1,960).
- The 49 possible errors are mostly leafy vegetables (20) and fresh cassava (14) in refugee-settlement markets, which are genuinely volatile; they are not treated as errors.
- **Handling:** nothing is deleted, replaced or corrected; the original CSV is unchanged. Records are left out only in memory, in sensitivity runs.

## 2. Sensitivity of model performance to the suspicious records

The six models, the same settings and the same chronological split were run on three versions of the data: **original**, **controlled** (4 strongly suspected errors removed) and **all flagged removed** (224 records). A removed record becomes a missing month; nothing is filled in.

- **Through training and features: not material.** On the 8,715 validation rows that are identical in all versions and do not use a flagged record, the 4-record removal changes MAE by -1.4% to +0.8% and RMSE by -0.7% to +1.2%; removing all 224 changes MAE by -1.9% to +1.7% and RMSE by -1.2% to +1.6% (baselines included). The random forest is first in all three versions; ridge and gradient boosting stay in the top four.
- **Through evaluation: material for RMSE and R².** 160 of the 8,997 rows (1.8%) use a flagged record as current price or target. Their MAE is 3,300 to 4,200 UGX against 540 to 600 for the other rows, and they supply 9% to 12% of the absolute error and 19% to 25% of the squared error. Leaving them out of the evaluation lowers every model's and baseline's MAE and RMSE by about 10% (random forest MAE 592 to 536) without changing the first three places. The flagged rows are largely real volatility, so the main comparison keeps them.

## 3. Models compared and why

| Model | Reason for inclusion | Tuned setting (chosen inside the training data) |
|---|---|---|
| Linear Regression | plainest model; what a straight-line relationship achieves | none |
| Ridge | the same with shrinkage against unstable coefficients | penalty 1,000,000 |
| Decision Tree | simplest non-linear model; easy to explain | depth 3 |
| Random Forest | averaged trees; robust default | depth 10 |
| Gradient Boosting | classic boosting | depth 7 |
| HistGradientBoosting | modern, fast boosting; is the classic version's extra cost worth it? | 31 leaves |
| Baselines | `naive_last`, `naive_drift` (average training growth), `seasonal_naive`, `same_month_mean` | n/a |

`ExtraTreesRegressor`, tested in an earlier version, matched the random forest (MAE 595 against 594) and was dropped as redundant. Settings are defaults plus one tuned setting per model, chosen on a chronological split inside the training rows without using the validation period.

## 4. Comparison results

| Model | MAE (UGX/unit) | RMSE | R² | MAE vs best baseline (95% interval) | Months better (of 12) |
|---|---|---|---|---|---|
| random_forest | 592 | 1,841 | 0.864 | 0.924 (0.900 to 0.951) | 10 |
| gradient_boosting | 610 | 1,866 | 0.860 | 0.951 (0.916 to 0.990) | 8 |
| ridge | 619 | 1,977 | 0.843 | 0.966 (0.959 to 0.973) | 12 |
| decision_tree | 621 | 1,929 | 0.850 | 0.969 (0.951 to 0.991) | 8 |
| hist_gradient_boosting | 629 | 1,891 | 0.856 | 0.982 (0.942 to 1.034) | 6 |
| linear_regression | 649 | 1,801 | 0.870 | 1.013 (0.958 to 1.082) | 4 |
| naive_drift (best baseline) | 641 | 2,071 | 0.828 | n/a | n/a |
| naive_last | 642 | 2,065 | 0.829 | n/a | n/a |
| same_month_mean / seasonal_naive | 799 / 871 | 2,117 / 2,192 | 0.820 / 0.807 | n/a | n/a |

- **R² and RMSE would pick the wrong model:** linear regression has the highest R² and lowest RMSE but its MAE is above the baselines.
- **Horizon:** the random forest beats the best baseline at 1, 3 and 6 months (ratios 0.93, 0.91, 0.95) but not at 9 and 12 months (1.01, 1.05); ridge helps up to 6 months and is worse at 9 and 12 (1.06, 1.16); gradient boosting is clearly better only at 3 months; histogram boosting is not clearly better at any horizon.
- **Commodities:** against the best baseline for each commodity and horizon range (39 groups), clearly better / worse: ridge 13 / 5, random forest 9 / 6, decision tree 7 / 11, gradient boosting 6 / 9, linear regression 6 / 9, histogram boosting 3 / 16. For `Maize (white)` every model's error is above the best baseline's at 4 to 12 months (ratios 1.22 to 1.72).
- **Markets:** all models do better in refugee-settlement markets (forest 0.89); in other markets only ridge is clearly better (0.99).
- **Evidence gaps:** all validation rows are Retail; 37 of 360 series (all Wholesale series, `Maize`, `Rice`, `Plantains`, several short series) have no validation rows.

## 5. Recommendation
1. **Random forest** is the recommended primary model for horizons up to about 6 months: lowest MAE, consistent over time, first under every treatment of the flagged records. **Ridge** is the recommended simple, stable companion. Gradient boosting is an acceptable alternative, not an improvement.
2. Not recommended: linear regression (misleading R² and RMSE), histogram gradient boosting and the single decision tree (explanation only).
3. For horizons of 9 to 12 months, for `Maize (white)` beyond 3 months, and for series without validation evidence, use the baselines and label the estimate.
4. Keep flagged records in the data as unverified; report MAE with RMSE; ask the data owner to check the four strongly suspected records against the WFP source.
5. Before a final choice: more validation years, one check on the test period, prediction intervals, and a rule that chooses between model and baseline by commodity and horizon. The daily estimation method remains unimplemented and awaits the project owner's approval.

## Limits of this evidence
One validation year and one split; horizons 9 and 12 have few rows (1,039 and 260 validation rows); the bootstrap intervals ignore shocks shared by all series in a month (the monthly counts are the safer check); the horizons that the six-months-from-today requirement needs (about 6 to 12 months, because the data end months before today) are where no model has reliable evidence; nominal prices with a 2022 level shift; the review verdicts are judgements from the data, not confirmations.
