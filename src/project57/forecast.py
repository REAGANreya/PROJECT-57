"""Price estimates and forecasts for a request date.

Rule: a request made in month M can ask for prices up to six months after M (M + 6), counted from the
request date, not from the target date and not from the end of the data. A request in February 2027
covers up to August 2027; a request in March 2027 covers up to September 2027.

The future months do not need to exist in the training data. For every target month T the model starts
from the latest recorded month BEFORE T (the "origin") and predicts the price `T - origin` months later.
The record of month T itself is never used, so estimates for months inside the data are real model
estimates, not copies of the CSV. Estimates are monthly: the data has one price per month (always dated
the 15th), so no daily prices are produced.
"""

import numpy as np
import pandas as pd

from .data import SERIES_KEY
from .evaluation import to_ugx
from .features import HORIZONS, MAX_VALIDATED_HORIZON, MIN_RECORDS, features_for_one_series, monthly_grid
from .models import FEATURE_COLUMNS

MONTHS_AHEAD = 6


def last_supported_month(request_date):
    """The last month that can be requested: the request month plus six months."""
    return pd.Period(pd.Timestamp(request_date), "M") + MONTHS_AHEAD


def estimate_prices(food, pipeline, request_date, first_target=None, series=None):
    """Estimate the price of every series for every month from `first_target` to the last supported month.

    food          the food table (load_food_data); only the recorded prices are used
    pipeline      a fitted pipeline from models.py (it predicts the log change from the origin price)
    request_date  the day the request is made; sets the last supported month (request month + 6)
    first_target  first month to estimate (default: the request month)
    series        optional table with market_id, commodity_id, pricetype columns to limit the series

    Returns one row per series and target month: kind is "estimate" when the target month is not after the
    request month, otherwise "forecast". Months that cannot be estimated (fewer than 12 records before the
    origin, or a gap longer than the longest trained horizon) are left out. `validated` is True when the
    horizon is within the 12 months that were checked on held-out data.
    """
    request_month = pd.Period(pd.Timestamp(request_date), "M")
    last_month = last_supported_month(request_date)
    first_month = request_month if first_target is None else pd.Period(first_target, "M")
    targets = pd.period_range(first_month, last_month, freq="M")

    if series is not None:
        food = food.merge(series[SERIES_KEY].drop_duplicates(), on=SERIES_KEY)

    rows = []
    for key, records in food.groupby(SERIES_KEY):
        info = records.iloc[0]
        price = monthly_grid(records)
        recorded = price.dropna().index
        for target in targets:
            earlier = recorded[recorded < target]
            if len(earlier) < MIN_RECORDS:
                continue
            origin = earlier[-1]
            horizon = (target - origin).n
            if horizon > max(HORIZONS):
                continue
            row = features_for_one_series(price[:origin], horizon).loc[[origin]].copy()
            angle = 2 * np.pi * target.month / 12
            row["month_sin"], row["month_cos"] = np.sin(angle), np.cos(angle)
            for column in ["commodity", "market", "unit", "latitude", "longitude"]:
                row[column] = info[column]
            row["pricetype"] = key[2]
            row["is_refugee_settlement"] = int(info["is_refugee_settlement"])
            row["market_id"], row["commodity_id"] = key[0], key[1]
            row["target_month"] = target
            row["origin_month"] = origin
            rows.append(row.reset_index(drop=True))
    if not rows:
        return pd.DataFrame()

    table = pd.concat(rows, ignore_index=True)
    table["estimate_ugx"] = to_ugx(table["price_now"], pipeline.predict(table[FEATURE_COLUMNS]))
    table["kind"] = np.where(table["target_month"] <= request_month, "estimate", "forecast")
    table["validated"] = table["horizon"] <= MAX_VALIDATED_HORIZON
    columns = ["market", "commodity", "pricetype", "unit", "target_month", "kind", "origin_month", "horizon",
               "estimate_ugx", "validated"]
    return table[columns].sort_values(["market", "commodity", "pricetype", "target_month"]).reset_index(drop=True)
