"""Uganda food prices: price estimate (saved model) and historical price trends.
Run locally with:  streamlit run dashboard/app.py

The estimate tab uses the saved model (models/price_model.joblib). The trends tab shows recorded prices only.
Prices are compared only when the commodity, price type (Retail or Wholesale) and unit are the same.
"""

import calendar
import re
import sys
from pathlib import Path

import matplotlib.pyplot as plt
import pandas as pd
import streamlit as st

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))   # works without `pip install -e .`

from project57 import trends                                            # noqa: E402
from project57.data import SERIES_KEY, load_food_data                   # noqa: E402
from project57.features import HORIZONS, MAX_VALIDATED_HORIZON, MIN_RECORDS  # noqa: E402
from project57.forecast import estimate_prices, last_supported_month    # noqa: E402
from project57.models import load_model                                 # noqa: E402

plt.rcParams["figure.dpi"] = 100
ALL_DISTRICTS, ALL_CATEGORIES = "All districts", "All categories"


@st.cache_data
def load():
    return load_food_data()


@st.cache_resource
def load_price_model():
    return load_model()


def monthly_line(ax, records, label, **style):
    """Plot a price series by month. Months without a record are left as gaps (nothing is filled in)."""
    prices = records.set_index("month")["price"]
    prices = prices.reindex(pd.period_range(prices.index.min(), prices.index.max(), freq="M"))
    ax.plot(prices.index.to_timestamp(), prices.values, marker="o", markersize=2.5, linewidth=1.2, label=label, **style)


def finish(ax, title, unit):
    ax.set_title(title)
    ax.set_xlabel("Month")
    ax.set_ylabel(f"Price (UGX per {unit})")
    ax.grid(alpha=0.3)


st.set_page_config(page_title="Uganda food prices", layout="wide")
st.title("Uganda food prices")
st.caption("WFP monthly food prices (UGX). Source: data/raw/wfp_food_prices_uga.csv")

food = load()

# ---- Filters -------------------------------------------------------------------------------------
st.sidebar.header("Filters")
district = st.sidebar.selectbox("District", [ALL_DISTRICTS] + trends.district_options(food), key="district")
markets = trends.market_options(food, district)
market = st.sidebar.selectbox("Market", markets, key="market")
category = st.sidebar.selectbox("Food category", [ALL_CATEGORIES] + trends.category_options(food), key="category")
commodities = trends.commodity_options(food, category, market)
if not commodities:
    st.info("This market has no recorded prices for the selected category. Choose another category or market.")
    st.stop()
commodity = st.sidebar.selectbox("Commodity", commodities, key="commodity")
price_types = trends.price_type_options(food, market, commodity)
pricetype = st.sidebar.selectbox("Price type", price_types, key="pricetype")
first_day, last_day = food["date"].min().date(), food["date"].max().date()
dates = st.sidebar.date_input("Date range (trend charts)", (first_day, last_day), min_value=first_day, max_value=last_day, key="dates")
if len(dates) != 2:
    st.sidebar.info("Select both a start date and an end date. The full range is used until then.")
    dates = (first_day, last_day)
start, end = dates

full_series = trends.select_series(food, market, commodity, pricetype)
series = trends.select_series(food, market, commodity, pricetype, start, end)
unit = food.loc[food["commodity"] == commodity, "unit"].iloc[0]

estimate_view, trends_view = st.tabs(["Price estimate", "Historical trends"])

