import json
import tempfile
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path

from project57 import eda
from project57.config import load_config
from project57.nbexec import NotebookError, execute_notebook
from project57.reporting import Table, bar_chart, heatmap, histogram, line_chart

from .helpers import DEFAULT_CONFIG, RAW_CSV


class ReportingTests(unittest.TestCase):
    def test_charts_are_valid_svg(self):
        figures = [
            line_chart({"a": [(0, 1), (1, None), (2, 3)], "b": [(0, 2), (2, 1)]}, "t", "x", "y"),
            bar_chart(["a", "b"], [1.0, 2.0], "bars"),
            bar_chart(["a", "b"], {"m1": [1.0, 2.0], "m2": [2.0, 1.0]}, "grouped", horizontal=False),
            heatmap(["r1", "r2"], ["c1", "c2"], [[1, None], [3, 4]], "hm", cell_text=True),
            histogram([1, 10, 100, 1000], "h", log_x=True),
        ]
        for f in figures:
            root = ET.fromstring(f.svg)
            self.assertTrue(root.tag.endswith("svg"))
            self.assertIn("<title>", f.svg)

    def test_line_chart_does_not_bridge_gaps(self):
        svg = line_chart({"a": [(0, 1), (1, None), (2, 3)]}, "t").svg
        self.assertEqual(svg.count("M"), 2)         # two separate strokes

    def test_table_renders_text_and_escaped_html(self):
        t = Table([{"name": "<b>x</b>", "v": 1234.5}], title="T")
        self.assertIn("1,234.50", repr(t))
        self.assertIn("&lt;b&gt;", t._repr_html_())


class NotebookExecutorTests(unittest.TestCase):
    def notebook(self, sources):
        cells = [{"cell_type": "code", "metadata": {}, "source": s, "outputs": [], "execution_count": None} for s in sources]
        return {"cells": cells, "metadata": {}, "nbformat": 4, "nbformat_minor": 5}

    def run_nb(self, sources):
        d = tempfile.mkdtemp()
        path = Path(d) / "t.ipynb"
        path.write_text(json.dumps(self.notebook(sources)), encoding="utf-8")
        return execute_notebook(path, d)

    def test_outputs_and_shared_namespace(self):
        nb = self.run_nb(["x = 2\nprint('hi')", "x * 3", "display(5)\ny = 1", "from project57.reporting import Table\nTable([{'a': 1}])"])
        c = nb["cells"]
        self.assertEqual(c[0]["outputs"][0]["text"], ["hi\n"])
        self.assertEqual(c[1]["outputs"][0]["data"]["text/plain"], ["6"])
        self.assertEqual(c[2]["outputs"][0]["output_type"], "display_data")
        self.assertIn("text/html", c[3]["outputs"][0]["data"])
        self.assertEqual([x["execution_count"] for x in c], [1, 2, 3, 4])

    def test_failure_is_reported(self):
        with self.assertRaises(NotebookError):
            self.run_nb(["1 / 0"])


@unittest.skipUnless(RAW_CSV.exists(), "raw dataset not present")
class EdaTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from project57.data.prepare import prepare
        cls.cfg = load_config(DEFAULT_CONFIG)
        cls.data = prepare(cls.cfg, DEFAULT_CONFIG.parents[1])

    def test_overview_and_commodity_table(self):
        values = {r["item"]: r["value"] for r in eda.overview(self.data)}
        self.assertEqual(values["rows in scope (food)"], 24169)
        commodities = eda.commodity_table(self.data)
        self.assertEqual(len(commodities), 16)
        self.assertEqual(sum(r["records"] for r in commodities), 24169)
        names = {r["commodity"] for r in commodities}
        self.assertTrue({"Maize", "Maize (white)"} <= names)

    def test_series_density_and_eligibility(self):
        density = eda.series_density(self.data, self.data.cutoff_month)
        self.assertEqual(len(density), 360)
        table = eda.eligibility_by_commodity(density)
        self.assertEqual(sum(r["series"] for r in table), 360)

    def test_seasonal_profile_has_twelve_months(self):
        sp = eda.seasonal_profile(self.data, "Beans")
        self.assertEqual(len(sp["profile"]), 12)
        self.assertGreater(sp["series_years"], 50)

    def test_price_summary_keeps_flagged_records(self):
        rows = {r["commodity"]: r for r in eda.price_summary(self.data)}
        self.assertEqual(rows["Maize (white)"]["min"], 2.0)       # the suspicious record is still there


class SeasonalStabilityTests(unittest.TestCase):
    def test_repeating_pattern_has_high_correlation(self):
        pattern = [-2, -1, 0, 1, 2, 3, 2, 1, 0, -1, -2, -3]
        sp = {"by_year": {2020 + i: [p + (0.1 * i) for p in pattern] for i in range(4)}}
        out = eda.seasonal_stability(sp)
        self.assertEqual(len(out), 4)
        self.assertTrue(all(o["correlation"] > 0.99 for o in out))

    def test_random_pattern_is_not_stable(self):
        a = [1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12]
        sp = {"by_year": {2020: a, 2021: list(reversed(a))}}
        self.assertLess(eda.seasonal_stability(sp)[0]["correlation"], -0.99)


NOTEBOOK_DIR = DEFAULT_CONFIG.parents[1] / "notebooks"
EXPECTED_NOTEBOOKS = [
    "01_exploratory_data_analysis.ipynb",
    "02_data_preparation_and_feature_engineering.ipynb",
    "03_baseline_analysis.ipynb",
    "04_machine_learning_experiments.ipynb",
    "05_model_evaluation_and_comparison.ipynb",
]


@unittest.skipUnless(NOTEBOOK_DIR.exists() and RAW_CSV.exists(), "notebooks or data not present")
class NotebookTests(unittest.TestCase):
    def test_notebooks_exist_have_explanations_and_executed_without_errors(self):
        for name in EXPECTED_NOTEBOOKS:
            nb = json.loads((NOTEBOOK_DIR / name).read_text(encoding="utf-8"))
            kinds = [c["cell_type"] for c in nb["cells"]]
            self.assertGreaterEqual(kinds.count("markdown"), 4, name)
            code_cells = [c for c in nb["cells"] if c["cell_type"] == "code"]
            self.assertTrue(all(c["execution_count"] for c in code_cells if "".join(c["source"]).strip()), name)
            for c in code_cells:
                self.assertFalse(any(o["output_type"] == "error" for o in c["outputs"]), name)

    def test_notebooks_reproduce_their_stored_outputs(self):
        import shutil
        from project57.nbexec import execute_notebook
        root = DEFAULT_CONFIG.parents[1]
        for name in EXPECTED_NOTEBOOKS:
            with tempfile.TemporaryDirectory() as d:
                copy = Path(d) / name
                shutil.copy(NOTEBOOK_DIR / name, copy)
                fresh = execute_notebook(copy, root)
            stored = json.loads((NOTEBOOK_DIR / name).read_text(encoding="utf-8"))
            strip = lambda nb: [c.get("outputs") for c in nb["cells"] if c["cell_type"] == "code"]
            self.assertEqual(strip(fresh), strip(stored), f"{name} does not reproduce its stored outputs")
