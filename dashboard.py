import plotly.express as px
import streamlit as st

from backend.services import get_summary


def show(df, building, tariff):
    st.header("Overview")
    s = get_summary(building, tariff=tariff)
    st.caption(f"Period: {s['period_start']:%d %b %Y} to {s['period_end']:%d %b %Y}")
    a, b, c, d = st.columns(4)
    a.metric("Total electricity", f"{s['total_kwh']:,.0f} kWh")
    b.metric("Anomaly alerts", s["alerts"])
    c.metric("Potentially avoidable", f"{s['avoidable_kwh']:,.0f} kWh")
    d.metric("Potential savings", f"₹{s['avoidable_cost']:,.0f}")

    view = st.radio("View", ["Hourly", "Daily", "Monthly"], index=1, horizontal=True)
    rule = {"Hourly": "h", "Daily": "D", "Monthly": "MS"}[view]
    trend = (df.set_index("timestamp").groupby("building_id")["electricity_kwh"]
             .resample(rule).sum(min_count=1).reset_index())
    labels = {"timestamp": "", "electricity_kwh": "kWh", "building_id": "Building or zone"}
    st.plotly_chart(px.line(trend, x="timestamp", y="electricity_kwh", color="building_id",
                            labels=labels, title=f"{view} consumption"))

    totals = df.groupby("building_id", as_index=False)["electricity_kwh"].sum()
    st.plotly_chart(px.bar(totals, x="building_id", y="electricity_kwh", labels=labels,
                           title="Total by building or zone"))
