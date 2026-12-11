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
import plotly.graph_objects as go

from backend.services import get_anomaly_alerts, get_readings, get_summary, save_readings
from frontend import upload
from frontend.prepare import add_baseline, forecast_next_day, from_wide

st.set_page_config(page_title="GreenCampus AI", page_icon="🌿", layout="wide")
GREEN = ["#7fa65a", "#b07d4f", "#5b93b5", "#c9a66b", "#4f8a74"]
NAMES = {"electricity_kwh": "Actual", "predicted_kwh": "Expected"}


def chart(fig):
    fig.update_layout(template="plotly_dark", paper_bgcolor="rgba(0,0,0,0)",
                      plot_bgcolor="rgba(0,0,0,0)",
                      margin=dict(l=0, r=0, t=10, b=0), legend_title_text="",
                      xaxis_title="", yaxis_title="kWh")
    st.plotly_chart(fig)


def campus_view(df, alerts):
    totals = df.groupby("building_id")["electricity_kwh"].sum()
    latest = df["timestamp"].max()
    fig, labels = go.Figure(), []
    for i, (name, kwh) in enumerate(totals.items()):
        times = alerts.loc[alerts["building_id"] == name, "timestamp"]
        if (times > latest - pd.Timedelta("1D")).any():
            color, status = "#c4553d", "Alert today"
        elif (times > latest - pd.Timedelta("7D")).any():
            color, status = "#d19a45", "Alert this week"
        else:
            color, status = "#7fa65a", "Normal"
        x, y = (i % 4) * 1.7, (i // 4) * 1.7
        h = 0.3 + 1.5 * kwh / max(totals.max(), 1)
        fig.add_trace(go.Mesh3d(
            x=[x, x + 1, x + 1, x] * 2, y=[y, y, y + 1, y + 1] * 2,
            z=[0] * 4 + [h] * 4, alphahull=0, color=color, flatshading=True,
            name=name, hovertemplate=f"{name}<br>{kwh:,.0f} kWh<br>{status}<extra></extra>"))
        labels.append((x + 0.5, y + 0.5, h + 0.25, name.replace("_", " ")))
    xs, ys, zs, names = zip(*labels)
    fig.add_trace(go.Scatter3d(x=xs, y=ys, z=zs, text=names, mode="text", hoverinfo="skip"))
    hidden = dict(visible=False)
    fig.update_layout(template="plotly_dark", paper_bgcolor="rgba(0,0,0,0)", height=460,
                      showlegend=False, margin=dict(l=0, r=0, t=0, b=0),
                      scene=dict(xaxis=hidden, yaxis=hidden, zaxis=hidden, aspectmode="data"))
    st.plotly_chart(fig)
    st.caption("Height shows energy used. Green: normal · Ochre: alert this week · "
               "Rust: alert in the last day of data. Illustrative layout, not a real map.")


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
    left, middle, right = st.columns([1, 2.6, 1])
    with left:
        st.metric("Energy used", f"{s['total_kwh']:,.0f} kWh", border=True)
        st.metric("Estimated CO₂", f"{s['total_kwh'] * 0.71 / 1000:,.1f} t", border=True,
                  help="Assumes about 0.71 kg CO₂ per kWh of grid electricity.")
        st.metric("Peak reading", f"{df['electricity_kwh'].max():,.0f} kWh", border=True)
    with middle:
        campus_view(df, alerts)
    with right:
        st.metric("Alerts", f"{s['alerts']:,}", border=True)
        st.metric("Avoidable energy", f"{s['avoidable_kwh']:,.0f} kWh", border=True)
        st.metric("Possible savings", f"₹{s['avoidable_cost']:,.0f}", border=True)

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
