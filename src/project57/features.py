"""Turn monthly price series into a table for machine learning.

Each row of the table is one forecasting question:
    "It is month `origin`. What will the price of this series be `horizon` months later?"

Every feature is computed from prices recorded in `origin` or earlier (or from the calendar), so no
future information enters the table. Months without a record stay missing (NaN): no price is invented.
"""

import numpy as np
import pandas as pd

from .data import SERIES_KEY

# Months ahead. The data of a series often ends months before the month to estimate, so horizons run from
# 1 to 18 months after the latest record. 12 months is the longest horizon that can be validated.
HORIZONS = [1, 2, 3, 4, 5, 6, 9, 12, 15, 18]
MAX_VALIDATED_HORIZON = 12
VALIDATED_HORIZONS = [h for h in HORIZONS if h <= MAX_VALIDATED_HORIZON]   # the horizons that were scored on held-out data
CHANGE_LAGS = [1, 3, 6, 12]   # compare today's price with the price this many months ago
ROLL_WINDOWS = [3, 6, 12]     # averages over the last 3, 6 and 12 months
MIN_RECORDS = 12              # a series needs at least 12 records before it is used as an origin

NUMERIC_FEATURES = (
    ["horizon", "log_price_now", "records_so_far", "months_since_first", "month_sin", "month_cos"]
    + [f"change_{k}m" for k in CHANGE_LAGS]
    + [f"roll_mean_{w}m_rel" for w in ROLL_WINDOWS]
    + [f"roll_std_{w}m" for w in ROLL_WINDOWS]
    + ["same_month_last_rel", "same_month_prev_rel", "same_month_mean_rel", "latitude", "longitude", "is_refugee_settlement"]
)
CATEGORICAL_FEATURES = ["commodity", "market", "pricetype"]


def monthly_grid(series_rows):
    """Prices of one series on a complete monthly calendar. Months without a record are NaN."""
    prices = series_rows.set_index("month")["price"]
    return prices.reindex(pd.period_range(prices.index.min(), prices.index.max(), freq="M"))


def features_for_one_series(price, horizon):
    """Features and target for one series and one horizon.

    `price` is the series on a complete monthly grid (see monthly_grid). Row t describes origin month t.
    shift(k) moves values k months forward in time, so shift(k) at month t is the value at month t-k:
    it only looks at the past.
    """
    log_price = np.log(price)
    out = pd.DataFrame(index=price.index)
    out["horizon"] = horizon
    out["price_now"] = price
    out["log_price_now"] = log_price
    out["records_so_far"] = price.notna().cumsum()
    out["months_since_first"] = np.arange(len(price))

    # Recent changes: log(price now) - log(price k months ago)
    for k in CHANGE_LAGS:
        out[f"change_{k}m"] = log_price - log_price.shift(k)

    # Rolling averages over the last w months (including this month), relative to the current price
    for w in ROLL_WINDOWS:
        window = log_price.rolling(w, min_periods=1)
        out[f"roll_mean_{w}m_rel"] = window.mean() - log_price
        out[f"roll_std_{w}m"] = log_price.rolling(w, min_periods=2).std()

    # The same calendar month as the target in the two most recent earlier years. The target is `horizon`
    # months after the origin; going back 12 * years_back months from it lands `12 * years_back - horizon`
    # months before the origin, so it is always in the past (years_back = ceil(horizon / 12)).
    years_back = -(-horizon // 12)
    same_month_last = log_price.shift(12 * years_back - horizon)
    same_month_prev = log_price.shift(12 * (years_back + 1) - horizon)
    out["same_month_last_rel"] = same_month_last - log_price
    out["same_month_prev_rel"] = same_month_prev - log_price
    out["same_month_mean_rel"] = pd.concat([same_month_last, same_month_prev], axis=1).mean(axis=1) - log_price

    # Target: the price `horizon` months later. shift(-h) looks forward and is used ONLY for the target.
    out["target_price"] = price.shift(-horizon)
    out["target_log_change"] = np.log(out["target_price"]) - log_price
    out["target_month"] = out.index + horizon
    return out


def build_model_table(food, horizons=HORIZONS):
    """One row per (series, origin month, horizon) with features and the target.

    Series are never mixed: the features of each series are computed from that series alone.
    """
    pieces = []
    for key, rows in food.groupby(SERIES_KEY):
        first = rows.iloc[0]
        price = monthly_grid(rows)
        for horizon in horizons:
            table = features_for_one_series(price, horizon)
            usable = table["price_now"].notna() & table["target_price"].notna() & (table["records_so_far"] >= MIN_RECORDS)
            table = table[usable].copy()
            table.index.name = "origin"
            table = table.reset_index()
            table["market_id"], table["commodity_id"], table["pricetype"] = key
            for column in ["commodity", "market", "unit", "latitude", "longitude", "is_refugee_settlement"]:
                table[column] = first[column]
            pieces.append(table)
    result = pd.concat(pieces, ignore_index=True)

    # Calendar position of the TARGET month (known in advance). Sine/cosine make December and January neighbours.
    angle = 2 * np.pi * result["target_month"].dt.month / 12
    result["month_sin"], result["month_cos"] = np.sin(angle), np.cos(angle)
    result["is_refugee_settlement"] = result["is_refugee_settlement"].astype(int)
    return result.sort_values(["origin", "market_id", "commodity_id", "pricetype", "horizon"]).reset_index(drop=True)
