"""Chronological splitting, baseline forecasts and error metrics (MAE, RMSE, R2)."""

import numpy as np
import pandas as pd
from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score

# Provisional split dates (target months). Training labels end at TRAIN_END, the validation period
# ends at VALIDATION_END, and the test period (kept for the final check) ends at TEST_END.
TRAIN_END = pd.Period("2024-07", "M")
VALIDATION_END = pd.Period("2025-07", "M")
TEST_END = pd.Period("2026-07", "M")

BASELINES = ["naive_last", "naive_drift", "seasonal_naive", "same_month_mean"]
SERIES_ID = ["market_id", "commodity_id", "pricetype"]


def chronological_split(table, train_end, evaluation_end):
    """Split the model table by time. There is no random splitting.

    train       rows whose TARGET month is at or before `train_end`
                (no training label lies after `train_end`)
    evaluation  rows whose ORIGIN is at or after `train_end` and whose target is at or before `evaluation_end`
                (the features come from months the model could really see, and its labels are never
                used for training)
    """
    train = table[table["target_month"] <= train_end]
    evaluation = table[(table["origin"] >= train_end) & (table["target_month"] <= evaluation_end)]
    return train.copy(), evaluation.copy()


def add_baseline_predictions(table, train):
    """Simple forecasting rules, in UGX per unit. Any model should have to beat these.

    naive_last       the latest price stays the same
    naive_drift      the latest price grows by the average growth seen in the TRAINING rows
                     (for the same horizon), which captures the general rise of nominal prices
    seasonal_naive   the price of the same calendar month as the target in the latest earlier year
    same_month_mean  the average of that calendar month in the two latest earlier years
    """
    table = table.copy()
    average_log_change = train.groupby("horizon")["target_log_change"].mean()
    table["pred_naive_last"] = table["price_now"]
    table["pred_naive_drift"] = table["price_now"] * np.exp(table["horizon"].map(average_log_change))
    table["pred_seasonal_naive"] = table["price_now"] * np.exp(table["same_month_last_rel"])
    table["pred_same_month_mean"] = table["price_now"] * np.exp(table["same_month_mean_rel"])
    return table


def to_ugx(price_now, predicted_log_change, limit=2.5):
    """Convert a predicted log change into a price in UGX per unit (the limit only guards against absurd outputs)."""
    return price_now * np.exp(np.clip(predicted_log_change, -limit, limit))


def error_scores(actual, predicted):
    """MAE and RMSE (in UGX per unit) and R2."""
    return {
        "MAE": mean_absolute_error(actual, predicted),
        "RMSE": float(np.sqrt(mean_squared_error(actual, predicted))),
        "R2": r2_score(actual, predicted),
    }


def scores_table(df, prediction_columns, by=None):
    """Error scores for each prediction column, optionally split by a column (such as 'horizon')."""
    groups = [("all", df)] if by is None else list(df.groupby(by))
    rows = []
    for name, part in groups:
        for column in prediction_columns:
            rows.append({"group": name, "model": column.replace("pred_", ""), "cases": len(part),
                         **error_scores(part["target_price"], part[column])})
    return pd.DataFrame(rows)


def skill_vs_best_baseline(df, model_columns, by=None, n_boot=300, seed=57):
    """MAE of each model divided by the MAE of the best baseline in the same group.

    Below 1 means the model has a smaller error than the best simple rule. The interval comes from a
    bootstrap over SERIES (whole series are resampled, because rows of one series are not independent).
    """
    rng = np.random.default_rng(seed)
    groups = [("all", df)] if by is None else list(df.groupby(by))
    rows = []
    for name, part in groups:
        baseline_mae = {b: (part["target_price"] - part[f"pred_{b}"]).abs().mean() for b in BASELINES}
        best = min(baseline_mae, key=baseline_mae.get)
        series_id = part[SERIES_ID].astype(str).agg("|".join, axis=1)
        for column in model_columns:
            errors = pd.DataFrame({
                "series": series_id,
                "model": (part["target_price"] - part[column]).abs(),
                "baseline": (part["target_price"] - part[f"pred_{best}"]).abs(),
            }).groupby("series").sum()
            picks = rng.integers(0, len(errors), size=(n_boot, len(errors)))
            ratios = errors["model"].to_numpy()[picks].sum(axis=1) / errors["baseline"].to_numpy()[picks].sum(axis=1)
            low, high = np.percentile(ratios, [2.5, 97.5])
            ratio = errors["model"].sum() / errors["baseline"].sum()
            rows.append({
                "group": name, "model": column.replace("pred_", ""), "cases": len(part), "series": len(errors),
                "best_baseline": best, "mae_ratio": ratio, "ci_low": low, "ci_high": high,
                "verdict": "better" if high < 1 else "worse" if low > 1 else "similar",
            })
    return pd.DataFrame(rows)
