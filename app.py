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

import html
from datetime import date, timedelta

import numpy as np
import pandas as pd
import plotly.express as px

from backend.services import get_anomaly_alerts, get_readings, get_summary, save_readings
from frontend import upload
from frontend.prepare import add_baseline, forecast_next_day, from_wide

st.set_page_config(page_title="GreenCampus AI", page_icon="🌿", layout="wide")
PALETTE = ["#7fcf7a", "#2fa36b", "#4fb3c9", "#d6c27a", "#8d7b5f", "#c4553d"]
PAGES = {"Overview": "🏠", "Energy Analytics": "📈", "Building Management": "🏢",
         "Anomaly Detection": "🚨", "Forecasting & Predictions": "🔮", "Energy Savings": "💰",
         "Dataset Management": "📁", "Reports & Exports": "📄", "Settings": "⚙️", "Help & About": "❓"}
RULES = {"Hourly": "h", "Daily": "D", "Monthly": "MS"}

st.markdown("""<style>
[data-testid="stSidebar"]{background:#0a120d;border-right:1px solid #1f3326}
[data-testid="stSidebar"] div[role="radiogroup"]{gap:2px}
[data-testid="stSidebar"] div[role="radiogroup"] label{padding:8px 12px;border-radius:10px;width:100%}
[data-testid="stSidebar"] div[role="radiogroup"] label>div:first-child{display:none}
[data-testid="stSidebar"] div[role="radiogroup"] label:has(input:checked){background:#7fcf7a}
[data-testid="stSidebar"] div[role="radiogroup"] label:has(input:checked) p{color:#0a120d;font-weight:600}
[data-testid="stMetric"]{background:#16241b;border:1px solid #223a2a;border-radius:14px;
  padding:14px 16px;box-shadow:0 2px 10px rgba(0,0,0,.25)}
[data-testid="stMetricValue"]{color:#7fcf7a}
.brand{font-size:1.5rem;font-weight:700;margin:4px 0 12px}.brand span{color:#7fcf7a}
.room{display:flex;gap:14px;align-items:center;background:#16241b;border:1px solid #223a2a;
  border-radius:14px;padding:14px;margin-bottom:10px}
.ring{width:64px;height:64px;border-radius:50%;display:grid;place-items:center;flex:none}
.ring span{background:#16241b;width:48px;height:48px;border-radius:50%;display:grid;
  place-items:center;font-weight:700;font-size:.85rem}
.insight{background:#16241b;border-left:4px solid #7fcf7a;border-radius:8px;padding:10px 14px;margin-bottom:8px}
</style>""", unsafe_allow_html=True)


class State(dict):
    __getattr__ = dict.__getitem__
    __setattr__ = dict.__setitem__


ss = st.session_state
for key, value in {"tariff": 8.0, "share": 50, "period": "All data"}.items():
    if key not in ss:
        ss[key] = value


def chart(fig, height=340):
    fig.update_layout(template="plotly_dark", paper_bgcolor="rgba(0,0,0,0)",
                      plot_bgcolor="rgba(0,0,0,0)", height=height, legend_title_text="",
                      margin=dict(l=0, r=0, t=10, b=0), colorway=PALETTE)
    st.plotly_chart(fig)


def change(now, before):
    return f"{(now - before) / before * 100:+.1f}%" if before and before > 0 else None


def summary(building_id, lo, hi):
    return get_summary(building_id, lo, hi, tariff=ss["tariff"], recoverable=ss["share"] / 100)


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


# ---------- navigation ----------
st.sidebar.markdown('<div class="brand">🌿 GreenCampus <span>AI</span></div>', unsafe_allow_html=True)
page = st.sidebar.radio("Navigation", list(PAGES), format_func=lambda k: f"{PAGES[k]}  {k}",
                        label_visibility="collapsed")


def settings_page():
    st.caption("Settings are kept while this browser tab stays open.")
    ss["tariff"] = st.number_input("Electricity tariff (₹ per kWh)", 0.0, 100.0, float(ss["tariff"]), 0.5)
    ss["share"] = st.slider("Share of excess usage that can be avoided (%)", 0, 100, int(ss["share"]), 5)
    options = ["All data", "Last 30 days", "Last 7 days"]
    ss["period"] = st.selectbox("Default reporting period", options, index=options.index(ss["period"]))
    st.info("Theme colours are set in `.streamlit/config.toml` in your repository.")


