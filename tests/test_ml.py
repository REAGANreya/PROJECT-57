import math
import random
import tempfile
import unittest
from pathlib import Path

from project57.data.series import SeriesKey, build_series
from project57.evaluation.cases import ForecastCase, build_forecast_cases
from project57.evaluation.leakage import LeakageError
from project57.ml.analysis import (
    PRIMARY_BASELINES, load_predictions, metrics_table, prediction_columns, primary_set,
    reliability_by_commodity, skill_table,
)
from project57.ml.features import FeatureBuilder, MarketInfo, build_dataset
from project57.ml.linear import Lasso, LinearRegression, RidgeRegression, StandardScaler
from project57.ml.trees import (
    Binner, DecisionTreeRegressor, ExtraTreesRegressor, GradientBoostingRegressor, RandomForestRegressor,
)

from .helpers import DEFAULT_CONFIG, RAW_CSV, month, monthly_series_records


def synthetic_series(n_months=48, seed=3):
    """Two commodities in one market: 'Maize' (id 51) and 'Maize (white)' (id 52), seasonal + trend + noise."""
    rng = random.Random(seed)
    recs = []
    for cid, name, base in ((51, "Maize", 800.0), (52, "Maize (white)", 1200.0)):
        prices = {}
        for i in range(n_months):
            m = month(2018, 1) + i
            prices[m] = base * math.exp(0.004 * i + 0.1 * math.sin(2 * math.pi * (m % 12) / 12) + rng.gauss(0, 0.03))
        recs += monthly_series_records(prices, commodity=name, commodity_id=cid)
    for i, r in enumerate(recs, start=1):
        object.__setattr__(r, "row", i)
    return build_series(recs)


def make_builder(series, **kw):
    info = {263: MarketInfo(2.23, 32.91, False)}
    return FeatureBuilder(series, info, [51, 52], **kw)


class FeatureTests(unittest.TestCase):
    def setUp(self):
        self.series = synthetic_series()
        self.builder = make_builder(self.series)
        self.key = next(k for k in self.series if k.commodity_id == 52)
        self.s = self.series[self.key]

    def case(self, origin, lead, key=None):
        key = key or self.key
        s = self.series[key]
        target = origin + lead
        return ForecastCase(key, origin, target, lead, s.values[target])

    def test_feature_names_unique_and_exclude_usdprice(self):
        names = self.builder.names
        self.assertEqual(len(names), len(set(names)))
        self.assertFalse(any("usd" in n.lower() for n in names))
        self.assertNotIn("price", names)

    def test_features_do_not_depend_on_records_after_the_origin(self):
        import copy
        origin = month(2020, 6)
        for lead in (1, 6, 12):
            case = self.case(origin, lead)
            before = self.builder.features(case)
            altered = copy.deepcopy(self.series)
            for s in altered.values():
                s.values = {m: (v * 97.0 if m > origin else v) for m, v in s.values.items()}
                s._months = None
            after = make_builder(altered).features(case)
            self.assertEqual(before, after, f"lead {lead}")

    def test_target_is_log_ratio_to_latest_record_and_back_transform(self):
        case = self.case(month(2020, 6), 3)
        last = self.s.values[month(2020, 6)]
        self.assertAlmostEqual(self.builder.target(case), math.log(case.actual / last))
        price, clipped = self.builder.to_price(last, self.builder.target(case))
        self.assertAlmostEqual(price, case.actual)
        self.assertFalse(clipped)
        price, clipped = self.builder.to_price(100.0, 9.0, clip=2.5)
        self.assertTrue(clipped)
        self.assertAlmostEqual(price, 100.0 * math.exp(2.5))

    def test_maize_and_maize_white_have_different_identity_features(self):
        k_maize = next(k for k in self.series if k.commodity_id == 51)
        a = self.builder.features(self.case(month(2020, 6), 3, k_maize))
        b = self.builder.features(self.case(month(2020, 6), 3, self.key))
        self.assertEqual((a["commodity_51"], a["commodity_52"]), (1.0, 0.0))
        self.assertEqual((b["commodity_51"], b["commodity_52"]), (0.0, 1.0))

    def test_missing_history_is_flagged_not_invented(self):
        recs = monthly_series_records({month(2020, 1) + i: 100.0 + i for i in range(10)})
        series = build_series(recs)
        key = next(iter(series))
        builder = FeatureBuilder(series, {263: MarketInfo(2.23, 32.91, False)}, [51], groups=["history", "same_month"])
        s = series[key]
        origin = s.last_month - 1
        f = builder.features(ForecastCase(key, origin, origin + 1, 1, s.values[origin + 1]))
        self.assertEqual((f["chg_12"], f["has_chg_12"]), (0.0, 0.0))     # no record 12 months before
        self.assertEqual(f["sm_years"], 0.0)

    def test_same_month_feature_uses_only_allowed_years(self):
        origin = month(2020, 6)
        f = self.builder.features(self.case(origin, 3))
        self.assertGreaterEqual(f["sm_years"], 1.0)
        lead_far = self.builder.features(self.case(month(2019, 12), 12))
        self.assertGreaterEqual(lead_far["sm_years"], 0.0)

    def test_unknown_group_rejected(self):
        with self.assertRaises(ValueError):
            make_builder(self.series, groups=["nonsense"])

    def test_dataset_shapes(self):
        cases = build_forecast_cases(self.series, (1, 6), month(2020, 1), month(2020, 12), 12)
        ds = build_dataset(self.builder, cases)
        self.assertEqual(len(ds.X), len(cases))
        self.assertTrue(all(len(r) == len(ds.names) for r in ds.X))
        self.assertTrue(all(math.isfinite(v) for r in ds.X for v in r))


