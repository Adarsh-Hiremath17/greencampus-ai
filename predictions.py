import pandas as pd
import plotly.express as px
import streamlit as st

from backend.services import get_summary
from frontend.prepare import forecast_next_day


def show(df, building, tariff):
    st.header("Forecast and savings")

    st.subheader("Actual and expected, last 7 days of data")
    recent = df[df["timestamp"] > df["timestamp"].max() - pd.Timedelta("7D")]
    totals = recent.groupby("timestamp")[["electricity_kwh", "predicted_kwh"]].sum(min_count=1)
    st.plotly_chart(px.line(totals.rename(columns={
        "electricity_kwh": "Actual", "predicted_kwh": "Expected"}),
        labels={"timestamp": "", "value": "kWh", "variable": ""}))

    st.subheader("Next 24 hours")
    st.caption("Baseline estimate: the median for that weekday and hour. Not an ML model.")
    future = forecast_next_day(df)
    st.metric("Estimated demand", f"{future['kwh'].sum():,.0f} kWh")
    st.plotly_chart(px.line(future, x="timestamp", y="kwh", color="building_id",
                            labels={"timestamp": "", "kwh": "kWh",
                                    "building_id": "Building or zone"}))

    st.subheader("Savings calculator")
    share = st.slider("Share of excess usage that can be avoided", 0, 100, 100, 5) / 100
    s = get_summary(building, tariff=tariff, recoverable=share)
    a, b = st.columns(2)
    a.metric("Energy", f"{s['avoidable_kwh']:,.1f} kWh")
    b.metric("Cost", f"₹{s['avoidable_cost']:,.0f}")
    st.caption("Covers the whole data period. Excess means usage above expected on flagged readings.")