def help_page():
    st.markdown("""**GreenCampus AI** reads campus electricity readings from a CSV, compares each
reading with the usual level for that weekday and hour (a median baseline), flags unusually
high use, and estimates avoidable energy and money.

**Quick start:** open *Dataset Management*, upload a CSV, then explore the other pages.

**Good to know**
- Expected usage and forecasts are baseline estimates, not a machine-learning model.
- The backend gives no severity levels, so none are shown.
- CO₂ is not calculated. PDF and Excel reports are planned.
- Uploaded data is stored in a file that may reset when the cloud app restarts.""")


def dataset_page(): 
    upload.show()
    d = get_readings()
    if d.empty:
        st.info("No data yet. Upload a CSV above, or load made-up demo data.")
        if st.button("Load demo data", type="primary"):
            load_demo()
            st.rerun()
        return
    st.subheader("Current dataset")
    a, b, c, e = st.columns(4)
    a.metric("Records", f"{len(d):,}")
    b.metric("Buildings", d["building_id"].nunique())
    c.metric("From", f"{d['timestamp'].min():%d %b %Y}")
    e.metric("To", f"{d['timestamp'].max():%d %b %Y}")
    missing = int(d["electricity_kwh"].isna().sum())
    negative = int((d["electricity_kwh"] < 0).sum())
    dup = int(d.duplicated(["timestamp", "building_id"]).sum())
    if missing + negative + dup == 0:
        st.success("Validation passed: no missing, negative or duplicate readings.")
    else:
        st.warning(f"Found {missing} missing, {negative} negative and {dup} duplicate readings.")
    st.write("Buildings: " + ", ".join(sorted(d["building_id"].unique())))
    st.dataframe(d.head(50), hide_index=True)
    st.dataframe(pd.DataFrame({"Column": d.columns, "Type": d.dtypes.astype(str).values}), hide_index=True)


if page == "Settings":
    st.title("⚙️ Settings"); settings_page(); st.stop()
if page == "Help & About":
    st.title("❓ Help & About"); help_page(); st.stop()
if page == "Dataset Management":
    st.title("📁 Dataset Management"); dataset_page(); st.stop()

data = get_readings()
if data.empty:
    st.title("Welcome to GreenCampus AI")
    st.info("No data yet. Upload a CSV in Dataset Management, or try made-up demo data.")
    if st.button("Load demo data", type="primary"):
        load_demo()
        st.rerun()
    st.stop()

# ---------- filters ----------
st.sidebar.divider()
choice = st.sidebar.selectbox("Building", ["All"] + sorted(data["building_id"].unique()))
building = None if choice == "All" else choice
first, last = data["timestamp"].min().date(), data["timestamp"].max().date()
begin = {"All data": first, "Last 30 days": max(first, last - timedelta(days=29)),
         "Last 7 days": max(first, last - timedelta(days=6))}[ss["period"]]
picked = st.sidebar.date_input("Date range", (begin, last), min_value=first, max_value=last)
d0, d1 = picked if len(picked) == 2 else (first, last)
start = pd.Timestamp(d0)
end = pd.Timestamp(d1) + pd.Timedelta("1D") - pd.Timedelta("1s")
st.sidebar.caption(f"Tariff ₹{ss['tariff']:.2f}/kWh · change it in Settings")
st.sidebar.markdown(f"👤 **Admin** · Energy team  \n📅 {date.today():%d %b %Y}")

df = get_readings(building, start, end)
all_df = get_readings(None, start, end)
if df.empty:
    st.warning("No readings for this building and date range.")
    st.stop()
alerts = get_anomaly_alerts(building, start, end)
all_alerts = get_anomaly_alerts(None, start, end)
st.title(f"{PAGES[page]} {page}")
st.caption(f"Energy Management › {page} · {choice} · {start:%d %b %Y} to {end:%d %b %Y} · "
           f"last data point {data['timestamp'].max():%d %b %Y %H:%M}")


