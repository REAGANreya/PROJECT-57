import math
import unittest

from project57.config import ConfigError, Periods, load_config, parse_config
from project57.data.series import Series, SeriesKey, build_series
from project57.evaluation import metrics
from project57.evaluation.baselines import (
    carry_previous, linear_interpolation_log, naive_last, same_month_mean,
    seasonal_naive, seasonal_naive_yoy_adjusted,
)
from project57.evaluation.cases import build_forecast_cases, build_masked_cases
from project57.evaluation.leakage import (
    HistoryView, LeakageError, assert_features_allowed, assert_homogeneous,
    future_invariance_violations, masked_invariance_violations,
)
from project57.evaluation.splits import (
    assert_fold_chronology, assert_period_order, period_bounds, period_of,
    rolling_origin_folds, rolling_origins, training_cases_for_origin,
)

from .helpers import DEFAULT_CONFIG, RAW_CSV, month, monthly_series_records


def make_series(prices: dict[int, float], **overrides) -> Series:
    return next(iter(build_series(monthly_series_records(prices, **overrides)).values()))


def two_years(base_year=2020):
    """24 consecutive months of a deterministic price: 100 + month number."""
    return {month(base_year, 1) + i: 100.0 + i for i in range(24)}


class MetricTests(unittest.TestCase):
    def test_known_values(self):
        a, p = [10.0, 20.0, 30.0], [12.0, 18.0, 33.0]
        self.assertAlmostEqual(metrics.mae(a, p), (2 + 2 + 3) / 3)
        self.assertAlmostEqual(metrics.rmse(a, p), math.sqrt((4 + 4 + 9) / 3))
        self.assertAlmostEqual(metrics.bias(a, p), (2 - 2 + 3) / 3)
        self.assertAlmostEqual(metrics.r2(a, p), 1 - 17 / 200)

    def test_r2_undefined_for_constant_actuals(self):
        self.assertIsNone(metrics.r2([5.0, 5.0], [4.0, 6.0]))
        self.assertIsNone(metrics.r2([5.0], [4.0]))

    def test_mase_skips_missing_scale(self):
        self.assertAlmostEqual(metrics.mase([2.0, 4.0, 9.0], [1.0, 2.0, None]), 2.0)
        self.assertIsNone(metrics.mase([1.0], [None]))

    def test_summarize_empty(self):
        self.assertEqual(metrics.summarize([], []), {"n": 0})


class BaselineTests(unittest.TestCase):
    def setUp(self):
        self.s = make_series(two_years())
        self.origin = month(2021, 6)          # last of the 18 months so far: price 100 + 17
        self.view = HistoryView(self.s, upper=self.origin)

    def test_naive_last(self):
        self.assertEqual(naive_last(self.view, month(2021, 9)), 117.0)

    def test_seasonal_naive_uses_same_month_of_earlier_year(self):
        target = month(2021, 9)               # same month one year earlier: 2020-09 -> 108
        self.assertEqual(seasonal_naive(self.view, target), 108.0)

    def test_seasonal_naive_does_not_use_months_after_origin(self):
        target = month(2021, 12)              # one year earlier is 2020-12 (<= origin): fine
        self.assertEqual(seasonal_naive(self.view, target), 111.0)
        later = month(2022, 8)                # 2021-08 is after the origin: must fall back to 2020-08
        self.assertEqual(seasonal_naive(self.view, later, 3), 107.0)

    def test_same_month_mean_is_geometric(self):
        s = make_series({month(2018, 3): 100.0, month(2019, 3): 400.0, month(2020, 1): 1.0})
        view = HistoryView(s, upper=month(2020, 1))
        self.assertAlmostEqual(same_month_mean(view, month(2020, 3), 3), 200.0)

    def test_yoy_adjusted(self):
        # last = 2021-06 (117); a year before = 2020-06 (105); same month as target 2020-09 = 108
        self.assertAlmostEqual(seasonal_naive_yoy_adjusted(self.view, month(2021, 9), 3), 108.0 * 117.0 / 105.0)

    def test_returns_none_without_basis(self):
        s = make_series({month(2021, 1): 10.0})
        view = HistoryView(s, upper=month(2021, 1))
        self.assertIsNone(seasonal_naive(view, month(2021, 6)))
        self.assertIsNone(naive_last(HistoryView(s, upper=month(2020, 6)), month(2021, 1)))

    def test_interpolation_and_carry_previous(self):
        s = make_series({month(2020, 1): 100.0, month(2020, 2): 999.0, month(2020, 3): 400.0})
        view = HistoryView(s, hidden={month(2020, 2)})
        self.assertAlmostEqual(linear_interpolation_log(view, month(2020, 2)), 200.0)   # geometric midpoint
        self.assertEqual(carry_previous(view, month(2020, 2)), 100.0)
        self.assertIsNone(linear_interpolation_log(view, month(2020, 4)))               # not bracketed


