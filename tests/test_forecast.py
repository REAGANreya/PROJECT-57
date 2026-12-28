import numpy as np
import pandas as pd

from project57.features import HORIZONS, build_model_table
from project57.forecast import estimate_prices, last_supported_month
from project57.models import FEATURE_COLUMNS, make_model
from helpers import make_food


def food_and_model():
    rng = np.random.default_rng(2)
    food = make_food({("Maize", "Retail"): list(1000 * np.exp(np.cumsum(rng.normal(0, 0.03, 60))))})   # 2020-01 .. 2024-12
    table = build_model_table(food, horizons=HORIZONS)
    return food, make_model("linear_regression").fit(table[FEATURE_COLUMNS], table["target_log_change"])


def test_six_months_are_counted_from_the_request_date():
    assert last_supported_month("2027-02-10") == pd.Period("2027-08", "M")
    assert last_supported_month("2027-03-01") == pd.Period("2027-09", "M")
    assert last_supported_month("2027-12-31") == pd.Period("2028-06", "M")


def test_estimates_stop_at_request_month_plus_six():
    food, model = food_and_model()
    for request, last in [("2025-02-10", "2025-08"), ("2025-03-10", "2025-09")]:
        result = estimate_prices(food, model, request)
        assert result["target_month"].max() == pd.Period(last, "M")
        assert result["target_month"].min() == pd.Period(request[:7], "M")
        assert (result["kind"].iloc[0], result["kind"].iloc[-1]) == ("estimate", "forecast")
        assert (result["origin_month"] < result["target_month"]).all() and (result["estimate_ugx"] > 0).all()
        assert set(result["unit"]) == {"KG"}


def test_recorded_price_of_the_target_month_is_not_used():
    food, model = food_and_model()
    before = estimate_prices(food, model, "2024-06-10", first_target="2024-03")
    changed = food.copy()
    changed.loc[changed["month"] == pd.Period("2024-03", "M"), "price"] *= 10
    after = estimate_prices(changed, model, "2024-06-10", first_target="2024-03")
    march = lambda t: t[t["target_month"] == pd.Period("2024-03", "M")]["estimate_ugx"].iloc[0]
    assert np.isclose(march(before), march(after))
    assert (before[before["target_month"] == pd.Period("2024-03", "M")]["origin_month"] == pd.Period("2024-02", "M")).all()


def test_long_gaps_are_flagged_or_left_out():
    food, model = food_and_model()                                    # data ends 2024-12
    result = estimate_prices(food, model, "2026-03-10")                # horizon of 15 months for the first month
    assert result["horizon"].max() <= 18 and not result["validated"].iloc[0]
    assert result["target_month"].max() < pd.Period("2026-09", "M")    # 21 months after the data: not covered