def building_table():
    rows = []
    for name in sorted(all_df["building_id"].unique()):
        s = summary(name, start, end)
        rows.append({"Building": name, "Energy (kWh)": round(s["total_kwh"]), "Alerts": s["alerts"],
                     "Avoidable (kWh)": round(s["avoidable_kwh"]), "Savings (₹)": round(s["avoidable_cost"])})
    t = pd.DataFrame(rows)
    t["Share (%)"] = (t["Energy (kWh)"] / max(t["Energy (kWh)"].sum(), 1) * 100).round(1)
    return t


def series(frame, label, by_building=False):
    keys = [pd.Grouper(key="timestamp", freq=RULES[label])]
    if by_building:
        keys.insert(0, "building_id")
    return frame.groupby(keys)[["electricity_kwh", "predicted_kwh"]].sum().reset_index()


def overview():
    s = summary(building, start, end)
    span = end - start + pd.Timedelta("1s")
    try:
        p = summary(building, start - span, start - pd.Timedelta("1s"))
    except Exception:
        p = {}
    days = max(span.days, 1)
    top = df.groupby("building_id")["electricity_kwh"].sum()
    r1, r2 = st.columns(3), st.columns(3)
    r1[0].metric("⚡ Total consumption", f"{s['total_kwh']:,.0f} kWh",
                 change(s["total_kwh"], p.get("total_kwh")), delta_color="inverse")
    r1[1].metric("🚨 Anomalies detected", f"{s['alerts']:,}",
                 change(s["alerts"], p.get("alerts")), delta_color="inverse")
    r1[2].metric("🌱 Avoidable energy", f"{s['avoidable_kwh']:,.0f} kWh",
                 change(s["avoidable_kwh"], p.get("avoidable_kwh")), delta_color="inverse")
    r2[0].metric("💰 Potential savings", f"₹{s['avoidable_cost']:,.0f}",
                 change(s["avoidable_cost"], p.get("avoidable_cost")), delta_color="inverse")
    r2[1].metric("📅 Average per day", f"{s['total_kwh'] / days:,.0f} kWh")
    r2[2].metric("🏢 Highest consumer", str(top.idxmax()), f"{top.max():,.0f} kWh", delta_color="off")
    st.caption("Percentages compare with the previous period of equal length, when data exists.")

    left, right = st.columns([2, 1])
    with left:
        st.subheader("Energy consumption")
        c1, c2 = st.columns(2)
        grain = c1.radio("Interval", list(RULES), index=1, horizontal=True)
        view = c2.radio("View", ["Campus total", "By building"], horizontal=True)
        if view == "By building":
            t = series(df, grain, True)
            chart(px.line(t, x="timestamp", y="electricity_kwh", color="building_id"))
        else:
            t = series(df, grain)
            chart(px.line(t, x="timestamp", y="electricity_kwh"))
    with right:
        st.subheader("Building ranking")
        bt = building_table().sort_values("Energy (kWh)")
        chart(px.bar(bt, x="Energy (kWh)", y="Building", orientation="h", text="Share (%)"))

    st.subheader("Building status")
    latest = all_df["timestamp"].max()
    names = sorted(all_df["building_id"].unique())
    shares = building_table().set_index("Building")["Share (%)"]
    cols = st.columns(3)
    for i, name in enumerate(names):
        times = all_alerts.loc[all_alerts["building_id"] == name, "timestamp"]
        if (times > latest - pd.Timedelta("1D")).any():
            color, status = "#c4553d", "Alert today"
        elif (times > latest - pd.Timedelta("7D")).any():
            color, status = "#d6c27a", "Watch"
        else:
            color, status = "#7fcf7a", "Good"
        share = float(shares.get(name, 0))
        cols[i % 3].markdown(
            f'<div class="room"><div class="ring" style="background:conic-gradient({color} '
            f'{share * 3.6}deg,#223a2a 0)"><span>{share:.0f}%</span></div><div>'
            f'<b>{html.escape(str(name))}</b><br><small style="color:{color}">{status}</small>'
            f'<br><small>{len(times)} alerts</small></div></div>', unsafe_allow_html=True)
    st.caption("Ring = share of campus energy. Status uses the last day and week of data.")

    st.subheader("Insights")
    hours = df.groupby(df["timestamp"].dt.hour)["electricity_kwh"].mean()
    tips = [f"**{top.idxmax()}** used the most energy ({top.max() / top.sum() * 100:.0f}% of the selection).",
            f"Usage peaks around **{hours.idxmax():02d}:00** on average.",
            f"**{s['alerts']}** unusual readings could have wasted about **{s['avoidable_kwh']:,.0f} kWh** "
            f"(₹{s['avoidable_cost']:,.0f})."]
    for tip in tips:
        st.markdown(f'<div class="insight">{tip}</div>', unsafe_allow_html=True)