class LeakageTests(unittest.TestCase):
    def test_history_view_blocks_future_and_hidden_months(self):
        s = make_series(two_years())
        view = HistoryView(s, upper=month(2020, 6), hidden={month(2020, 3)})
        with self.assertRaises(LeakageError):
            view.value(month(2020, 7))
        with self.assertRaises(LeakageError):
            view.value(month(2020, 3))
        self.assertEqual(view.value(month(2020, 6)), 105.0)

    def test_usdprice_and_target_not_allowed_as_features(self):
        assert_features_allowed(["month", "lag_1", "market_id"])
        for bad in ("usdprice", "usd_lag_1", "price"):
            with self.assertRaises(LeakageError):
                assert_features_allowed([bad])

    def test_baselines_do_not_use_the_future(self):
        s = make_series(two_years())
        from project57.evaluation.baselines import FORECAST_BASELINES
        origin, target = month(2021, 6), month(2021, 9)
        bad = future_invariance_violations(FORECAST_BASELINES, s, origin, target, lambda fn, v: fn(v, target, 3))
        self.assertEqual(bad, [])

    def test_a_leaky_predictor_is_caught(self):
        s = make_series(two_years())
        origin, target = month(2021, 6), month(2021, 9)

        def leaky(view, target, years=3):
            return view._series.value(target)       # bypasses the view: reads the answer

        bad = future_invariance_violations({"leaky": leaky}, s, origin, target, lambda fn, v: fn(v, target))
        self.assertEqual(len(bad), 1)

    def test_hidden_months_do_not_influence_masked_baselines(self):
        from project57.evaluation.baselines import MASKED_BASELINES
        s = make_series(two_years())
        hidden = frozenset({month(2020, 5), month(2020, 6)})
        bad = masked_invariance_violations(MASKED_BASELINES, s, hidden, lambda fn, v: fn(v, month(2020, 5)))
        self.assertEqual(bad, [])

    def test_series_homogeneity(self):
        s = make_series(two_years())
        assert_homogeneous({s.key: s})
        with self.assertRaises(LeakageError):
            assert_homogeneous({SeriesKey(1, 2, "Retail"): s})


class SplitAndCaseTests(unittest.TestCase):
    periods = Periods(train_end=month(2020, 12), validation_end=month(2021, 6), test_end=month(2021, 12))

    def test_period_labels_and_bounds(self):
        self.assertEqual(period_of(month(2020, 12), self.periods), "train")
        self.assertEqual(period_of(month(2021, 1), self.periods), "validation")
        self.assertEqual(period_of(month(2021, 7), self.periods), "test")
        self.assertEqual(period_of(month(2022, 1), self.periods), "after")
        self.assertEqual(period_bounds("validation", self.periods), (month(2021, 1), month(2021, 6)))

    def test_period_order_guard(self):
        assert_period_order(month(2020, 12), month(2021, 1))
        with self.assertRaises(LeakageError):
            assert_period_order(month(2020, 12), month(2020, 12))

    def test_forecast_cases_use_recorded_targets_and_enough_history(self):
        s = make_series(two_years())
        series = {s.key: s}
        cases = build_forecast_cases(series, (1, 3), month(2021, 6), month(2021, 12), 12)
        self.assertTrue(cases)
        for c in cases:
            self.assertEqual(c.target_month - c.origin, c.lead)
            self.assertEqual(c.actual, s.values[c.target_month])              # actual, never invented
            self.assertGreaterEqual(s.count_at_or_before(c.origin), 12)

    def test_rolling_folds_never_train_on_the_future(self):
        s = make_series(two_years())
        cases = build_forecast_cases({s.key: s}, (1, 2, 3), month(2020, 6), month(2021, 12), 3)
        origins = rolling_origins(month(2021, 1), month(2021, 6))
        folds = list(rolling_origin_folds(cases, origins))
        self.assertEqual(len(folds), 6)
        for origin, train, evaluate in folds:
            self.assertTrue(all(c.target_month <= origin for c in train))
            self.assertTrue(all(c.target_month > origin and c.origin == origin for c in evaluate))

    def test_fold_check_detects_a_leak(self):
        s = make_series(two_years())
        cases = build_forecast_cases({s.key: s}, (1, 6), month(2020, 6), month(2021, 12), 3)
        leaky_train = [c for c in cases if c.target_month > month(2021, 3)]
        with self.assertRaises(LeakageError):
            assert_fold_chronology(leaky_train, [], month(2021, 3))
        self.assertEqual(training_cases_for_origin(cases, month(2020, 6))[-1].target_month, month(2020, 6))

    def test_masked_cases_hide_the_target_group_and_are_bracketed(self):
        retail = monthly_series_records(two_years())
        wholesale = monthly_series_records(two_years(), pricetype="Wholesale")
        white = monthly_series_records(two_years(), commodity="Maize (white)", commodity_id=52)
        series = build_series(retail + wholesale + white)
        family = {"Maize": "maize_family", "Maize (white)": "maize_family"}
        cases = build_masked_cases(series, (2,), 1, month(2020, 1), month(2021, 12), family, seed=1)
        self.assertTrue(cases)
        c = cases[0]
        hidden_keys = {k for k, _ in c.hidden}
        self.assertEqual(len(hidden_keys), 3)                     # Retail, Wholesale and the maize family partner
        s = series[c.key]
        self.assertTrue(s.first_month < c.month < s.last_month)
        self.assertEqual(c.actual, s.values[c.month])
        again = build_masked_cases(series, (2,), 1, month(2020, 1), month(2021, 12), family, seed=1)
        self.assertEqual(cases, again)                             # reproducible


