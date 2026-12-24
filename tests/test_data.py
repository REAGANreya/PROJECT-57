import pandas as pd

from project57.data import (ORIGINAL_SHA256, RAW_CSV, check_data, file_sha256, flag_suspicious, keep_food,
                            load_food_data, load_raw)
from .conftest import make_food, real_data


@real_data
def test_original_csv_is_unchanged():
    assert file_sha256(RAW_CSV) == ORIGINAL_SHA256


@real_data
def test_real_data_passes_every_check():
    checks = check_data(load_raw())
    assert checks["passed"].all(), checks[~checks["passed"]]


@real_data
def test_food_scope_and_separate_commodities():
    raw = load_raw()
    food = keep_food(raw)
    assert len(raw) == 31940
    assert len(food) == 24169
    assert "non-food" not in set(food["category"])
    assert food["commodity"].nunique() == 16
    assert {"Maize", "Maize (white)"} <= set(food["commodity"])
    assert set(food["unit"]) == {"KG", "L"}                      # original units kept
    assert set(food["pricetype"]) == {"Retail", "Wholesale"}     # price types kept


@real_data
def test_suspicious_prices_are_flagged_not_deleted():
    food = keep_food(load_raw())
    flagged = flag_suspicious(food)
    assert len(flagged) == len(food)
    gulu = flagged[(flagged["market"] == "Gulu") & (flagged["commodity"] == "Maize (white)") & (flagged["price"] == 2)]
    assert len(gulu) == 1 and bool(gulu["level_flag"].iloc[0])


@real_data
def test_load_food_data_has_no_usdprice_dependency_in_flags():
    food = load_food_data()
    assert {"jump_flag", "level_flag", "suspicious", "is_refugee_settlement"} <= set(food.columns)


@real_data
def test_checks_catch_a_bad_price_and_a_duplicate():
    raw = load_raw()
    raw.loc[0, "price"] = -1
    assert not check_data(raw).set_index("check").loc["all prices are positive", "passed"]
    duplicated = pd.concat([load_raw(), load_raw().head(1)], ignore_index=True)
    assert not check_data(duplicated).set_index("check").loc["no duplicate record per month and series", "passed"]


def test_flag_suspicious_marks_a_jump_and_a_level_outlier():
    prices = [1000.0] * 8 + [2.0] + [1000.0] * 3
    df = make_food({("Maize", "Retail"): prices})
    df["date"] = df["month"].dt.to_timestamp()
    df["month_number"] = df["date"].dt.year * 12 + df["date"].dt.month
    flagged = flag_suspicious(df)
    assert flagged["level_flag"].sum() == 1
    assert flagged["jump_flag"].sum() == 2          # the drop to 2 and the return to 1000
    assert len(flagged) == len(df)