def analytics():
    k = st.columns(4)
    k[0].metric("Total", f"{df['electricity_kwh'].sum():,.0f} kWh")
    k[1].metric("Average reading", f"{df['electricity_kwh'].mean():,.1f} kWh")
    k[2].metric("Peak reading", f"{df['electricity_kwh'].max():,.0f} kWh")
    k[3].metric("Readings", f"{len(df):,}")
    t1, t2, t3, t4 = st.tabs(["Hourly", "Daily", "Monthly", "Peaks & distribution"])
    with t1:
        h = df.groupby(df["timestamp"].dt.hour)["electricity_kwh"].mean().reset_index()
        chart(px.bar(h, x="timestamp", y="electricity_kwh", labels={"timestamp": "Hour of day"}))
        pivot = df.pivot_table(index=df["timestamp"].dt.day_name(), columns=df["timestamp"].dt.hour,
                               values="electricity_kwh", aggfunc="mean")
        chart(px.imshow(pivot, aspect="auto", color_continuous_scale="Greens",
                        labels={"x": "Hour", "y": "", "color": "kWh"}))
    with t2:
        chart(px.line(series(df, "Daily", True), x="timestamp", y="electricity_kwh", color="building_id"))
    with t3:
        chart(px.bar(series(df, "Monthly", True), x="timestamp", y="electricity_kwh",
                     color="building_id", barmode="group"))
        st.caption("Compare months side by side. Partial months have lower totals.")
    with t4:
        peaks = df.nlargest(10, "electricity_kwh")[["timestamp", "building_id", "electricity_kwh"]]
        st.subheader("Top 10 peak readings")
        st.dataframe(peaks, hide_index=True)
        chart(px.histogram(df, x="electricity_kwh", nbins=40, labels={"electricity_kwh": "kWh per reading"}))


def buildings():
    t = building_table()
    st.dataframe(t.sort_values("Energy (kWh)", ascending=False), hide_index=True)
    a, b = st.columns(2)
    with a:
        st.subheader("Comparison")
        chart(px.bar(t, x="Building", y="Energy (kWh)", color="Building"))
    with b:
        st.subheader("Savings opportunity")
        chart(px.bar(t, x="Building", y="Savings (₹)", color="Building"))
    st.subheader(f"Trend: {choice}")
    chart(px.line(series(df, "Daily", building is None), x="timestamp", y="electricity_kwh",
                  **({"color": "building_id"} if building is None else {})))
    if building:
        row = t[t["Building"] == building].iloc[0]
        c = st.columns(3)
        c[0].metric("Energy", f"{row['Energy (kWh)']:,.0f} kWh")
        c[1].metric("Alerts", f"{row['Alerts']:,}")
        c[2].metric("Possible savings", f"₹{row['Savings (₹)']:,.0f}")
    else:
        st.caption("Pick a building in the sidebar to see its individual figures.")


def anomalies():
    if alerts.empty:
        st.success("No unusual usage in this period.")
        return
    k = st.columns(3)
    k[0].metric("Anomalies", f"{len(alerts):,}")
    k[1].metric("Buildings affected", alerts["building_id"].nunique())
    k[2].metric("Latest", f"{alerts['timestamp'].max():%d %b %H:%M}")
    a, b = st.columns(2)
    with a:
        st.subheader("By building")
        n = alerts.groupby("building_id").size().reset_index(name="alerts")
        chart(px.bar(n, x="building_id", y="alerts", color="building_id"))
    with b:
        st.subheader("By hour of day")
        n = alerts.groupby(alerts["timestamp"].dt.hour).size().reset_index(name="alerts")
        chart(px.bar(n, x="timestamp", y="alerts", labels={"timestamp": "Hour"}))
    st.subheader("Flagged readings against expected")
    chart(px.scatter(alerts, x="timestamp", y="electricity_kwh", color="building_id",
                     hover_data=["predicted_kwh", "situation"]))
    st.caption("Reading flagged when actual use is well above the expected level for that weekday and hour. "
               "The backend gives no severity levels, so none are shown.")
    st.subheader("Recommended actions")
    for rec, n in alerts["recommendation"].value_counts().items():
        st.markdown(f'<div class="insight"><b>{n}×</b> {html.escape(str(rec))}</div>', unsafe_allow_html=True)
    st.subheader("Anomaly history")
    t = alerts[["timestamp", "building_id", "electricity_kwh", "predicted_kwh", "situation", "recommendation"]]
    st.dataframe(t, hide_index=True)


