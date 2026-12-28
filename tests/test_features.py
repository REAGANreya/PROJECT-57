import numpy as np
import pandas as pd

from project57.features import CATEGORICAL_FEATURES, NUMERIC_FEATURES, build_model_table, features_for_one_series, monthly_grid
from helpers import make_food, real_data


def grid(prices, first="2020-01"):
    index = pd.period_range(first, periods=len(prices), freq="M")
    return pd.Series(prices, index=index, dtype=float)


def test_same_month_feature_looks_at_the_past_only():
    price = grid([100.0 + i for i in range(48)])
    features = features_for_one_series(price, horizon=3)
    origin = pd.Period("2022-06", "M")                      # position 29
    # target month is 2022-09; one year earlier is 2021-09, which is 9 months before the origin
    expected = np.log(price[pd.Period("2021-09", "M")]) - np.log(price[origin])
    assert np.isclose(features.loc[origin, "same_month_last_rel"], expected)


def test_features_do_not_change_when_later_prices_change():
    price = grid([100.0 + i for i in range(48)])
    changed = price.copy()
    changed.iloc[30:] = changed.iloc[30:] * 50               # alter everything after position 29
    a = features_for_one_series(price, horizon=6)
    b = features_for_one_series(changed, horizon=6)
    feature_columns = [c for c in a.columns if not c.startswith("target")]
    past = a.index[:30]
    pd.testing.assert_frame_equal(a.loc[past, feature_columns], b.loc[past, feature_columns])


def test_missing_months_stay_missing():
    food = make_food({("Maize", "Retail"): [100.0, 101.0, None, None, 104.0, 105.0]})
    price = monthly_grid(food)
    assert len(price) == 6 and price.isna().sum() == 2       # nothing was filled in


def test_target_is_the_price_h_months_later():
    price = grid([100.0 + i for i in range(30)])
    features = features_for_one_series(price, horizon=6)
    origin = pd.Period("2020-05", "M")
    assert features.loc[origin, "target_price"] == price[pd.Period("2020-11", "M")]
    assert features.loc[origin, "target_month"] == pd.Period("2020-11", "M")


def test_retail_and_wholesale_are_separate_rows_with_separate_features():
    food = make_food({("Maize", "Retail"): [100.0 + i for i in range(40)],
                      ("Maize", "Wholesale"): [500.0 + i for i in range(40)]})
    food["commodity_id"] = 1                                  # same commodity, two price types
    table = build_model_table(food, horizons=[3])
    retail, wholesale = table[table["pricetype"] == "Retail"], table[table["pricetype"] == "Wholesale"]
    assert retail["price_now"].max() < 200 and wholesale["price_now"].min() > 400


def test_model_table_has_no_usdprice_and_no_unusable_rows():
    food = make_food({("Maize", "Retail"): [100.0 + i for i in range(40)]})
    table = build_model_table(food, horizons=[1, 6])
    assert not any("usd" in column.lower() for column in table.columns)
    assert table["target_price"].notna().all() and table["price_now"].notna().all()
    assert (table["records_so_far"] >= 12).all()
    assert (table["target_month"] > table["origin"]).all()
    for column in NUMERIC_FEATURES + CATEGORICAL_FEATURES:
        assert column in table.columns


@real_data
def test_real_model_table():
    from project57.data import load_food_data
    table = build_model_table(load_food_data())
    assert len(table) > 50_000
    assert {"Maize", "Maize (white)"} <= set(table["commodity"])
    assert set(table["horizon"]) == {1, 2, 3, 4, 5, 6, 9, 12, 15, 18}
    assert set(table["unit"]) == {"KG", "L"}


def test_same_month_features_for_a_horizon_longer_than_a_year():
    price = grid([100.0 + i for i in range(60)])
    features = features_for_one_series(price, horizon=15)
    origin = pd.Period("2023-06", "M")                      # target 2024-09; the latest earlier 9s are 2022-09 and 2021-09
    now = np.log(price[origin])
    assert np.isclose(features.loc[origin, "same_month_last_rel"], np.log(price[pd.Period("2022-09", "M")]) - now)
    assert np.isclose(features.loc[origin, "same_month_prev_rel"], np.log(price[pd.Period("2021-09", "M")]) - now)
