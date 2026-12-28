"""Load, check and filter the WFP Uganda food price data.

The original CSV is only read, never changed.
"""

import hashlib
from pathlib import Path

import pandas as pd

RAW_CSV = Path(__file__).resolve().parents[2] / "data" / "raw" / "wfp_food_prices_uga.csv"

# SHA-256 of the original file: lets us prove that the data was not modified.
ORIGINAL_SHA256 = "d61552b3e9f5c65435386733a1fdd0c2061923842547e0b2d98f377f60b7bc10"

# One price series = one commodity, in one market, for one price type (Retail or Wholesale).
# Retail and Wholesale are never mixed, and each commodity has one unit, so units are never mixed.
SERIES_KEY = ["market_id", "commodity_id", "pricetype"]

EXPECTED_COLUMNS = [
    "date", "admin1", "admin2", "market", "market_id", "latitude", "longitude", "category",
    "commodity", "commodity_id", "unit", "priceflag", "pricetype", "currency", "price", "usdprice",
]


def file_sha256(path=RAW_CSV):
    """Checksum of a file (used to confirm the original CSV is unchanged)."""
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def load_raw(path=RAW_CSV):
    """Read the CSV. Adds `month` (calendar month) and `month_number` (months counted from year 0)."""
    df = pd.read_csv(path, parse_dates=["date"])
    df["month"] = df["date"].dt.to_period("M")
    df["month_number"] = df["date"].dt.year * 12 + df["date"].dt.month
    return df


def check_data(df):
    """Run data quality checks. Returns a table with one row per check (it never changes the data)."""
    one_per = lambda a, b: bool((df.groupby(a)[b].nunique() == 1).all())
    checks = [
        ("columns are the expected 16", list(df.columns[:16]) == EXPECTED_COLUMNS),
        ("no missing values", int(df[EXPECTED_COLUMNS].isna().sum().sum()) == 0),
        ("every record is dated the 15th", bool((df["date"].dt.day == 15).all())),
        ("all prices are positive", bool((df["price"] > 0).all())),
        ("currency is always UGX", bool((df["currency"] == "UGX").all())),
        ("price type is Retail or Wholesale", bool(df["pricetype"].isin(["Retail", "Wholesale"]).all())),
        ("no duplicate record per month and series", not df.duplicated(["month"] + SERIES_KEY).any()),
        ("each commodity has exactly one unit", one_per("commodity_id", "unit")),
        ("each commodity has exactly one category", one_per("commodity_id", "category")),
        ("market name and market_id match one to one", one_per("market_id", "market") and one_per("market", "market_id")),
        ("commodity name and commodity_id match one to one", one_per("commodity_id", "commodity") and one_per("commodity", "commodity_id")),
        ("'Maize' and 'Maize (white)' are separate commodities",
         df.loc[df["commodity"] == "Maize", "commodity_id"].nunique() == 1
         and df.loc[df["commodity"] == "Maize (white)", "commodity_id"].nunique() == 1
         and df.loc[df["commodity"] == "Maize", "commodity_id"].iloc[0]
         != df.loc[df["commodity"] == "Maize (white)", "commodity_id"].iloc[0]),
    ]
    return pd.DataFrame(checks, columns=["check", "passed"])


def keep_food(df):
    """Keep food commodities (processed and unprocessed). Non-food items are excluded."""
    return df[df["category"] != "non-food"].copy()


def add_market_flags(df):
    """Add `is_refugee_settlement` (derived from the market name)."""
    df = df.copy()
    df["is_refugee_settlement"] = df["market"].str.contains("(refugee settlement)", regex=False)
    return df


def flag_suspicious(df, jump_ratio=2.0, level_ratio=5.0):
    """Flag suspicious prices for investigation. Nothing is deleted.

    jump_flag   price is more than `jump_ratio` times higher or lower than the previous month's price
                in the same series (only when the previous calendar month has a record)
    level_flag  price is more than `level_ratio` times above or below the median price of its series
    """
    df = df.sort_values(SERIES_KEY + ["month"]).copy()
    by_series = df.groupby(SERIES_KEY)
    previous_price = by_series["price"].shift(1)
    previous_is_last_month = (df["month_number"] - by_series["month_number"].shift(1)) == 1
    ratio = df["price"] / previous_price
    df["jump_flag"] = previous_is_last_month & ((ratio > jump_ratio) | (ratio < 1 / jump_ratio))
    median_price = by_series["price"].transform("median")
    df["level_flag"] = (df["price"] > level_ratio * median_price) | (df["price"] < median_price / level_ratio)
    df["suspicious"] = df["jump_flag"] | df["level_flag"]
    return df


def load_food_data():
    """The standard starting point: raw data -> food only -> refugee flag -> suspicious prices flagged."""
    return flag_suspicious(add_market_flags(keep_food(load_raw())))