class LinearModelTests(unittest.TestCase):
    def setUp(self):
        rng = random.Random(0)
        self.X = [[rng.gauss(0, 1), rng.gauss(0, 2), rng.gauss(0, 1)] for _ in range(600)]
        self.y = [1.5 + 2.0 * a - 1.0 * b + 0.0 * c for a, b, c in self.X]

    def test_ridge_recovers_known_coefficients(self):
        m = RidgeRegression(alpha=1e-10).fit(self.X, self.y)
        pred = m.predict([[1.0, 0.0, 5.0], [0.0, 1.0, -3.0]])
        self.assertAlmostEqual(pred[0], 3.5, places=4)
        self.assertAlmostEqual(pred[1], 0.5, places=4)

    def test_ols_handles_collinear_indicators(self):
        X = [[1.0, 0.0] if i % 2 else [0.0, 1.0] for i in range(100)]   # indicators sum to 1
        y = [5.0 if row[0] else 2.0 for row in X]
        pred = LinearRegression().fit(X, y).predict([[1.0, 0.0], [0.0, 1.0]])
        self.assertAlmostEqual(pred[0], 5.0, places=3)
        self.assertAlmostEqual(pred[1], 2.0, places=3)

    def test_lasso_zeroes_irrelevant_feature(self):
        m = Lasso(alpha=0.05).fit(self.X, self.y)
        self.assertEqual(m.coef_[2], 0.0)
        self.assertNotEqual(m.coef_[0], 0.0)

    def test_scaler_uses_training_statistics_only(self):
        train = [[1.0], [3.0]]
        scaler = StandardScaler().fit([[r[0] for r in train]])
        self.assertAlmostEqual(scaler.mean_[0], 2.0)
        other = scaler.transform_row([100.0])             # applying it to other data does not change it
        self.assertAlmostEqual(scaler.mean_[0], 2.0)
        self.assertAlmostEqual(other[0], 98.0)


