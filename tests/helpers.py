"""Small helpers for the tests: synthetic data (so most tests do not need the real file)."""

import pandas as pd
import pytest

from project57.data import RAW_CSV


def make_food(series_prices, first_month="2020-01", **overrides):
    """A food-like table from {(commodity, pricetype): [prices]}. None means 'no record that month'."""
    rows = []
    for number, ((commodity, pricetype), prices) in enumerate(series_prices.items(), start=1):
        for step, price in enumerate(prices):
            if price is None:
                continue
            rows.append({
                "month": pd.Period(first_month, "M") + step, "price": price, "commodity": commodity,
                "commodity_id": number, "market": "Test market", "market_id": 1, "pricetype": pricetype,
                "unit": "KG", "latitude": 1.0, "longitude": 32.0, "is_refugee_settlement": False, **overrides,
            })
    return pd.DataFrame(rows)


real_data = pytest.mark.skipif(not RAW_CSV.exists(), reason="the original CSV is not present")
