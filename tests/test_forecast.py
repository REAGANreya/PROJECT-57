import numpy as np
import pandas as pd

from project57.features import HORIZONS, build_model_table
from project57.forecast import estimate_prices, unsupported_reason
from project57.models import FEATURE_COLUMNS, make_model
from helpers import make_food


def food_and_model():
    rng = np.random.default_rng(2)
    food = make_food({("Maize", "Retail"): list(1000 * np.exp(np.cumsum(rng.normal(0, 0.03, 60))))})   # 2020-01 .. 2024-12
    table = build_model_table(food, horizons=HORIZONS)
    return food, make_model("linear_regression").fit(table[FEATURE_COLUMNS], table["target_log_change"])


def test_unsupported_months_are_explained():
    food, _ = food_and_model()
    recorded = pd.PeriodIndex(food["month"])
    assert unsupported_reason(recorded, "2021-06") is None
    assert "not enough history" in unsupported_reason(recorded, "2020-06")           # only 5 records before
    assert "more than 18 months earlier" in unsupported_reason(recorded, "2026-07")  # 19 months after the last record
    assert unsupported_reason(recorded, "2026-06") is None                            # exactly 18 months


def test_estimates_cover_supported_months_and_skip_the_rest():
    food, model = food_and_model()
    result = estimate_prices(food, model, "2024-11", "2026-09")
    assert result["target_month"].min() == pd.Period("2024-11", "M")
    assert result["target_month"].max() == pd.Period("2026-06", "M")      # 2026-07 and later are more than 18 months after the data
    assert (result["origin_month"] < result["target_month"]).all() and (result["estimate_ugx"] > 0).all()
    assert (result["horizon"] <= max(HORIZONS)).all() and set(result["unit"]) == {"KG"}
    assert estimate_prices(food, model, "2027-01").empty                  # nothing is estimated beyond what is supported


def test_horizons_that_were_not_scored_are_marked():
    food, model = food_and_model()
    result = estimate_prices(food, model, "2025-01", "2026-06").set_index("horizon")["validated"]
    assert result[1] and result[12] and not result[7] and not result[15]


def test_recorded_price_of_the_target_month_is_not_used():
    food, model = food_and_model()
    before = estimate_prices(food, model, "2024-03")
    changed = food.copy()
    changed.loc[changed["month"] == pd.Period("2024-03", "M"), "price"] *= 10
    after = estimate_prices(changed, model, "2024-03")
    assert np.isclose(before["estimate_ugx"].iloc[0], after["estimate_ugx"].iloc[0])
    assert before["origin_month"].iloc[0] == pd.Period("2024-02", "M")
