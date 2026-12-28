"""Price-trend dashboard for the WFP Uganda food prices. Run locally with:  streamlit run dashboard/app.py

It shows the recorded prices only (no model). Prices are compared only when the commodity, price type
(Retail or Wholesale) and unit are the same.
"""

import sys
from pathlib import Path

import matplotlib.pyplot as plt
import pandas as pd
import streamlit as st

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))   # works without `pip install -e .`

from project57 import trends                                            # noqa: E402
from project57.data import load_food_data                               # noqa: E402

plt.rcParams["figure.dpi"] = 100
ALL_DISTRICTS, ALL_CATEGORIES = "All districts", "All categories"


@st.cache_data
def load():
    return load_food_data()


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


st.set_page_config(page_title="Uganda food price trends", layout="wide")
st.title("Uganda food price trends")
st.caption("WFP monthly food prices, recorded values only. Source: data/raw/wfp_food_prices_uga.csv")

food = load()

# ---- Filters -------------------------------------------------------------------------------------
st.sidebar.header("Filters")
district = st.sidebar.selectbox("District", [ALL_DISTRICTS] + trends.district_options(food), key="district")
markets = trends.market_options(food, district)
market = st.sidebar.selectbox("Market", markets, key="market")
category = st.sidebar.selectbox("Commodity category", [ALL_CATEGORIES] + trends.category_options(food), key="category")
commodities = trends.commodity_options(food, category, market)
if not commodities:
    st.info("This market has no recorded prices for the selected category. Choose another category or market.")
    st.stop()
commodity = st.sidebar.selectbox("Commodity", commodities, key="commodity")
price_types = trends.price_type_options(food, market, commodity)
pricetype = st.sidebar.selectbox("Price type", price_types, key="pricetype")
first_day, last_day = food["date"].min().date(), food["date"].max().date()
dates = st.sidebar.date_input("Date range", (first_day, last_day), min_value=first_day, max_value=last_day, key="dates")
if len(dates) != 2:
    st.info("Select both a start date and an end date.")
    st.stop()
start, end = dates

series = trends.select_series(food, market, commodity, pricetype, start, end)
unit = food.loc[food["commodity"] == commodity, "unit"].iloc[0]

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