def forecast():
    future = forecast_next_day(df)
    peak = future.groupby("timestamp")["kwh"].sum()
    mae = (df["electricity_kwh"] - df["predicted_kwh"]).abs().mean()
    k = st.columns(4)
    k[0].metric("Next 24 hours", f"{future['kwh'].sum():,.0f} kWh")
    k[1].metric("Predicted peak", f"{peak.max():,.0f} kWh", f"{peak.idxmax():%H:%M}", delta_color="off")
    k[2].metric("Estimated cost", f"₹{future['kwh'].sum() * ss['tariff']:,.0f}")
    k[3].metric("Baseline error (MAE)", f"{mae:,.1f} kWh", help="Average gap between actual and expected readings.")
    past = df.groupby("timestamp")["electricity_kwh"].sum().tail(72).reset_index()
    past["type"], past["kwh"] = "Actual (last 3 days)", past["electricity_kwh"]
    nxt = peak.reset_index()
    nxt["type"], nxt["kwh"] = "Forecast (next 24 h)", nxt["kwh"]
    chart(px.line(pd.concat([past[["timestamp", "kwh", "type"]], nxt[["timestamp", "kwh", "type"]]]),
                  x="timestamp", y="kwh", color="type"))
    st.caption("Forecast = median usage for each weekday and hour. It is a baseline, not a machine-learning model.")


def savings():
    ss["share"] = st.slider("Share of excess usage you can avoid (%)", 0, 100, int(ss["share"]), 5)
    ss["tariff"] = st.number_input("Tariff (₹ per kWh)", 0.0, 100.0, float(ss["tariff"]), 0.5)
    s = summary(building, start, end)
    k = st.columns(3)
    k[0].metric("Avoidable energy", f"{s['avoidable_kwh']:,.0f} kWh")
    k[1].metric("Estimated savings", f"₹{s['avoidable_cost']:,.0f}")
    k[2].metric("Alerts behind it", f"{s['alerts']:,}")
    t = building_table()
    chart(px.bar(t, x="Building", y="Savings (₹)", color="Building"))
    st.dataframe(t[["Building", "Alerts", "Avoidable (kWh)", "Savings (₹)"]], hide_index=True)
    st.subheader("Recommendations")
    if alerts.empty:
        st.success("No savings opportunities found in this period.")
    for rec, n in alerts["recommendation"].value_counts().items():
        st.markdown(f'<div class="insight"><b>{n} cases:</b> {html.escape(str(rec))}</div>', unsafe_allow_html=True)


def reports():
    st.write(f"**GreenCampus AI report** · {choice} · {start:%d %b %Y} to {end:%d %b %Y} · "
             f"generated {date.today():%d %b %Y}")
    st.caption("CSV exports are available now. PDF and Excel reports are planned.")
    daily = series(df, "Daily", True).rename(columns={"electricity_kwh": "actual_kwh"})
    files = {"Energy consumption (daily)": daily, "Building-wise report": building_table(),
             "Anomaly report": alerts, "Forecast, next 24 hours": forecast_next_day(df),
             "Potential savings": building_table()[["Building", "Alerts", "Avoidable (kWh)", "Savings (₹)"]]}
    for i, (name, frame) in enumerate(files.items()):
        a, b = st.columns([3, 1])
        a.write(f"**{name}** · {len(frame):,} rows")
        b.download_button("Download CSV", frame.to_csv(index=False), f"{name.split(',')[0].lower().replace(' ', '_')}.csv",
                          "text/csv", key=f"dl{i}")


{"Overview": overview, "Energy Analytics": analytics, "Building Management": buildings,
 "Anomaly Detection": anomalies, "Forecasting & Predictions": forecast,
 "Energy Savings": savings, "Reports & Exports": reports}[page]()
