"""Small synthetic data for the tests, so most tests do not depend on the real file."""

import numpy as np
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


@pytest.fixture
def steady_series():
    """48 months of a price that rises by one UGX per month: price at month i is 100 + i."""
    return make_food({("Maize", "Retail"): [100.0 + i for i in range(48)]})


real_data = pytest.mark.skipif(not RAW_CSV.exists(), reason="the original CSV is not present")

__all__ = ["make_food", "real_data", "np"]
