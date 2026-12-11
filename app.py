"""Run with: streamlit run app.py"""
import shutil
from pathlib import Path

import streamlit as st

# The files were uploaded to GitHub without folders, so sort them into folders here.
ROOT = Path(__file__).parent
FOLDERS = {
    "backend": ["services.py", "savings.py", "recommendations.py"],
    "database": ["db.py", "schema.sql"],
    "frontend": ["alerts.py", "dashboard.py", "predictions.py", "prepare.py", "upload.py"],
}
for folder, names in FOLDERS.items():
    (ROOT / folder).mkdir(exist_ok=True)
    (ROOT / folder / "__init__.py").touch()
    for name in names:
        if (ROOT / name).exists():
            shutil.copy(ROOT / name, ROOT / folder / name)

import numpy as np
import pandas as pd
import plotly.express as px

from backend.services import get_anomaly_alerts, get_readings, get_summary, save_readings
from frontend import upload
from frontend.prepare import add_baseline, forecast_next_day, from_wide

st.set_page_config(page_title="GreenCampus AI", page_icon="🌿", layout="wide")
GREEN = ["#2e9e5b", "#f2a93b", "#3b82c4", "#9b6bd3", "#e5615b"]
NAMES = {"electricity_kwh": "Actual", "predicted_kwh": "Expected"}


def chart(fig):
    fig.update_layout(margin=dict(l=0, r=0, t=10, b=0), legend_title_text="",
                      xaxis_title="", yaxis_title="kWh")
    st.plotly_chart(fig)


def load_demo():
    rng = np.random.default_rng(1)
    t = pd.date_range("2026-10-01", periods=24 * 60, freq="h")
    busy = (t.hour >= 8) & (t.hour < 18) & (t.dayofweek < 5)
    raw = pd.DataFrame({"timestamp": t})
    for name, base, peak in [("Library", 12, 30), ("Computer_Lab", 8, 45), ("Hostel", 20, 10)]:
        values = (base + peak * busy) * rng.normal(1, 0.08, len(t))
        values[rng.choice(len(t), 20, replace=False)] *= 2.2
        raw[name] = values.round(2)
    save_readings(add_baseline(from_wide(raw, list(raw.columns[1:]), "timestamp")))


st.sidebar.title("🌿 GreenCampus AI")
page = st.sidebar.radio("Menu", ["📊 Dashboard", "🚨 Alerts", "🔮 Forecast", "📁 Upload data"])

if "Upload" in page:
    upload.show()
    st.stop()

data = get_readings()
if data.empty:
    st.title("Welcome to GreenCampus AI")
    st.write("Track campus electricity, spot unusual usage and estimate savings.")
    st.info("No data yet. Upload a CSV from the menu, or try made-up demo data.")
    if st.button("Load demo data", type="primary"):
        load_demo()
        st.rerun()
    st.stop()

st.sidebar.divider()
choice = st.sidebar.selectbox("Building", ["All"] + sorted(data["building_id"].unique()))
building = None if choice == "All" else choice
first, last = data["timestamp"].min().date(), data["timestamp"].max().date()
dates = st.sidebar.date_input("Date range", (first, last), min_value=first, max_value=last)
start, end = dates if len(dates) == 2 else (first, last)
start = pd.Timestamp(start)
end = pd.Timestamp(end) + pd.Timedelta("1D") - pd.Timedelta("1s")
tariff = st.sidebar.number_input("Tariff (₹ per kWh)", min_value=0.0, value=8.0, step=0.5)

df = get_readings(building, start, end)
if df.empty:
    st.warning("No readings for this building and date range.")
    st.stop()
alerts = get_anomaly_alerts(building, start, end)

st.title(page)
st.caption(f"{choice} · {start:%d %b %Y} to {end:%d %b %Y}")

if "Dashboard" in page:
    s = get_summary(building, start, end, tariff=tariff)
    for col, label, value in zip(st.columns(4),
            ["Energy used", "Alerts", "Avoidable energy", "Possible savings"],
            [f"{s['total_kwh']:,.0f} kWh", f"{s['alerts']:,}",
             f"{s['avoidable_kwh']:,.0f} kWh", f"₹{s['avoidable_cost']:,.0f}"]):
        col.metric(label, value, border=True)

    st.subheader("Daily consumption")
    daily = df.set_index("timestamp")[list(NAMES)].resample("D").sum(min_count=1)
    chart(px.line(daily.rename(columns=NAMES), color_discrete_sequence=GREEN))

    left, right = st.columns(2)
    with left:
        st.subheader("Usage by building")
        totals = df.groupby("building_id", as_index=False)["electricity_kwh"].sum()
        chart(px.bar(totals, x="building_id", y="electricity_kwh",
                     color="building_id", color_discrete_sequence=GREEN))
    with right:
        st.subheader("Average by hour of day")
        hourly = df.groupby(df["timestamp"].dt.hour)["electricity_kwh"].mean()
        chart(px.bar(x=hourly.index, y=hourly.values, color_discrete_sequence=GREEN))

    st.subheader("Latest alerts")
    if alerts.empty:
        st.success("No unusual usage in this period.")
    for row in alerts.head(3).itertuples():
        st.warning(f"**{row.building_id}** · {row.timestamp:%d %b, %H:%M} · "
                   f"{row.electricity_kwh:,.1f} kWh. {row.recommendation}")

elif "Alerts" in page:
    if alerts.empty:
        st.success("No unusual usage in this period.")
    else:
        st.metric("Alerts found", f"{len(alerts):,}", border=True)
        table = alerts[["timestamp", "building_id", "electricity_kwh",
                        "predicted_kwh", "situation", "recommendation"]]
        table.columns = ["Time", "Building", "Actual kWh", "Expected kWh",
                         "Situation", "What to do"]
        st.dataframe(table, hide_index=True)
        st.download_button("Download alerts (CSV)", table.to_csv(index=False),
                           "alerts.csv", "text/csv")

else:
    future = forecast_next_day(df)
    st.metric("Estimated demand, next 24 hours", f"{future['kwh'].sum():,.0f} kWh", border=True)
    chart(px.line(future, x="timestamp", y="kwh", color="building_id",
                  color_discrete_sequence=GREEN))
    st.caption("Baseline estimate from the median for each weekday and hour. Not an ML model.")
    st.subheader("Savings calculator")
    share = st.slider("Share of excess usage you can avoid (%)", 0, 100, 50, 5) / 100
    s = get_summary(building, start, end, tariff=tariff, recoverable=share)
    a, b = st.columns(2)
    a.metric("Energy saved", f"{s['avoidable_kwh']:,.0f} kWh", border=True)
    b.metric("Money saved", f"₹{s['avoidable_cost']:,.0f}", border=True)