# ---- Price estimate (saved model) ----------------------------------------------------------------
with estimate_view:
    today = pd.Timestamp.today().normalize()
    last_month = last_supported_month(today)
    st.write(f"Estimate the price of **{commodity}** in **{market}** ({pricetype}, UGX per {unit}) for one month.")
    st.caption(f"A request made today ({today.date()}) can ask for months up to {last_month}, six months after the request month. "
               "The data has one price per month, so estimates are monthly.")
    default = pd.Period(today, "M") + 1
    years = list(range(2007, last_month.year + 1))
    year_column, month_column = st.columns(2)
    year = year_column.selectbox("Year", years, index=years.index(default.year), key="estimate_year")
    month = month_column.selectbox("Month", list(range(1, 13)), index=default.month - 1, key="estimate_month",
                                   format_func=lambda number: calendar.month_name[number])
    target = pd.Period(year=year, month=month, freq="M")
    recorded_months = full_series["month"]
    earlier = recorded_months[recorded_months < target]
    if target > last_month:
        st.warning(f"{calendar.month_name[month]} {year} is too far ahead. Estimates are available up to {last_month}.")
    elif len(earlier) < MIN_RECORDS:
        st.warning(f"There is not enough history to estimate {calendar.month_name[month]} {year}. The model needs at least {MIN_RECORDS} "
                   f"recorded months before the requested month, and this series has {len(earlier)}.")
    elif (target - earlier.iloc[-1]).n > max(HORIZONS):
        st.warning(f"The latest record of this series before {calendar.month_name[month]} {year} is {earlier.iloc[-1]}, more than "
                   f"{max(HORIZONS)} months earlier. The model does not estimate that far ahead of the last record.")
    else:
        result = estimate_prices(food, load_price_model(), today, first_target=target, series=full_series[SERIES_KEY].drop_duplicates())
        row = result.iloc[0]
        origin_price = full_series.loc[full_series["month"] == row["origin_month"], "price"].iloc[0]
        st.metric("Estimated price", f"{row['estimate_ugx']:,.0f} UGX per {unit}")
        st.write(f"Estimate for **{calendar.month_name[month]} {year}**, made from the record of **{row['origin_month']}** "
                 f"({origin_price:,.0f} UGX per {unit}), {row['horizon']} month(s) earlier.")
        if not row["validated"]:
            st.warning(f"This is {row['horizon']} months after the latest record. The model was only checked on held-out data up to "
                       f"{MAX_VALIDATED_HORIZON} months ahead, so treat this estimate as indicative.")
        already = full_series.loc[full_series["month"] == target, "price"]
        if not already.empty:
            st.caption(f"For comparison, the recorded price for this month is {already.iloc[0]:,.0f}. The estimate did not use it.")
        history = full_series.set_index("month")["price"]
        history = history[history.index >= row["origin_month"] - 36]
        fig, ax = plt.subplots(figsize=(10, 3.5))
        ax.plot(history.index.to_timestamp(), history.values, marker="o", markersize=2.5, linewidth=1.2, label="recorded")
        ax.scatter([target.to_timestamp()], [row["estimate_ugx"]], color="red", zorder=3, s=50, label="estimate")
        ax.legend()
        finish(ax, f"{commodity} in {market} ({pricetype}): recent records and the estimate", unit)
        st.pyplot(fig)
        plt.close(fig)
        model_name = re.sub(r"(?<!^)(?=[A-Z])", " ", type(load_price_model().named_steps["model"]).__name__.replace("Regressor", ""))
        st.caption(f"Model: {model_name}, trained on the WFP records of all markets (accuracy: docs/MODEL_DOCUMENTATION.md). "
                   "The estimate uses only records before the requested month.")

