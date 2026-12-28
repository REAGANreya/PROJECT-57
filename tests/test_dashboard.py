from pathlib import Path

import pandas as pd

from streamlit.testing.v1 import AppTest

from project57.data import SERIES_KEY, load_food_data
from project57.forecast import estimate_prices
from project57.models import load_model
from helpers import real_data

APP = str(Path(__file__).resolve().parents[1] / "dashboard" / "app.py")


def run():
    app = AppTest.from_file(APP, default_timeout=120)
    app.run()
    assert not app.exception
    return app


@real_data
def test_dashboard_opens_with_default_filters():
    app = run()
    assert [t.label for t in app.tabs[:2]] == ["Price estimate", "Historical trends"]
    assert len([m for m in app.metric if m.label != "Estimated price"]) == 4
    assert app.sidebar.selectbox(key="district").value == "All districts"
    assert len(app.sidebar.selectbox(key="market").options) == 43


@real_data
def test_market_filter_follows_district():
    app = run()
    app.sidebar.selectbox(key="district").select("Arua").run()
    assert not app.exception
    assert set(app.sidebar.selectbox(key="market").options) == {"Arua", "Imvepi (refugee settlement)", "Rhino Camp (refugee settlement)"}


@real_data
def test_commodity_filter_follows_category_and_charts_render():
    app = run()
    app.sidebar.selectbox(key="market").select("Makaratin").run()
    app.sidebar.selectbox(key="category").select("oil and fats").run()
    assert not app.exception
    assert app.sidebar.selectbox(key="commodity").options == ["Oil (vegetable)"]
    assert len([m for m in app.metric if m.label != "Estimated price"]) == 4


@real_data
def test_empty_date_range_shows_a_message():
    import datetime
    app = run()
    app.sidebar.date_input(key="dates").set_value((datetime.date(2006, 1, 15), datetime.date(2006, 2, 15))).run()
    assert not app.exception
    assert len(app.warning) == 1 and "no records" in app.warning[0].value


@real_data
def test_category_without_records_in_the_market_shows_a_message():
    app = run()
    app.sidebar.selectbox(key="market").select("Makaratin").run()
    app.sidebar.selectbox(key="category").select("milk and dairy").run()
    assert not app.exception
    assert len(app.info) == 1 and "no recorded prices" in app.info[0].value


def choose(app, market, commodity, pricetype, year, month):
    app.sidebar.selectbox(key="market").select(market).run()
    app.sidebar.selectbox(key="commodity").select(commodity).run()
    app.sidebar.selectbox(key="pricetype").select(pricetype).run()
    app.selectbox(key="estimate_year").select(year).run()
    app.selectbox(key="estimate_month").select(month).run()
    assert not app.exception
    return app


def estimated_price(app):
    return [m for m in app.metric if m.label == "Estimated price"]


@real_data
def test_estimate_comes_from_the_saved_model():
    app = choose(run(), "Owino", "Maize", "Wholesale", 2020, 6)
    food = load_food_data()
    series = food[(food["market"] == "Owino") & (food["commodity"] == "Maize") & (food["pricetype"] == "Wholesale")]
    expected = estimate_prices(food, load_model(), "2020-06", series=series[SERIES_KEY].drop_duplicates()).iloc[0]["estimate_ugx"]
    assert estimated_price(app)[0].value == f"{expected:,.0f} UGX per KG"
    recorded = series[series["month"] == pd.Period("2020-06", "M")]["price"].iloc[0]
    assert abs(expected - recorded) > 0.01                     # a model estimate, not the recorded price


@real_data
def test_retail_and_wholesale_are_offered_separately_with_the_unit():
    app = run()
    app.sidebar.selectbox(key="market").select("Owino").run()
    app.sidebar.selectbox(key="commodity").select("Maize").run()
    assert app.sidebar.selectbox(key="pricetype").options == ["Retail", "Wholesale"]
    assert any("UGX per KG" in w.value for w in app.markdown)


@real_data
def test_month_far_after_the_last_record_is_refused():
    app = run()                                               # default: Adjumani Beans, last record 2026-07
    app.selectbox(key="estimate_year").select(2028).run()
    app.selectbox(key="estimate_month").select(12).run()
    assert not app.exception and not estimated_price(app)
    assert any("more than 18 months earlier" in w.value for w in app.warning)


@real_data
def test_default_month_is_estimated_by_the_saved_model_and_labelled():
    app = run()
    assert len(estimated_price(app)) == 1
    assert any(c.value.startswith("Model: Gradient Boosting") for c in app.caption)


@real_data
def test_not_enough_history_is_explained():
    app = choose(run(), "Palabek (refugee settlement)", "Beans", "Retail", 2021, 6)   # the series starts in 2020-12
    assert not estimated_price(app) and any("not enough history" in w.value for w in app.warning)


@real_data
def test_target_far_after_the_last_record_is_explained():
    app = choose(run(), "Owino", "Maize", "Retail", 2022, 1)   # the series ends in 2018-11
    assert not estimated_price(app) and any("more than 18 months earlier" in w.value for w in app.warning)
