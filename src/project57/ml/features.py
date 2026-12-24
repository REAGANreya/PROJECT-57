"""Feature engineering for monthly price forecasting.

Every feature for a case (series, origin O, target month T, lead k = T - O) is computed
from records dated at or before the origin, plus facts about the target month that are
known in advance (its calendar month and the lead). The target price itself and `usdprice`
are never used. Different commodities, markets and price types are not mixed blindly: the
commodity is one-hot encoded (so `Maize` and `Maize (white)` have separate indicators),
price type is an indicator, and the target is a log ratio, which removes the unit and
price level so pooled training across series is meaningful.

Missing values are never filled with invented prices: a missing change or window feature
is set to 0 together with an explicit `has_*` indicator.
"""

from __future__ import annotations

import math
from bisect import bisect_right
from dataclasses import dataclass
from typing import Iterable

from ..data.loading import PriceRecord
from ..data.series import Series, SeriesKey
from ..evaluation.cases import ForecastCase
from ..evaluation.leakage import HistoryView, assert_features_allowed

ALL_GROUPS = (
    "calendar", "position", "history", "rolling", "trend", "same_month",
    "seasonal_profile", "density", "identity", "time_index",
)
DEFAULT_GROUPS = (
    "calendar", "position", "history", "rolling", "trend", "same_month",
    "seasonal_profile", "density", "identity",
)
CHANGE_LAGS = (1, 3, 6, 12)
ROLL_WINDOWS = (3, 6, 12)
REFUGEE_TEXT = "(refugee settlement)"


@dataclass(frozen=True)
class MarketInfo:
    latitude: float
    longitude: float
    is_refugee: bool


def market_info_from_records(records: Iterable[PriceRecord]) -> dict[int, MarketInfo]:
    out: dict[int, MarketInfo] = {}
    for r in records:
        out.setdefault(r.market_id, MarketInfo(r.latitude, r.longitude, REFUGEE_TEXT in r.market))
    return out


def _slope(points: list[tuple[int, float]]) -> float:
    n = len(points)
    mx = sum(p[0] for p in points) / n
    my = sum(p[1] for p in points) / n
    den = sum((p[0] - mx) ** 2 for p in points)
    return sum((p[0] - mx) * (p[1] - my) for p in points) / den if den else 0.0


def _std(values: list[float]) -> float:
    if len(values) < 2:
        return 0.0
    mean = sum(values) / len(values)
    return math.sqrt(sum((v - mean) ** 2 for v in values) / (len(values) - 1))