# ---- Historical trends ---------------------------------------------------------------------------
with trends_view:
    st.subheader(f"{commodity}, {market} ({district if district != ALL_DISTRICTS else food.loc[food['market'] == market, 'admin1'].iloc[0]})")
    st.write(f"Price type: **{pricetype}**  |  Unit: **UGX per {unit}**  |  Date range: **{start} to {end}**")
    if series.empty:
        st.warning("There are no records for this selection in the chosen date range. Widen the date range or change the filters.")
        st.stop()

    stats = trends.summarise(series)
    columns = st.columns(4)
    columns[0].metric("Latest price", f"{stats['last_price']:,.0f}", f"{stats['change_pct']:+.1f}% since {stats['first_date']}")
    columns[1].metric("Average", f"{stats['mean']:,.0f}")
    columns[2].metric("Lowest", f"{stats['min']:,.0f}")
    columns[3].metric("Highest", f"{stats['max']:,.0f}")

    trend_tab, markets_tab, commodities_tab, summary_tab = st.tabs(
        ["Price trend", "Compare markets", "Compare commodities", "Summary"])

    # ---- Price trend ---------------------------------------------------------------------------------
    with trend_tab:
        show_flags = st.checkbox("Mark records flagged as suspicious (large jump or far from the usual level)", key="show_flags")
        fig, ax = plt.subplots(figsize=(10, 4))
        monthly_line(ax, series, f"{commodity} ({pricetype})")
        flagged = series[series["suspicious"]]
        if show_flags and not flagged.empty:
            ax.scatter(flagged["date"], flagged["price"], color="red", zorder=3, label="flagged for review")
        ax.legend()
        finish(ax, f"{commodity} price in {market} ({pricetype})", unit)
        st.pyplot(fig)
        plt.close(fig)
        st.caption(f"{stats['records']} monthly records. Gaps in the line are months without a record. "
                   f"{len(flagged)} record(s) in this range are flagged for review; they are not removed.")

    # ---- Compare markets -----------------------------------------------------------------------------
    with markets_tab:
        same = trends.comparable_markets(food, commodity, pricetype, start, end)
        counts = same.groupby("market").size().sort_values(ascending=False)
        if len(counts) < 2:
            st.info("Only one market has this commodity and price type in the date range, so there is nothing to compare.")
        else:
            default = [market] + [m for m in counts.index if m != market][:3]
            chosen = st.multiselect("Markets", list(counts.index), default=[m for m in default if m in counts.index], key="compare_markets")
            if chosen:
                fig, ax = plt.subplots(figsize=(10, 4))
                for name in chosen:
                    monthly_line(ax, same[same["market"] == name], name)
                ax.legend(fontsize=8)
                finish(ax, f"{commodity} ({pricetype}): markets compared", unit)
                st.pyplot(fig)
                plt.close(fig)
                table = same[same["market"].isin(chosen)].groupby("market")["price"].agg(records="count", average="mean", lowest="min", highest="max").round(0)
                st.dataframe(table)
            else:
                st.info("Choose at least one market.")

    # ---- Compare commodities -------------------------------------------------------------------------
    with commodities_tab:
        same = trends.comparable_commodities(food, market, commodity, pricetype, start, end)
        counts = same.groupby("commodity").size().sort_values(ascending=False)
        st.caption(f"Only commodities sold per {unit} with the same price type ({pricetype}) in {market} are shown, "
                   "because prices in different units or price types cannot be compared.")
        if len(counts) < 2:
            st.info("No other commodity with the same unit and price type is recorded in this market and date range.")
        else:
            default = [commodity] + [c for c in counts.index if c != commodity][:2]
            chosen = st.multiselect("Commodities", list(counts.index), default=[c for c in default if c in counts.index], key="compare_commodities")
            if chosen:
                fig, ax = plt.subplots(figsize=(10, 4))
                for name in chosen:
                    monthly_line(ax, same[same["commodity"] == name], name)
                ax.legend(fontsize=8)
                finish(ax, f"{market} ({pricetype}): commodities compared", unit)
                st.pyplot(fig)
                plt.close(fig)
            else:
                st.info("Choose at least one commodity.")

    # ---- Summary -------------------------------------------------------------------------------------
    with summary_tab:
        st.write("**Descriptive statistics** (UGX per " + unit + ")")
        table = pd.DataFrame({"value": {
            "records": stats["records"], "first record": stats["first_date"], "last record": stats["last_date"],
            "average": round(stats["mean"]), "median": round(stats["median"]), "lowest": round(stats["min"]),
            "highest": round(stats["max"]), "standard deviation": round(stats["std"]) if pd.notna(stats["std"]) else "n/a",
            "change from first to last record": f"{stats['change_pct']:+.1f}%"}}).astype(str)
        st.table(table)
        st.write("**By year**")
        st.dataframe(trends.yearly_summary(series).round(1))
        index = trends.seasonal_index(series)
        if index.empty:
            st.info("The seasonal pattern needs records in at least two different years.")
        else:
            fig, ax = plt.subplots(figsize=(10, 3.5))
            ax.bar(index.index, index.values, color="tab:blue")
            ax.axhline(1, color="black", linewidth=0.8)
            ax.set_xticks(range(1, 13))
            ax.set_xlabel("Calendar month")
            ax.set_ylabel("Average price / overall average")
            ax.set_title("Seasonal pattern (1.0 = typical month). Based on the selected date range only.")
            st.pyplot(fig)
            plt.close(fig)
