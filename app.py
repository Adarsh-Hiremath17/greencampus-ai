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

from backend.services import get_readings
from frontend import alerts, dashboard, predictions, upload

st.set_page_config(page_title="GreenCampus AI", layout="wide")
st.sidebar.title("GreenCampus AI")
page = st.sidebar.radio("Go to", ["Overview", "Anomaly alerts",
                                  "Forecast and savings", "Upload dataset"])

if page == "Upload dataset":
    upload.show()
    st.stop()

readings = get_readings()
if readings.empty:
    st.info("No data yet. Open 'Upload dataset' and add a CSV.")
    st.stop()

choice = st.sidebar.selectbox(
    "Building or zone", ["All"] + sorted(readings["building_id"].unique()))
building = None if choice == "All" else choice
tariff = st.sidebar.number_input("Tariff (₹ per kWh)", min_value=0.0, value=8.0, step=0.5)
if building:
    readings = readings[readings["building_id"] == building]

if page == "Overview":
    dashboard.show(readings, building, tariff)
elif page == "Anomaly alerts":
    alerts.show(building)
else:
    predictions.show(readings, building, tariff)
