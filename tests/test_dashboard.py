from pathlib import Path

from streamlit.testing.v1 import AppTest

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
    assert len(app.tabs) == 4 and len(app.metric) == 4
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
    assert len(app.metric) == 4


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
