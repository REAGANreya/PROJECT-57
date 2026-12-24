"""Exploratory data analysis helpers. They return plain rows (lists of dicts) so the notebooks
can show them as tables or charts. They read the prepared data and never modify it."""

from __future__ import annotations

import math
import statistics
from collections import Counter, defaultdict
from typing import Iterable

from .data.prepare import PreparedData
from .data.series import Series, SeriesKey, internal_gap_lengths
from .timeutil import format_month

REFUGEE_TEXT = "(refugee settlement)"


def _quantile(sorted_values: list[float], q: float) -> float:
    pos = q * (len(sorted_values) - 1)
    lo, hi = int(math.floor(pos)), int(math.ceil(pos))
    return sorted_values[lo] + (sorted_values[hi] - sorted_values[lo]) * (pos - lo)


def overview(data: PreparedData) -> list[dict]:
    recs, food = data.records, data.in_scope
    months = sorted({r.month for r in recs})
    return [
        {"item": "rows in raw file", "value": len(recs)},
        {"item": "columns", "value": 16},
        {"item": "first and last month", "value": f"{format_month(months[0])} to {format_month(months[-1])}"},
        {"item": "markets", "value": len({r.market_id for r in recs})},
        {"item": "districts (admin1)", "value": len({r.admin1 for r in recs})},
        {"item": "commodities (all)", "value": len({r.commodity_id for r in recs})},
        {"item": "commodities (food, in scope)", "value": len({r.commodity_id for r in food})},
        {"item": "rows in scope (food)", "value": len(food)},
        {"item": "series in scope (market, commodity, price type)", "value": len(data.series)},
        {"item": "anomaly flags (records kept)", "value": len(data.anomalies)},
    ]


def commodity_table(data: PreparedData) -> list[dict]:
    by: dict[int, list] = defaultdict(list)
    for s in data.series.values():
        by[s.key.commodity_id].append(s)
    rows = []
    for cid, group in by.items():
        s0 = group[0]
        months = [m for s in group for m in s.months]
        rows.append({
            "commodity": s0.commodity, "category": s0.category, "unit": s0.unit,
            "records": sum(s.n_records for s in group), "series": len(group),
            "markets": len({s.key.market_id for s in group}),
            "wholesale_series": sum(1 for s in group if s.key.pricetype == "Wholesale"),
            "first": format_month(min(months)), "last": format_month(max(months)),
        })
    return sorted(rows, key=lambda r: -r["records"])


def market_table(data: PreparedData) -> list[dict]:
    by: dict[int, list] = defaultdict(list)
    for s in data.series.values():
        by[s.key.market_id].append(s)
    rows = []
    for mid, group in by.items():
        months = [m for s in group for m in s.months]
        rows.append({
            "market": group[0].market, "district": group[0].admin1,
            "settlement": REFUGEE_TEXT in group[0].market,
            "records": sum(s.n_records for s in group),
            "commodities": len({s.key.commodity_id for s in group}),
            "series": len(group),
            "first": format_month(min(months)), "last": format_month(max(months)),
        })
    return sorted(rows, key=lambda r: -r["records"])


def district_table(data: PreparedData) -> list[dict]:
    by: dict[str, list[dict]] = defaultdict(list)
    for r in market_table(data):
        by[r["district"]].append(r)
    return sorted(
        ({"district": d, "markets": len(v), "records": sum(x["records"] for x in v),
          "settlement_markets": sum(x["settlement"] for x in v)} for d, v in by.items()),
        key=lambda r: -r["records"])


def pricetype_availability(data: PreparedData) -> list[dict]:
    """Markets that have Wholesale series, with the commodities for each price type."""
    per: dict[int, dict[str, set]] = defaultdict(lambda: {"Retail": set(), "Wholesale": set()})
    names: dict[int, str] = {}
    for s in data.series.values():
        per[s.key.market_id][s.key.pricetype].add(s.commodity)
        names[s.key.market_id] = s.market
    rows = []
    for mid, d in per.items():
        if d["Wholesale"]:
            rows.append({
                "market": names[mid], "retail_commodities": len(d["Retail"]),
                "wholesale_commodities": len(d["Wholesale"]),
                "wholesale_only": ", ".join(sorted(d["Wholesale"] - d["Retail"])) or "none",
            })
    return sorted(rows, key=lambda r: r["market"])


