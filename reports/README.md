# Reports

Written by the notebooks (regenerate by executing them in order):

| File | Written by | Content |
|---|---|---|
| `flagged_records_review.csv` | notebook 02 | Every flagged price with its evidence (neighbouring prices, ratio to neighbours, comparison with other markets) and verdict. Original prices are not changed |
| `validation_predictions.csv.gz` | notebook 03 | One row per validation case with the actual price, baseline predictions and the six models' predictions (UGX per unit) |
| `model_settings.json` | notebook 03 | Settings used for each model and fit times |
| `sensitivity_predictions.csv.gz` | notebook 03 | The same predictions for the three data versions (original, controlled, all flagged removed), with a flag for rows that use a flagged record |

Tables and charts are in the executed notebooks themselves.