class FeatureBuilder:
    def __init__(
        self,
        series_map: dict[SeriesKey, Series],
        market_info: dict[int, MarketInfo],
        commodity_ids: list[int],
        groups: Iterable[str] = DEFAULT_GROUPS,
        seasonal_years: int = 5,
        same_month_years: int = 3,
        target_mode: str = "ratio_last",
    ):
        groups = tuple(groups)
        unknown = set(groups) - set(ALL_GROUPS)
        if unknown:
            raise ValueError(f"unknown feature groups: {sorted(unknown)}")
        if target_mode not in ("ratio_last", "level_log"):
            raise ValueError("target_mode must be 'ratio_last' or 'level_log'")
        self.series_map = series_map
        self.market_info = market_info
        self.commodity_ids = sorted(commodity_ids)
        self.groups = groups
        self.seasonal_years = seasonal_years
        self.same_month_years = same_month_years
        self.target_mode = target_mode
        self._logs: dict[SeriesKey, dict[int, float]] = {}
        self._dev: dict[SeriesKey, dict[int, list[tuple[int, float]]]] = {}
        self._origin_cache: dict[tuple[SeriesKey, int], dict] = {}
        self.names = self._names()
        assert_features_allowed(self.names)

    # ------------------------------------------------------------------ names
    def _names(self) -> list[str]:
        n: list[str] = []
        g = self.groups
        if "calendar" in g:
            n += ["month_sin", "month_cos"]
        if "position" in g:
            n += ["lead", "staleness", "log_last"]
        if "history" in g:
            for d in CHANGE_LAGS:
                n += [f"chg_{d}", f"has_chg_{d}"]
        if "rolling" in g:
            for w in ROLL_WINDOWS:
                n += [f"mean_rel_{w}", f"std_{w}"]
        if "trend" in g:
            n += ["trend_12", "has_trend_12", "trend_projection"]
        if "same_month" in g:
            n += ["sm_rel_latest", "sm_rel_mean", "sm_years", "py_move", "has_py_move"]
        if "seasonal_profile" in g:
            n += ["seas_target", "seas_delta", "seas_n"]
        if "density" in g:
            n += ["n_records", "density_12", "density_24", "months_since_first"]
        if "identity" in g:
            n += [f"commodity_{cid}" for cid in self.commodity_ids]
            n += ["is_wholesale", "is_refugee_settlement", "latitude", "longitude"]
        if "time_index" in g:
            n += ["time_index"]
        return n

    # ------------------------------------------------------ per-series caches
    def _series_logs(self, key: SeriesKey) -> dict[int, float]:
        if key not in self._logs:
            s = self.series_map[key]
            self._logs[key] = {m: math.log(v) for m, v in s.values.items()}
        return self._logs[key]

    def _series_dev(self, key: SeriesKey) -> dict[int, list[tuple[int, float]]]:
        """Seasonal deviation of each record from the mean of its own trailing 12 months
        (inclusive, at least 6 records). It uses only records at or before that month, so
        reading it for any month at or before the origin is leak-free."""
        if key not in self._dev:
            logs = self._series_logs(key)
            by_cal: dict[int, list[tuple[int, float]]] = {c: [] for c in range(12)}
            for m in sorted(logs):
                window = [logs[x] for x in range(m - 11, m + 1) if x in logs]
                if len(window) >= 6:
                    by_cal[m % 12].append((m, logs[m] - sum(window) / len(window)))
            self._dev[key] = by_cal
        return self._dev[key]

    # ------------------------------------------------------ origin-level part
    def _origin(self, key: SeriesKey, origin: int) -> dict:
        cache_key = (key, origin)
        cached = self._origin_cache.get(cache_key)
        if cached is not None:
            return cached
        s = self.series_map[key]
        view = HistoryView(s, upper=origin)
        last = view.last_record_month()
        last_log = math.log(view.value(last))
        f: dict[str, float] = {"last": last, "last_log": last_log, "last_price": view.value(last),
                               "staleness": origin - last, "n_records": view.n_visible}
        for d in CHANGE_LAGS:
            v = view.value(last - d)
            f[f"chg_{d}"] = last_log - math.log(v) if v is not None else 0.0
            f[f"has_chg_{d}"] = 0.0 if v is None else 1.0
        window_logs: dict[int, list[tuple[int, float]]] = {}
        for w in (*ROLL_WINDOWS, 24):
            pts = []
            for m in range(last - w + 1, last + 1):
                v = view.value(m)
                if v is not None:
                    pts.append((m, math.log(v)))
            window_logs[w] = pts
        for w in ROLL_WINDOWS:
            vals = [p[1] for p in window_logs[w]]
            f[f"mean_rel_{w}"] = sum(vals) / len(vals) - last_log
            f[f"std_{w}"] = _std(vals)
        f["density_12"] = len(window_logs[12]) / 12.0
        f["density_24"] = len(window_logs[24]) / 24.0
        pts12 = window_logs[12]
        f["has_trend_12"] = 1.0 if len(pts12) >= 4 else 0.0
        f["trend_12"] = _slope(pts12) if len(pts12) >= 4 else 0.0
        f["months_since_first"] = origin - s.first_month
        # Seasonal profile: mean deviation per calendar month from records at or before the origin
        dev = self._series_dev(key)
        profile = []
        for c in range(12):
            entries = dev[c]
            i = bisect_right(entries, (origin, float("inf")))
            recent = [d for _, d in entries[max(0, i - self.seasonal_years): i]]
            profile.append((sum(recent) / len(recent), len(recent)) if recent else (0.0, 0))
        f["profile"] = profile
        self._origin_cache[cache_key] = f
        return f

    # ----------------------------------------------------------------- rows
    def features(self, case: ForecastCase) -> dict[str, float]:
        key, origin, target = case.key, case.origin, case.target_month
        s = self.series_map[key]
        view = HistoryView(s, upper=origin)
        o = self._origin(key, origin)
        last, last_log = o["last"], o["last_log"]
        out: dict[str, float] = {}
        g = self.groups
        if "calendar" in g:
            angle = 2 * math.pi * (target % 12) / 12
            out["month_sin"], out["month_cos"] = math.sin(angle), math.cos(angle)
        if "position" in g:
            out["lead"], out["staleness"], out["log_last"] = float(case.lead), float(o["staleness"]), last_log
        if "history" in g:
            for d in CHANGE_LAGS:
                out[f"chg_{d}"], out[f"has_chg_{d}"] = o[f"chg_{d}"], o[f"has_chg_{d}"]
        if "rolling" in g:
            for w in ROLL_WINDOWS:
                out[f"mean_rel_{w}"], out[f"std_{w}"] = o[f"mean_rel_{w}"], o[f"std_{w}"]
        if "trend" in g:
            out["trend_12"], out["has_trend_12"] = o["trend_12"], o["has_trend_12"]
            out["trend_projection"] = o["trend_12"] * (target - last)
        if "same_month" in g:
            rels = []
            for j in range(1, self.same_month_years + 1):
                m = target - 12 * j
                if m <= origin:
                    v = view.value(m)
                    if v is not None:
                        rels.append(math.log(v) - last_log)
            out["sm_rel_latest"] = rels[0] if rels else 0.0
            out["sm_rel_mean"] = sum(rels) / len(rels) if rels else 0.0
            out["sm_years"] = float(len(rels))
            a, b = target - 12, last - 12
            va = view.value(a) if a <= origin else None
            vb = view.value(b)
            ok = va is not None and vb is not None
            out["py_move"] = math.log(va) - math.log(vb) if ok else 0.0
            out["has_py_move"] = 1.0 if ok else 0.0
        if "seasonal_profile" in g:
            prof_t, n_t = o["profile"][target % 12]
            prof_l, n_l = o["profile"][last % 12]
            out["seas_target"] = prof_t
            out["seas_delta"] = prof_t - prof_l if n_t and n_l else 0.0
            out["seas_n"] = float(min(n_t, n_l))
        if "density" in g:
            out["n_records"] = o["n_records"] / 100.0
            out["density_12"], out["density_24"] = o["density_12"], o["density_24"]
            out["months_since_first"] = o["months_since_first"] / 120.0
        if "identity" in g:
            for cid in self.commodity_ids:
                out[f"commodity_{cid}"] = 1.0 if key.commodity_id == cid else 0.0
            info = self.market_info[key.market_id]
            out["is_wholesale"] = 1.0 if key.pricetype == "Wholesale" else 0.0
            out["is_refugee_settlement"] = 1.0 if info.is_refugee else 0.0
            out["latitude"], out["longitude"] = info.latitude, info.longitude
        if "time_index" in g:
            out["time_index"] = (target - 2006 * 12) / 120.0
        return out

    def row(self, case: ForecastCase) -> list[float]:
        f = self.features(case)
        return [f[name] for name in self.names]

    def anchor(self, case: ForecastCase) -> float:
        """Price of the latest record at or before the origin (used to rescale predictions)."""
        return self._origin(case.key, case.origin)["last_price"]

    def target(self, case: ForecastCase) -> float:
        y = math.log(case.actual)
        return y - self._origin(case.key, case.origin)["last_log"] if self.target_mode == "ratio_last" else y

    def to_price(self, case_anchor: float, predicted: float, clip: float = 2.5) -> tuple[float, bool]:
        """Back-transform a model output to a price. Returns (price, was_clipped)."""
        if self.target_mode == "ratio_last":
            clipped = max(-clip, min(clip, predicted))
            return case_anchor * math.exp(clipped), clipped != predicted
        lo, hi = math.log(case_anchor) - clip, math.log(case_anchor) + clip
        clipped = max(lo, min(hi, predicted))
        return math.exp(clipped), clipped != predicted


@dataclass
class Dataset:
    names: list[str]
    X: list[list[float]]
    y: list[float]
    anchors: list[float]
    cases: list[ForecastCase]

    def __len__(self) -> int:
        return len(self.y)


def build_dataset(builder: FeatureBuilder, cases: list[ForecastCase]) -> Dataset:
    return Dataset(
        names=builder.names,
        X=[builder.row(c) for c in cases],
        y=[builder.target(c) for c in cases],
        anchors=[builder.anchor(c) for c in cases],
        cases=cases,
    )
