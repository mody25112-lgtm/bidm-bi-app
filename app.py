import streamlit as st
import pandas as pd
import plotly.express as px
from pathlib import Path

st.set_page_config(page_title="Egypt Retail BI Dashboard", layout="wide")


@st.cache_data
def load_data():
    df = pd.read_csv(Path(__file__).parent / "data" / "egypt_retail_sales.csv")
    df["Date"] = pd.to_datetime(df["Date"])
    df["Month"] = df["Date"].dt.to_period("M").astype(str)
    return df


df = load_data()

st.title("📊 Egypt Retail BI Dashboard")

# ---------------- Sidebar filters (OLAP Slice / Dice) ----------------
st.sidebar.header("Filters")
branches = st.sidebar.multiselect("Branch", sorted(df["Branch"].unique()), default=sorted(df["Branch"].unique()))
cats = st.sidebar.multiselect("Category", sorted(df["Category"].unique()), default=sorted(df["Category"].unique()))
channels = st.sidebar.multiselect("Channel", sorted(df["Channel"].unique()), default=sorted(df["Channel"].unique()))

filtered = df[df["Branch"].isin(branches) & df["Category"].isin(cats) & df["Channel"].isin(channels)]

if filtered.empty:
    st.warning("No data for the selected filters. Please select at least one option in each filter.")
    st.stop()

# ---------------- KPIs ----------------
revenue = filtered["Revenue_EGP"].sum()
profit = filtered["Profit_EGP"].sum()
margin = profit / revenue * 100
rating = filtered["Customer_Rating"].mean()

# Delta: compare last 3 months vs the 3 months before
months = sorted(filtered["Month"].unique())
delta_rev = None
if len(months) >= 6:
    last3 = filtered[filtered["Month"].isin(months[-3:])]["Revenue_EGP"].sum()
    prev3 = filtered[filtered["Month"].isin(months[-6:-3])]["Revenue_EGP"].sum()
    delta_rev = f"{(last3 / prev3 - 1) * 100:+.1f}% (last 3 mo vs prior 3)"

k1, k2, k3, k4 = st.columns(4)
k1.metric("Total Revenue", f"EGP {revenue / 1e6:.2f}M", delta_rev)
k2.metric("Net Profit", f"EGP {profit / 1e6:.2f}M")
k3.metric("Profit Margin", f"{margin:.1f}%", f"{margin - 24:+.1f} pts vs 24% target")
k4.metric("Avg Customer Rating", f"{rating:.2f} / 5")

# ---------------- Automated insight ----------------
by_branch = filtered.groupby("Branch")["Revenue_EGP"].sum()
top_branch = by_branch.idxmax()
by_cat = filtered.groupby("Category").agg(Rev=("Revenue_EGP", "sum"), Prof=("Profit_EGP", "sum"))
by_cat["Margin"] = by_cat["Prof"] / by_cat["Rev"] * 100
best_margin_cat = by_cat["Margin"].idxmax()

st.success(
    f"🏆 Top branch: **{top_branch}** (EGP {by_branch.max() / 1e6:.2f}M). "
    f"Highest-margin category: **{best_margin_cat}** ({by_cat['Margin'].max():.1f}%)."
)
if margin < 24:
    st.warning("⚠️ Action needed: overall margin is below the 24% target for this selection.")

# ---------------- Charts ----------------
c1, c2 = st.columns(2)

with c1:
    monthly = filtered.groupby("Month", as_index=False)["Revenue_EGP"].sum()
    fig1 = px.line(monthly, x="Month", y="Revenue_EGP", markers=True, title="Monthly Revenue Trend",
                   template="plotly_dark")
    st.plotly_chart(fig1, width="stretch")

with c2:
    cat = by_cat.reset_index().sort_values("Rev")
    fig2 = px.bar(cat, x="Rev", y="Category", orientation="h", color="Margin",
                  color_continuous_scale="Tealgrn", title="Revenue by Category (color = Margin %)",
                  template="plotly_dark")
    st.plotly_chart(fig2, width="stretch")

daily_branch = filtered.groupby(["Branch", "Category"], as_index=False).agg(
    Revenue=("Revenue_EGP", "sum"), Profit=("Profit_EGP", "sum"), Spend=("Marketing_Spend_EGP", "sum"))
fig3 = px.scatter(daily_branch, x="Spend", y="Revenue", size="Profit", color="Category",
                  hover_name="Branch", title="Marketing Spend vs Revenue (bubble size = Profit)",
                  template="plotly_dark")
st.plotly_chart(fig3, width="stretch")

# ---------------- Download ----------------
st.download_button("⬇️ Download filtered data (CSV)", filtered.to_csv(index=False).encode("utf-8"),
                   file_name="filtered_sales.csv", mime="text/csv")

with st.expander("Show raw data (Drill-Down)"):
    st.dataframe(filtered, width="stretch")
