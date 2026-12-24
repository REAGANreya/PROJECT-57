import numpy as np
import pandas as pd

from project57.anomalies import drop_records, mark_rows_touching, review_flagged
from project57.data import SERIES_KEY, flag_suspicious
from project57.features import build_model_table


def eight_markets(changes=None, months=24):
    """Eight markets selling the same commodity at about 1000 UGX, with small steady differences.
    `changes` maps (market number, month position) to a different price."""
    changes = changes or {}
    rows = []
    for market in range(1, 9):
        for position in range(months):
            price = changes.get((market, position), 1000.0 * (1 + 0.01 * ((position + market) % 3)))
            period = pd.Period("2020-01", "M") + position
            rows.append({"market_id": market, "market": f"Market {market}", "commodity_id": 1, "commodity": "Beans",
                         "pricetype": "Retail", "unit": "KG", "month": period, "price": price,
                         "month_number": period.year * 12 + period.month, "latitude": 1.0, "longitude": 32.0,
                         "is_refugee_settlement": False})
    return pd.DataFrame(rows)


def verdicts(food):
    review = review_flagged(flag_suspicious(food))
    return review.set_index(["market_id", "month_number"])["verdict"]


def number(position):
    period = pd.Period("2020-01", "M") + position
    return period.year * 12 + period.month


def test_isolated_extreme_price_that_other_markets_do_not_share_is_a_strongly_suspected_error():
    result = verdicts(eight_markets({(1, 12): 2.0}))
    assert result[(1, number(12))] == "strongly_suspected_error"
    assert result[(1, number(13))] != "strongly_suspected_error"       # the return to normal is not an error


def test_a_lasting_level_shift_is_plausible():
    changes = {(2, p): 3000.0 for p in range(12, 24)}
    assert verdicts(eight_markets(changes))[(2, number(12))] == "plausible_movement"


def test_a_movement_shared_by_all_markets_is_plausible():
    changes = {(m, 18): 2500.0 for m in range(1, 9)}
    result = verdicts(eight_markets(changes))
    assert all(result[(m, number(18))] == "plausible_movement" for m in range(1, 9))


def test_review_keeps_the_original_prices():
    food = flag_suspicious(eight_markets({(1, 12): 2.0}))
    before = food.copy()
    review = review_flagged(food)
    pd.testing.assert_frame_equal(food, before)                      # the data were not changed
    assert review.loc[review["month_number"] == number(12), "price"].iloc[0] == 2.0


def test_drop_records_removes_only_the_listed_records_and_leaves_a_gap():
    food = eight_markets()
    to_drop = food[(food["market_id"] == 1) & (food["month_number"] == number(12))]
    reduced = drop_records(food, to_drop)
    assert len(reduced) == len(food) - 1 and len(food) == 8 * 24         # the original is untouched
    assert reduced[(reduced["market_id"] == 1)]["month_number"].tolist().count(number(12)) == 0
    table = build_model_table(reduced[reduced["market_id"] == 1], horizons=[1])
    assert number(12) not in (table["origin"].dt.year * 12 + table["origin"].dt.month).tolist()   # nothing filled in


def test_rows_touching_a_flagged_record_are_marked():
    food = eight_markets({(1, 14): 2.0})
    flagged = food[(food["market_id"] == 1) & (food["month_number"] == number(14))]
    table = build_model_table(food[food["market_id"] == 1], horizons=[1, 3])
    marked = mark_rows_touching(table, flagged)
    target_month = pd.Period("2020-01", "M") + 14
    assert marked.loc[marked["target_month"] == target_month, "touches_flagged"].all()
    assert marked.loc[marked["origin"] == target_month, "touches_flagged"].all()
    assert not marked.loc[(marked["origin"] < target_month - 3) | (marked["target_month"] > target_month + 3), "touches_flagged"].any()
    assert np.isin(SERIES_KEY, marked.columns).all()


def test_a_spike_next_to_somewhat_raised_neighbours_is_still_isolated():
    changes = {(1, 11): 1800.0, (1, 13): 1800.0, (1, 12): 20000.0}
    assert verdicts(eight_markets(changes))[(1, number(12))] == "strongly_suspected_error"