class ConfigTests(unittest.TestCase):
    def test_default_config_loads_and_hash_is_stable(self):
        a, b = load_config(DEFAULT_CONFIG), load_config(DEFAULT_CONFIG)
        self.assertEqual(a.sha256, b.sha256)
        self.assertEqual(a.exclude_categories, ("non-food",))
        self.assertEqual(max(a.leads), 24)
        self.assertEqual(a.group_families["Maize"], a.group_families["Maize (white)"])

    def test_invalid_config_rejected(self):
        import copy, json
        with open(DEFAULT_CONFIG, encoding="utf-8") as handle:
            raw = json.load(handle)
        bad = copy.deepcopy(raw); bad["splits"]["train_end"] = "2026-01"
        with self.assertRaises(ConfigError):
            parse_config(bad)
        bad = copy.deepcopy(raw); del bad["anomaly"]
        with self.assertRaises(ConfigError):
            parse_config(bad)
        bad = copy.deepcopy(raw); bad["forecast_eval"]["periods"] = ["train"]
        with self.assertRaises(ConfigError):
            parse_config(bad)


@unittest.skipUnless(RAW_CSV.exists(), "raw dataset not present")
class EndToEndTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from project57.data.prepare import prepare
        cls.cfg = load_config(DEFAULT_CONFIG)
        cls.data = prepare(cls.cfg, base_dir=DEFAULT_CONFIG.parents[1])

    def test_raw_dataset_matches_recorded_checksum(self):
        self.assertEqual(self.data.data_sha256, self.cfg.expected_sha256)

    def test_test_period_is_protected(self):
        from project57.evaluation.runner import run_forecast_baselines, run_masked_baselines
        with self.assertRaises(LeakageError):
            run_forecast_baselines(self.data, self.cfg, "test")
        with self.assertRaises(LeakageError):
            run_masked_baselines(self.data, self.cfg, "test")

    def test_forecast_baselines_run_with_no_leakage_violations(self):
        from project57.evaluation.runner import run_forecast_baselines
        result = run_forecast_baselines(self.data, self.cfg, "validation")
        self.assertGreater(result["n_cases"], 0)
        self.assertEqual(result["self_check"]["violations"], 0)
        leads = {r["lead"] for r in result["tables"]["by_lead"]}
        self.assertEqual(leads, set(self.cfg.leads))

    def test_masked_baselines_run_with_no_leakage_violations(self):
        from project57.evaluation.runner import run_masked_baselines
        result = run_masked_baselines(self.data, self.cfg, "validation")
        self.assertGreater(result["n_cases"], 0)
        self.assertEqual(result["self_check"]["violations"], 0)

    def test_maize_and_retail_wholesale_kept_separate(self):
        commodities = {s.commodity for s in self.data.series.values()}
        self.assertTrue({"Maize", "Maize (white)"} <= commodities)
        self.assertEqual({k.pricetype for k in self.data.series}, {"Retail", "Wholesale"})
        units = {s.unit for s in self.data.series.values()}
        self.assertEqual(units, {"KG", "L"})
