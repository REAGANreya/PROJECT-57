import pandas as pd

from project57 import trends
from helpers import real_data


def small_food():
    rows = []
    for market, district in [("A", "North"), ("B", "North"), ("C", "South")]:
        for commodity, category, unit in [("Maize", "cereals", "KG"), ("Beans", "pulses", "KG"), ("Milk", "dairy", "L")]:
            if market == "C" and commodity == "Beans":
                continue
            for i in range(24):
                date = pd.Timestamp("2020-01-15") + pd.DateOffset(months=i)
                rows.append({"date": date, "month": date.to_period("M"), "admin1": district, "market": market,
                             "category": category, "commodity": commodity, "unit": unit, "pricetype": "Retail",
                             "price": 100.0 + i + (50 if market == "B" else 0), "suspicious": False})
    return pd.DataFrame(rows)


def test_options_respond_to_the_parent_filter():
    food = small_food()
    assert trends.district_options(food) == ["North", "South"]
    assert trends.market_options(food, "North") == ["A", "B"]
    assert trends.market_options(food, "All districts") == ["A", "B", "C"]
    assert trends.commodity_options(food, "pulses", "A") == ["Beans"]
    assert trends.commodity_options(food, "pulses", "C") == []
    assert trends.commodity_options(food, "All categories", "C") == ["Maize", "Milk"]
    assert trends.price_type_options(food, "A", "Maize") == ["Retail"]


def test_select_series_and_summary():
    food = small_food()
    series = trends.select_series(food, "A", "Maize", "Retail", "2020-01-01", "2020-12-31")
    assert len(series) == 12
    stats = trends.summarise(series)
    assert stats["first_price"] == 100 and stats["last_price"] == 111 and stats["min"] == 100 and stats["max"] == 111
    assert round(stats["change_pct"], 1) == 11.0
    assert trends.summarise(trends.select_series(food, "A", "Maize", "Retail", "2030-01-01", "2030-12-31")) == {}


def test_comparisons_use_the_same_unit_and_price_type():
    food = small_food()
    commodities = trends.comparable_commodities(food, "A", "Maize", "Retail")
    assert set(commodities["commodity"]) == {"Maize", "Beans"}            # Milk is per litre: excluded
    assert set(trends.comparable_markets(food, "Maize", "Retail")["market"]) == {"A", "B", "C"}


def test_yearly_and_seasonal_summaries():
    series = trends.select_series(small_food(), "A", "Maize", "Retail")
    assert list(trends.yearly_summary(series).index) == [2020, 2021]
    assert len(trends.seasonal_index(series)) == 12
    assert trends.seasonal_index(series.head(6)).empty


@real_data
def test_real_data_commodities():
    from project57.data import load_food_data
    food = load_food_data()
    assert len(trends.commodity_options(food)) == 16
    assert "Maize" in trends.commodity_options(food) and "Maize (white)" in trends.commodity_options(food)
