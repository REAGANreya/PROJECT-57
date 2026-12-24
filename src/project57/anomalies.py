"""Investigate flagged prices: gather evidence for each flagged record and give a cautious verdict.

Nothing is deleted or changed here. The original prices stay in the data; the review only adds a
verdict and the evidence behind it. Records can be left out of an experiment by `drop_records`,
which returns a new table and leaves the original untouched.

Evidence for one flagged record (all from the same data):
  neighbour_median   median price of the same series in the 6 months before and after
  ratio_to_neighbours  price divided by neighbour_median
  isolated           the records just before and after (within 3 months) are back at a normal level
  persists           the next or previous record stayed at the new level (a level shift, not a one-off)
  peer_deviation     the record's price relative to other markets in the same month (same commodity
                     and price type), divided by the series' usual relative position. Near 1 means other
                     markets moved the same way (a market-wide movement); far from 1 means this record
                     differs from what the other markets did.

Verdicts (a record can never be "confirmed": the original source is not available):
  strongly_suspected_error  extreme (more than 5 times above or below its neighbours), isolated, and
                            clearly different from other markets in the same month
  possible_error            isolated and large (more than 2 times), but the cross-check with other markets is
                            missing or inconclusive
  plausible_movement        the change persists, or other markets moved the same way
  uncertain                 none of the above
"""

import numpy as np
import pandas as pd

from .data import SERIES_KEY

WINDOW_MONTHS = 6        # months before and after used to describe the normal price around a record
MAX_GAP_MONTHS = 3       # a neighbouring record counts only if it is at most this many months away
NORMAL_RANGE = (0.7, 1 / 0.7)
MIN_PEER_RECORDS = 6     # markets needed in the same month for the cross-check

REVIEW_COLUMNS = [
    "market", "commodity", "pricetype", "month", "price", "previous_price", "next_price", "neighbour_median",
    "ratio_to_neighbours", "peer_deviation", "isolated", "persists", "jump_flag", "level_flag", "verdict",
]


def add_peer_deviation(food):
    """Add `peer_deviation` to every record (see the module description)."""
    food = food.copy()
    peers = food.groupby(["commodity_id", "pricetype", "month_number"])["price"]
    peer_median = peers.transform("median").where(peers.transform("size") >= MIN_PEER_RECORDS)
    relative = food["price"] / peer_median          # the peer median includes the record itself; with 6 or more markets the effect is small
    usual = relative.groupby([food[c] for c in SERIES_KEY]).transform("median")
    food["peer_deviation"] = relative / usual
    return food


def _is_normal(price, reference):
    low, high = NORMAL_RANGE
    return low <= price / reference <= high


def review_flagged(food):
    """One row per flagged record, with evidence and a verdict. `food` must come from flag_suspicious."""
    food = add_peer_deviation(food)
    by_series = {key: rows.sort_values("month_number") for key, rows in food.groupby(SERIES_KEY)}
    reviews = []
    for _, record in food[food["suspicious"]].iterrows():
        rows = by_series[(record["market_id"], record["commodity_id"], record["pricetype"])]
        distance = rows["month_number"] - record["month_number"]
        around = rows[(distance.abs() <= WINDOW_MONTHS) & (distance != 0)]
        neighbour_median = around["price"].median() if len(around) >= 3 else np.nan
        before = rows[(distance < 0) & (distance >= -MAX_GAP_MONTHS)].tail(1)
        after = rows[(distance > 0) & (distance <= MAX_GAP_MONTHS)].head(1)
        sides = [side["price"].iloc[0] for side in (before, after) if len(side)]
        ratio = record["price"] / neighbour_median
        if np.isnan(neighbour_median) or not sides:
            isolated = persists = False
        else:
            isolated = all(_is_normal(price, neighbour_median) for price in sides)
            direction_up = record["price"] > neighbour_median
            persists = any((price / neighbour_median > NORMAL_RANGE[1]) if direction_up else (price / neighbour_median < NORMAL_RANGE[0])
                           for price in sides)
        deviation = record["peer_deviation"]
        extreme = ratio < 1 / 5 or ratio > 5
        large = ratio < 1 / 2 or ratio > 2
        peer_shared = (not np.isnan(deviation)) and 1 / 1.5 <= deviation <= 1.5
        peer_differs = (not np.isnan(deviation)) and (deviation < 1 / 2 or deviation > 2)
        if np.isnan(ratio):
            verdict = "uncertain"
        elif persists or peer_shared:
            verdict = "plausible_movement"
        elif isolated and extreme and peer_differs:
            verdict = "strongly_suspected_error"
        elif isolated and large:
            verdict = "possible_error"
        else:
            verdict = "uncertain"
        reviews.append({
            **{c: record[c] for c in ["market", "commodity", "pricetype", "month", "price", "jump_flag", "level_flag"]},
            "market_id": record["market_id"], "commodity_id": record["commodity_id"], "month_number": record["month_number"],
            "previous_price": before["price"].iloc[0] if len(before) else np.nan,
            "next_price": after["price"].iloc[0] if len(after) else np.nan,
            "neighbour_median": neighbour_median, "ratio_to_neighbours": ratio, "peer_deviation": deviation,
            "isolated": isolated, "persists": persists, "verdict": verdict,
        })
    return pd.DataFrame(reviews)


def drop_records(food, to_drop):
    """A copy of `food` without the records listed in `to_drop` (a table with the series key and
    `month_number`). The dropped months become missing months; nothing is filled in. The original
    table is not changed."""
    keys = to_drop[SERIES_KEY + ["month_number"]].drop_duplicates().assign(_drop=True)
    merged = food.merge(keys, on=SERIES_KEY + ["month_number"], how="left")
    return merged[merged["_drop"].isna()].drop(columns="_drop")


def mark_rows_touching(table, records):
    """Add `touches_flagged`: True when a model-table row uses a listed record as its origin price or its target.

    `records` is a table with the series key and `month_number`."""
    keys = records[SERIES_KEY + ["month_number"]].drop_duplicates().assign(_hit=True)
    table = table.copy()
    for column in ["origin", "target_month"]:
        number = table[column].dt.year * 12 + table[column].dt.month
        hit = table[SERIES_KEY].assign(month_number=number).merge(keys, on=SERIES_KEY + ["month_number"], how="left")["_hit"]
        table[f"{column}_flagged"] = hit.notna().to_numpy()
    table["touches_flagged"] = table["origin_flagged"] | table["target_month_flagged"]
    return table.drop(columns=["origin_flagged", "target_month_flagged"])