class TreeModelTests(unittest.TestCase):
    def setUp(self):
        rng = random.Random(1)
        self.X = [[rng.random(), rng.random(), float(rng.randint(0, 1))] for _ in range(1500)]
        self.y = [(3.0 if x[0] > 0.5 else 0.0) + 2 * x[1] + x[2] + rng.gauss(0, 0.1) for x in self.X]
        self.train, self.test = (self.X[:1100], self.y[:1100]), (self.X[1100:], self.y[1100:])

    def mse(self, model):
        p = model.fit(*self.train).predict(self.test[0])
        return sum((a - b) ** 2 for a, b in zip(p, self.test[1])) / len(p)

    def test_tree_fits_a_step_function_exactly(self):
        X = [[float(i)] for i in range(200)]
        y = [0.0 if i < 100 else 5.0 for i in range(200)]
        m = DecisionTreeRegressor(max_depth=2, min_samples_leaf=5).fit(X, y)
        self.assertEqual(m.predict([[10.0], [150.0]]), [0.0, 5.0])

    def test_ensembles_beat_the_mean_predictor_on_nonlinear_data(self):
        variance = sum((a - sum(self.train[1]) / 1100) ** 2 for a in self.test[1]) / len(self.test[1])
        for model in (DecisionTreeRegressor(6, 20), RandomForestRegressor(20, 8, 10, 0.67),
                      ExtraTreesRegressor(20, 8, 10, 1.0), GradientBoostingRegressor(40, 0.1, 3, 20, 0.8, 1.0)):
            self.assertLess(self.mse(model), variance * 0.15, type(model).__name__)

    def test_same_seed_gives_same_predictions(self):
        a = RandomForestRegressor(10, 6, 10, 0.67, random_state=4).fit(*self.train).predict(self.test[0][:50])
        b = RandomForestRegressor(10, 6, 10, 0.67, random_state=4).fit(*self.train).predict(self.test[0][:50])
        self.assertEqual(a, b)
        g1 = GradientBoostingRegressor(10, random_state=2).fit(*self.train).predict(self.test[0][:50])
        g2 = GradientBoostingRegressor(10, random_state=2).fit(*self.train).predict(self.test[0][:50])
        self.assertEqual(g1, g2)

    def test_importance_identifies_the_informative_feature(self):
        m = RandomForestRegressor(20, 6, 10, 1.0).fit(*self.train)
        self.assertEqual(max(range(3), key=lambda j: m.feature_importances_[j]), 0)

    def test_bin_edges_come_from_training_data_only(self):
        cols = [[float(i) for i in range(100)]]
        binner = Binner(8).fit(cols)
        edges = [list(e) for e in binner.edges_]
        binner.transform_columns([[1e9, -1e9]])           # unseen values do not alter fitted edges
        self.assertEqual(edges, binner.edges_)

    def test_parallel_forest_matches_serial(self):
        a = RandomForestRegressor(6, 5, 10, 0.67, n_jobs=1, random_state=1).fit(*self.train).predict(self.test[0][:30])
        b = RandomForestRegressor(6, 5, 10, 0.67, n_jobs=2, random_state=1).fit(*self.train).predict(self.test[0][:30])
        self.assertEqual(a, b)


def prediction_rows(model_better: bool, n=600):
    rng = random.Random(5)
    rows = []
    for i in range(n):
        actual = 1000.0 + rng.gauss(0, 100)
        naive = actual + rng.gauss(0, 120)
        model = actual + rng.gauss(0, 60 if model_better else 120)
        rows.append({
            "market_id": i % 12, "commodity_id": 1, "pricetype": "Retail", "market": f"M{i % 12}", "district": "D",
            "commodity": "Beans" if i % 2 else "Millet", "origin": 0, "target": 1, "lead": 1 + i % 24,
            "n_records": 30 + i % 80, "staleness": i % 5, "actual": actual, "anchor": naive, "scale": 100.0,
            "p_naive_last": naive, "p_seasonal_naive": actual + rng.gauss(0, 150),
            "p_same_month_mean": actual + rng.gauss(0, 150), "p_seasonal_naive_yoy_adjusted": None, "p_ridge": model,
        })
    return rows


