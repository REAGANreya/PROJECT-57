import tempfile
import unittest
from pathlib import Path

from project57.data.anomalies import drop_set, flag_anomalies
from project57.data.loading import DataIntegrityError, SchemaError, load_raw, sha256_file
from project57.data.scope import apply_scope
from project57.data.series import SeriesKey, build_series, catalog_rows, internal_gap_lengths
from project57.data.validation import validate_records
from project57.timeutil import format_month, parse_month

from .helpers import RAW_CSV, month, monthly_series_records, record, write_csv


class TimeUtilTests(unittest.TestCase):
    def test_roundtrip(self):
        self.assertEqual(format_month(parse_month("2026-07")), "2026-07")
        self.assertEqual(month(2021, 1) - month(2020, 12), 1)

    def test_rejects_bad_text(self):
        with self.assertRaises(ValueError):
            parse_month("2026-13")


class LoadingTests(unittest.TestCase):
    def test_roundtrip_and_checksum(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "x.csv"
            write_csv([record(1), record(2, mon=2)], p)
            self.assertEqual(len(load_raw(p, sha256_file(p), 2)), 2)
            with self.assertRaises(DataIntegrityError):
                load_raw(p, "0" * 64)
            with self.assertRaises(DataIntegrityError):
                load_raw(p, expected_rows=3)

    def test_schema_error(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "bad.csv"
            p.write_text("date,price\n2020-01-15,3\n", encoding="utf-8")
            with self.assertRaises(SchemaError):
                load_raw(p)

    def test_loading_does_not_modify_the_file(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "x.csv"
            write_csv([record(1)], p)
            before = sha256_file(p)
            load_raw(p)
            self.assertEqual(before, sha256_file(p))


class ValidationTests(unittest.TestCase):
    def test_clean_data_passes(self):
        report = validate_records([record(1), record(2, mon=2)])
        self.assertTrue(report.ok)
        self.assertIsNotNone(report.by_code("all_dates_on_day_15"))

    def test_detects_problems(self):
        recs = [
            record(1), record(2),                                  # duplicate series-month
            record(3, mon=3, price=-5.0),                          # non-positive price
            record(4, mon=4, unit="L"),                            # commodity with two units
            record(5, mon=5, pricetype="Weekly"),                  # unknown price type
            record(6, mon=6, market_id=999),                       # market with two ids
        ]
        report = validate_records(recs)
        self.assertFalse(report.ok)
        for code in ("duplicate_series_month", "non_positive_price", "inconsistent_commodity_to_unit",
                     "unknown_pricetype", "inconsistent_market_to_market_id"):
            self.assertIsNotNone(report.by_code(code), code)

    def test_flags_dates_not_on_the_15th(self):
        r = record(1)
        r = type(r)(**{**r.__dict__, "date": "2020-01-10"})
        self.assertIsNotNone(validate_records([r]).by_code("unexpected_day_of_month"))


class ScopeTests(unittest.TestCase):
    def setUp(self):
        self.recs = [
            record(1, commodity="Maize", commodity_id=51),
            record(2, commodity="Maize (white)", commodity_id=52),
            record(3, commodity="Maize", commodity_id=51, pricetype="Wholesale"),
            record(4, commodity="Hoe", commodity_id=900, category="non-food", unit="Unit"),
        ]

    def test_excludes_only_non_food_and_changes_nothing_else(self):
        kept, summary = apply_scope(self.recs, ("non-food",))
        self.assertEqual([r.row for r in kept], [1, 2, 3])
        self.assertIs(kept[0], self.recs[0])           # same unchanged objects
        self.assertEqual(summary.n_excluded, 1)

    def test_maize_stays_separate_and_price_types_stay_separate(self):
        kept, _ = apply_scope(self.recs, ("non-food",))
        series = build_series(kept)
        self.assertEqual(len(series), 3)
        self.assertEqual({s.commodity for s in series.values()}, {"Maize", "Maize (white)"})
        self.assertEqual({k.pricetype for k in series}, {"Retail", "Wholesale"})


class SeriesTests(unittest.TestCase):
    def test_missing_months_are_not_filled(self):
        recs = monthly_series_records({month(2020, 1): 10.0, month(2020, 4): 13.0})
        s = next(iter(build_series(recs).values()))
        self.assertEqual(s.n_records, 2)
        self.assertIsNone(s.value(month(2020, 2)))
        self.assertEqual(internal_gap_lengths(s), [2])

    def test_duplicate_month_in_series_is_an_error(self):
        with self.assertRaises(DataIntegrityError):
            build_series([record(1), record(2)])

    def test_last_at_or_before_and_catalog(self):
        recs = monthly_series_records({month(2020, 1): 1.0, month(2020, 3): 2.0})
        series = build_series(recs)
        s = next(iter(series.values()))
        self.assertEqual(s.last_at_or_before(month(2020, 2)), month(2020, 1))
        self.assertIsNone(s.last_at_or_before(month(2019, 12)))
        row = catalog_rows(series, month(2020, 6))[0]
        self.assertEqual((row["n_records"], row["missing_months_in_span"], row["staleness_months"]), (2, 1, 3))
        self.assertEqual(row["unit"], "KG")


class AnomalyTests(unittest.TestCase):
    def test_flags_jump_and_level_outlier_without_deleting(self):
        prices = {month(2020, i): 1000.0 for i in range(1, 9)}
        prices[month(2020, 5)] = 2.0
        series = build_series(monthly_series_records(prices))
        flags = flag_anomalies(series, jump_ratio=2.0, level_ratio=5.0)
        self.assertIn("level_outlier", {f.rule for f in flags})
        self.assertIn("jump", {f.rule for f in flags})
        self.assertTrue(all(f.status == "unresolved" for f in flags))
        s = next(iter(series.values()))
        self.assertEqual(s.value(month(2020, 5)), 2.0)           # still present
        key = next(iter(series))
        self.assertIn((key, month(2020, 5)), drop_set(flags))
        reduced = build_series(monthly_series_records(prices), drop_set(flags))
        self.assertIsNone(next(iter(reduced.values())).value(month(2020, 5)))


@unittest.skipUnless(RAW_CSV.exists(), "raw dataset not present")
class RealDataTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.records = load_raw(RAW_CSV)

    def test_shape(self):
        self.assertEqual(len(self.records), 31940)

    def test_validation_has_no_errors(self):
        self.assertTrue(validate_records(self.records).ok)

    def test_scope_numbers(self):
        kept, summary = apply_scope(self.records, ("non-food",))
        self.assertEqual((summary.n_in_scope, len(summary.in_scope_commodities)), (24169, 16))
        series = build_series(kept)
        self.assertEqual(len(series), 360)
        self.assertIn("Maize", summary.in_scope_commodities)
        self.assertIn("Maize (white)", summary.in_scope_commodities)

    def test_known_suspicious_record_is_flagged_not_removed(self):
        kept, _ = apply_scope(self.records, ("non-food",))
        series = build_series(kept)
        flags = flag_anomalies(series, 2.0, 5.0)
        gulu = [f for f in flags if f.price == 2.0 and series[f.key].market == "Gulu"
                and series[f.key].commodity == "Maize (white)"]
        self.assertEqual(len({(f.key, f.month) for f in gulu}), 1)     # one record
        self.assertIn("level_outlier", {f.rule for f in gulu})         # possibly also flagged as a jump
        self.assertEqual(series[gulu[0].key].value(gulu[0].month), 2.0)