def price_summary(data: PreparedData) -> list[dict]:
    """Price distribution per commodity (original unit), plus how many records are flagged."""
    prices: dict[str, list[float]] = defaultdict(list)
    unit: dict[str, str] = {}
    for s in data.series.values():
        prices[s.commodity].extend(s.values.values())
        unit[s.commodity] = s.unit
    flagged = Counter(data.full_series[f.key].commodity for f in data.anomalies)
    rows = []
    for c, vals in prices.items():
        v = sorted(vals)
        q1, med, q3 = _quantile(v, 0.25), _quantile(v, 0.5), _quantile(v, 0.75)
        rows.append({
            "commodity": c, "unit": unit[c], "n": len(v), "min": v[0], "p5": _quantile(v, 0.05), "median": med,
            "p95": _quantile(v, 0.95), "max": v[-1], "iqr_ratio": q3 / q1,
            "flagged_records": flagged.get(c, 0),
        })
    return sorted(rows, key=lambda r: r["median"])


def median_price_by_month(data: PreparedData, commodity: str, pricetype: str = "Retail") -> list[tuple[int, float, int]]:
    """(month, median price across series, number of series reporting). Composition changes."""
    per: dict[int, list[float]] = defaultdict(list)
    for s in data.series.values():
        if s.commodity == commodity and s.key.pricetype == pricetype:
            for m, v in s.values.items():
                per[m].append(v)
    return [(m, statistics.median(v), len(v)) for m, v in sorted(per.items())]