class AnalysisTests(unittest.TestCase):
    def test_metrics_table_groups(self):
        rows = prediction_rows(True)
        table = metrics_table(rows, ["p_naive_last", "p_ridge"], "commodity")
        self.assertEqual({t["commodity"] for t in table}, {"Beans", "Millet"})
        self.assertTrue(all(t["n"] == 300 for t in table))

    def test_skill_verdicts(self):
        base = [f"p_{b}" for b in PRIMARY_BASELINES]
        better = skill_table(prediction_rows(True), ["p_ridge"], base, "all", boot=100)[0]
        worse_or_similar = skill_table(prediction_rows(False), ["p_ridge"], base, "all", boot=100)[0]
        self.assertEqual(better["verdict"], "better")
        self.assertLess(better["ratio"], 1.0)
        self.assertNotEqual(worse_or_similar["verdict"], "better")

    def test_limited_evidence_label(self):
        base = [f"p_{b}" for b in PRIMARY_BASELINES]
        out = reliability_by_commodity(prediction_rows(True, 200), "p_ridge", base, min_cases=500, boot=50)
        self.assertTrue(all(o["assessment"] == "limited evidence" for o in out))

    def test_primary_set_requires_primary_baselines(self):
        rows = prediction_rows(True, 10)
        rows[0]["p_naive_last"] = None
        self.assertEqual(len(primary_set(rows)), 9)


@unittest.skipUnless(RAW_CSV.exists(), "raw dataset not present")
class SmallExperimentTests(unittest.TestCase):
    def test_tiny_end_to_end_run_is_chronological_and_cached(self):
        import copy, json
        from project57.config import parse_config
        from project57.data.prepare import prepare
        from project57.ml.experiment import PREDICTIONS_FILE, run_experiment
        with open(DEFAULT_CONFIG, encoding="utf-8") as handle:
            raw = json.load(handle)
        ml = raw["ml"]
        ml.update(train_sample=800, n_jobs=2)
        ml["models"] = {"ridge": {"alphas": [0.01, 1.0]}, "decision_tree": {"max_depth": 3, "min_samples_leaf": 30}}
        cfg = parse_config(raw)
        data = prepare(cfg, DEFAULT_CONFIG.parents[1])
        with tempfile.TemporaryDirectory() as d:
            messages = []
            summary = run_experiment(data, cfg, d, progress=messages.append)
            rows = load_predictions(Path(d) / PREDICTIONS_FILE)
            self.assertEqual(len(rows), summary["n_validation_cases"])
            baselines, models = prediction_columns(rows)
            self.assertEqual([m[2:] for m in models], ["ridge", "decision_tree"])
            self.assertTrue(all(r["p_ridge"] > 0 for r in rows))
            # every case is predicted by a model whose cutoff is not after the origin
            from project57.timeutil import parse_month
            cutoffs = [parse_month(c) for c in ml["cutoffs"]]
            self.assertTrue(all(r["origin"] >= cutoffs[0] for r in rows))
            again = run_experiment(data, cfg, d, progress=messages.append)
            self.assertTrue(any("cached" in m for m in messages))
            self.assertEqual(again["n_validation_cases"], summary["n_validation_cases"])


class ScorecardTests(unittest.TestCase):
    def test_scorecard_counts_commodities(self):
        from project57.ml.analysis import scorecard
        rows = prediction_rows(True, 1200)
        base = [f"p_{b}" for b in PRIMARY_BASELINES]
        card = scorecard(rows, ["p_ridge"], base, {"ridge": 1.5}, boot=60)[0]
        self.assertEqual(card["commodities_assessed"], 2)
        self.assertEqual(card["commodities_better"], 2)
        self.assertEqual(card["fit_seconds"], 1.5)
