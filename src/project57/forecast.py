"""Monthly price estimates from the saved model.

For each target month T the model starts from the latest recorded month BEFORE T (the "origin") and
predicts the price `T - origin` months later. The record of month T itself is never used, so an estimate
for a month inside the data is a real model estimate, not a copy of the CSV. Target months do not need to
exist in the data.

What can be estimated is set by the model and by the series' own history, not by a calendar rule:
  * the series needs at least MIN_RECORDS (12) records before T, and
  * T may be at most max(HORIZONS) (18) months after the latest earlier record, the longest horizon the
    model was trained on. Only the horizons in VALIDATED_HORIZONS were scored on held-out data; every other
    horizon is marked `validated = False`.

Estimates are monthly: the data has one price per month (always dated the 15th), so no daily prices are produced.
"""

import numpy as np
import pandas as pd

from .data import SERIES_KEY
from .evaluation import to_ugx
from .features import HORIZONS, MIN_RECORDS, VALIDATED_HORIZONS, features_for_one_series, monthly_grid
from .models import FEATURE_COLUMNS


def unsupported_reason(recorded_months, target):
    """Why month `target` cannot be estimated for a series, or None if it can.

    `recorded_months` are the months with a record in that series (Periods)."""
    target = pd.Period(target, "M")
    earlier = recorded_months[recorded_months < target]
    if len(earlier) < MIN_RECORDS:
        return (f"There is not enough history to estimate {target}: the model needs at least {MIN_RECORDS} recorded months "
                f"before it, and this series has {len(earlier)}.")
    latest = earlier.max()
    if (target - latest).n > max(HORIZONS):
        return (f"The latest record of this series before {target} is {latest}, more than {max(HORIZONS)} months earlier. "
                "The model does not estimate that far ahead of the last record.")
    return None


def estimate_prices(food, pipeline, first_target, last_target=None, series=None):
    """Estimate the price of each series for every month from `first_target` to `last_target` (default: one month).

    food      the food table (load_food_data); only recorded prices are used
    pipeline  a fitted pipeline from models.py (it predicts the log change from the origin price)
    series    optional table with market_id, commodity_id, pricetype columns to limit the series

    Returns one row per series and supported target month. Unsupported months are left out
    (see unsupported_reason). `validated` is True when the horizon is one of those scored on held-out data
    (1-6, 9 and 12 months). Other horizons (7, 8, 10, 11 and 13-18) were not scored directly.
    """
    first = pd.Period(first_target, "M")
    targets = pd.period_range(first, first if last_target is None else pd.Period(last_target, "M"), freq="M")
    if series is not None:
        food = food.merge(series[SERIES_KEY].drop_duplicates(), on=SERIES_KEY)

    rows = []
    for key, records in food.groupby(SERIES_KEY):
        info = records.iloc[0]
        price = monthly_grid(records)
        recorded = price.dropna().index
        for target in targets:
            if unsupported_reason(recorded, target):
                continue
            origin = recorded[recorded < target].max()
            horizon = (target - origin).n
            row = features_for_one_series(price[:origin], horizon).loc[[origin]].copy()
            angle = 2 * np.pi * target.month / 12
            row["month_sin"], row["month_cos"] = np.sin(angle), np.cos(angle)
            for column in ["commodity", "market", "unit", "latitude", "longitude"]:
                row[column] = info[column]
            row["pricetype"] = key[2]
            row["is_refugee_settlement"] = int(info["is_refugee_settlement"])
            row["target_month"] = target
            row["origin_month"] = origin
            rows.append(row.reset_index(drop=True))
    if not rows:
        return pd.DataFrame()

    table = pd.concat(rows, ignore_index=True)
    table["estimate_ugx"] = to_ugx(table["price_now"], pipeline.predict(table[FEATURE_COLUMNS]))
    table["validated"] = table["horizon"].isin(VALIDATED_HORIZONS)
    columns = ["market", "commodity", "pricetype", "unit", "target_month", "origin_month", "horizon", "estimate_ugx", "validated"]
    return table[columns].sort_values(["market", "commodity", "pricetype", "target_month"]).reset_index(drop=True)
