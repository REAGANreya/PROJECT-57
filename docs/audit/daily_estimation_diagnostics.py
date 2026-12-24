"""Diagnostics supporting docs/audit/DAILY_PRICE_ESTIMATION_RECOMMENDATION.md.

This script does NOT implement a daily estimation method for Project 57 and
trains no model. It measures how well simple interpolation rules reproduce
RECORDED monthly prices that are hidden at fractional positions between two
recorded anchors a few months apart. This is the closest test the monthly data
allows. It validates smoothness at the month scale only. It says nothing about
real day-to-day price movement, which the dataset does not contain.

Usage (standard library only):
    python docs/audit/daily_estimation_diagnostics.py wfp_food_prices_uga.csv
"""

from __future__ import annotations

import csv
import math
import statistics
import sys
from collections import defaultdict


def month_index(date: str) -> int:
    return int(date[:4]) * 12 + int(date[5:7]) - 1


def load_food_series(path: str):
    """Food-scope series keyed by (market_id, commodity_id, pricetype) -> {month: log price}."""
    series = defaultdict(dict)
    with open(path, newline="", encoding="utf-8") as handle:
        for row in csv.DictReader(handle):
            if row["category"] == "non-food":
                continue
            key = (row["market_id"], row["commodity_id"], row["pricetype"])
            series[key][month_index(row["date"])] = math.log(float(row["price"]))
    return series


def pchip_interval(span: int, y0: float, y1: float, y2: float, y3: float, frac: float) -> float:
    """Monotone cubic (Fritsch-Carlson) value on [x1, x2] with nodes at -1, 0, span, span+1."""
    d0, d1, d2 = (y1 - y0) / 1.0, (y2 - y1) / span, (y3 - y2) / 1.0

    def slope(left_h, right_h, dl, dr):
        if dl * dr <= 0:
            return 0.0
        w1, w2 = 2 * right_h + left_h, right_h + 2 * left_h
        return (w1 + w2) / (w1 / dl + w2 / dr)

    m1 = slope(1.0, float(span), d0, d1)
    m2 = slope(float(span), 1.0, d1, d2)
    t = frac
    h = float(span)
    h00 = 2 * t**3 - 3 * t**2 + 1
    h10 = t**3 - 2 * t**2 + t
    h01 = -2 * t**3 + 3 * t**2
    h11 = t**3 - t**2
    return h00 * y1 + h10 * h * m1 + h01 * y2 + h11 * h * m2


def pct(log_error: float) -> float:
    return (math.exp(abs(log_error)) - 1.0) * 100.0


def run(path: str) -> None:
    series = load_food_series(path)
    methods = ["step_previous", "step_nearest", "linear_level", "linear_log", "pchip_log"]
    for span in (2, 3, 4):
        errors = defaultdict(list)  # (fraction label, method) -> abs pct errors
        n_cases = 0
        for values in series.values():
            for m in values:
                needed = [m - 1, m] + list(range(m + 1, m + span)) + [m + span, m + span + 1]
                if not all(x in values for x in needed):
                    continue
                y0, y1, y2, y3 = values[m - 1], values[m], values[m + span], values[m + span + 1]
                for j in range(1, span):
                    frac = j / span
                    truth = values[m + j]
                    preds = {
                        "step_previous": y1,
                        "step_nearest": y1 if frac < 0.5 else (y2 if frac > 0.5 else y1),
                        "linear_level": math.log(
                            (1 - frac) * math.exp(y1) + frac * math.exp(y2)
                        ),
                        "linear_log": (1 - frac) * y1 + frac * y2,
                        "pchip_log": pchip_interval(span, y0, y1, y2, y3, frac),
                    }
                    for name, pred in preds.items():
                        errors[(f"{j}/{span}", name)].append(pct(pred - truth))
                n_cases += 1
        print(f"\nAnchors {span} months apart (hidden months at fractions j/{span}); anchor windows: {n_cases}")
        labels = sorted({k[0] for k in errors}, key=lambda s: (int(s.split('/')[0])))
        header = f"{'position':>9} {'method':>14} {'n':>7} {'median %':>9} {'mean %':>8}"
        print(header)
        for label in labels:
            for name in methods:
                e = errors[(label, name)]
                print(f"{label:>9} {name:>14} {len(e):>7} {statistics.median(e):>9.2f} {statistics.mean(e):>8.2f}")

    # Size of the within-month movement implied by a linear path between consecutive records.
    steps = []
    for values in series.values():
        for m in values:
            if m + 1 in values:
                steps.append(abs(values[m + 1] - values[m]))
    steps.sort()
    median_step = statistics.median(steps)
    p90 = steps[int(0.9 * len(steps))]
    print("\nImplied difference between two dates 20 days apart on a linear path (20/30 of a month step):")
    print(f"  median monthly step {pct(median_step):.2f}% -> about {pct(median_step * 20 / 30):.2f}%")
    print(f"  90th percentile monthly step {pct(p90):.2f}% -> about {pct(p90 * 20 / 30):.2f}%")


if __name__ == "__main__":
    run(sys.argv[1] if len(sys.argv) > 1 else "wfp_food_prices_uga.csv")