def median_price_by_year(data: PreparedData, commodities: Iterable[str]) -> list[dict]:
    rows = []
    for c in commodities:
        by_year: dict[int, list[float]] = defaultdict(list)
        for m, med, _ in median_price_by_month(data, c):
            by_year[m // 12].append(med)
        row = {"commodity": c}
        for y in sorted(by_year):
            if y >= 2010:
                row[str(y)] = statistics.median(by_year[y])
        rows.append(row)
    return rows


def seasonal_profile(data: PreparedData, commodity: str, min_months: int = 9) -> dict:
    """Mean deviation of log price from its own calendar-year mean, by calendar month.

    Only series-years with at least `min_months` recorded months count. Descriptive; it does
    not remove trend within a year and says nothing about causes."""
    dev: dict[int, list[float]] = defaultdict(list)
    yearly: dict[tuple, list[float]] = defaultdict(list)
    n_series_years = 0
    for s in data.series.values():
        if s.commodity != commodity or s.key.pricetype != "Retail":
            continue
        by_year: dict[int, dict[int, float]] = defaultdict(dict)
        for m, v in s.values.items():
            by_year[m // 12][m % 12] = math.log(v)
        for y, vals in by_year.items():
            if len(vals) >= min_months:
                n_series_years += 1
                mean = sum(vals.values()) / len(vals)
                for c, v in vals.items():
                    dev[c].append(v - mean)
                    yearly[(y, c)].append(v - mean)
    profile = [statistics.mean(dev[c]) if dev[c] else None for c in range(12)]
    by_year_profiles = defaultdict(dict)
    for (y, c), v in yearly.items():
        by_year_profiles[y][c] = statistics.mean(v)
    return {"commodity": commodity, "profile": profile, "series_years": n_series_years,
            "by_year": {y: [d.get(c) for c in range(12)] for y, d in sorted(by_year_profiles.items())}}


def records_per_year(data: PreparedData) -> tuple[list[str], list[int], list[list[int]]]:
    commodities = [r["commodity"] for r in commodity_table(data)]
    years = sorted({m // 12 for s in data.series.values() for m in s.months})
    count: dict[tuple, int] = Counter()
    for s in data.series.values():
        for m in s.months:
            count[(s.commodity, m // 12)] += 1
    return commodities, years, [[count.get((c, y), 0) for y in years] for c in commodities]


def series_density(data: PreparedData, cutoff: int) -> list[dict]:
    rows = []
    for key, s in data.series.items():
        span = s.last_month - s.first_month + 1
        gaps = internal_gap_lengths(s)
        rows.append({
            "market": s.market, "commodity": s.commodity, "pricetype": key.pricetype,
            "records": s.n_records, "span_months": span, "share_recorded": s.n_records / span,
            "longest_gap": max(gaps) if gaps else 0, "staleness": cutoff - s.last_month,
            "first": format_month(s.first_month), "last": format_month(s.last_month),
        })
    return rows


def eligibility_by_commodity(density: list[dict], min_records: int = 24, max_staleness: int = 12) -> list[dict]:
    by: dict[str, list[dict]] = defaultdict(list)
    for r in density:
        by[r["commodity"]].append(r)
    rows = []
    for c, group in by.items():
        rows.append({
            "commodity": c, "series": len(group),
            f"records>={min_records}": sum(r["records"] >= min_records for r in group),
            f"staleness<={max_staleness}": sum(r["staleness"] <= max_staleness for r in group),
            "both": sum(r["records"] >= min_records and r["staleness"] <= max_staleness for r in group),
            "median_records": statistics.median(r["records"] for r in group),
            "median_share_recorded": statistics.median(r["share_recorded"] for r in group),
        })
    return sorted(rows, key=lambda r: -r["both"])


def coverage_strip(data: PreparedData, top: int = 30) -> tuple[list[str], list[str], list[list[int | None]]]:
    """Records per calendar year for the series with most records (None before the first record)."""
    ranked = sorted(data.series.values(), key=lambda s: -s.n_records)[:top]
    years = sorted({m // 12 for s in ranked for m in s.months})
    labels, matrix = [], []
    for s in ranked:
        labels.append(f"{s.market[:18]} | {s.commodity[:16]} | {s.key.pricetype[0]}")
        counts = Counter(m // 12 for m in s.months)
        matrix.append([counts.get(y, 0) if s.first_month // 12 <= y <= s.last_month // 12 else None for y in years])
    return labels, [str(y) for y in years], matrix


def market_price_levels(data: PreparedData, commodity: str, since: int) -> list[dict]:
    """Median price at each market relative to the median across markets, for recent records."""
    per: dict[str, list[float]] = defaultdict(list)
    for s in data.series.values():
        if s.commodity == commodity and s.key.pricetype == "Retail":
            per[s.market].extend(v for m, v in s.values.items() if m >= since)
    med = {m: statistics.median(v) for m, v in per.items() if len(v) >= 6}
    if not med:
        return []
    overall = statistics.median(med.values())
    return sorted(({"market": m, "median_price": v, "relative_to_median": v / overall, "records": len(per[m])}
                   for m, v in med.items()), key=lambda r: r["relative_to_median"])


def seasonal_stability(sp: dict, min_months: int = 9) -> list[dict]:
    """For each year, the correlation between that year's monthly profile and the average
    profile of all other years (leave-one-year-out). Values near 1 mean the seasonal pattern
    repeats; values near 0 or below mean it does not."""
    out = []
    years = sp["by_year"]
    for y, prof in years.items():
        months = [c for c in range(12) if prof[c] is not None]
        if len(months) < min_months:
            continue
        other = []
        for c in months:
            vals = [p[c] for yy, p in years.items() if yy != y and p[c] is not None]
            other.append(statistics.mean(vals) if vals else None)
        pairs = [(prof[c], o) for c, o in zip(months, other) if o is not None]
        if len(pairs) < min_months:
            continue
        a, b = [p[0] for p in pairs], [p[1] for p in pairs]
        ma, mb = statistics.mean(a), statistics.mean(b)
        sa = math.sqrt(sum((x - ma) ** 2 for x in a))
        sb = math.sqrt(sum((x - mb) ** 2 for x in b))
        if sa and sb:
            out.append({"year": y, "correlation": sum((x - ma) * (z - mb) for x, z in zip(a, b)) / (sa * sb)})
    return out
