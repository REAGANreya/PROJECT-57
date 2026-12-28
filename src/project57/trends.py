"""Filtering and summaries for the price-trend dashboard (plain pandas functions, no Streamlit here).

One price series = one commodity, in one market, for one price type. Prices are only compared when the
unit and the price type are the same.
"""

import pandas as pd


def _sorted(values):
    return sorted(values.dropna().unique())


def district_options(food):
    return _sorted(food["admin1"])


def market_options(food, district=None):
    part = food if district in (None, "All districts") else food[food["admin1"] == district]
    return _sorted(part["market"])


def category_options(food):
    return _sorted(food["category"])


def commodity_options(food, category=None, market=None):
    part = food
    if category not in (None, "All categories"):
        part = part[part["category"] == category]
    if market is not None:
        part = part[part["market"] == market]
    return _sorted(part["commodity"])


def price_type_options(food, market, commodity):
    part = food[(food["market"] == market) & (food["commodity"] == commodity)]
    return _sorted(part["pricetype"])


def select_series(food, market, commodity, pricetype, start=None, end=None):
    """Records of one series in a date range, oldest first."""
    part = food[(food["market"] == market) & (food["commodity"] == commodity) & (food["pricetype"] == pricetype)]
    if start is not None:
        part = part[part["date"] >= pd.Timestamp(start)]
    if end is not None:
        part = part[part["date"] <= pd.Timestamp(end)]
    return part.sort_values("date")


def summarise(series):
    """Descriptive statistics and price movement of one selected series (empty dict if there are no records)."""
    if series.empty:
        return {}
    price = series.sort_values("date")["price"]
    first, last = price.iloc[0], price.iloc[-1]
    return {
        "records": len(price), "first_date": series["date"].min().date(), "last_date": series["date"].max().date(),
        "mean": price.mean(), "median": price.median(), "min": price.min(), "max": price.max(), "std": price.std(),
        "first_price": first, "last_price": last, "change_pct": 100 * (last / first - 1),
    }


def yearly_summary(series):
    """Average, lowest and highest price and number of records per year."""
    if series.empty:
        return pd.DataFrame()
    table = series.groupby(series["date"].dt.year)["price"].agg(["count", "mean", "min", "max"])
    table.index.name = "year"
    table["change_vs_previous_year_pct"] = 100 * table["mean"].pct_change()
    return table


def seasonal_index(series):
    """Average price of each calendar month divided by the average of all months (1.0 = typical).
    Needs records in at least two years; otherwise the result is empty."""
    if series.empty or series["date"].dt.year.nunique() < 2:
        return pd.Series(dtype=float)
    monthly = series.groupby(series["date"].dt.month)["price"].mean()
    return monthly / monthly.mean()


def comparable_markets(food, commodity, pricetype, start=None, end=None):
    """Records of one commodity and price type in all markets (same unit, so the markets can be compared)."""
    part = food[(food["commodity"] == commodity) & (food["pricetype"] == pricetype)]
    if start is not None:
        part = part[part["date"] >= pd.Timestamp(start)]
    if end is not None:
        part = part[part["date"] <= pd.Timestamp(end)]
    return part.sort_values("date")


def comparable_commodities(food, market, commodity, pricetype, start=None, end=None):
    """Records of the other commodities in the same market with the same price type AND the same unit."""
    unit = food.loc[food["commodity"] == commodity, "unit"].iloc[0]
    part = food[(food["market"] == market) & (food["pricetype"] == pricetype) & (food["unit"] == unit)]
    if start is not None:
        part = part[part["date"] >= pd.Timestamp(start)]
    if end is not None:
        part = part[part["date"] <= pd.Timestamp(end)]
    return part.sort_values("date")
