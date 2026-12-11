"""Run: python demo.py  (uses made-up data in a throwaway database)."""
import os
import tempfile

os.environ["GREENCAMPUS_DB"] = os.path.join(tempfile.mkdtemp(), "demo.db")

import pandas as pd
from backend.services import get_anomaly_alerts, get_summary, save_readings

df = pd.DataFrame({
    "timestamp": ["2026-12-07 10:00", "2026-12-07 11:00", "2026-12-08 02:00"],
    "building_id": [1, 1, 1],
    "zone": ["Computer laboratory"] * 3,
    "electricity_kwh": [17.0, 95.0, 30.0],
    "predicted_kwh": [16.0, 18.0, 6.0],
    "anomaly": [0, 1, 1],
    "anomaly_score": [0.30, -0.15, -0.08],
})
print("Saved:", save_readings(df))
print(get_anomaly_alerts()[["timestamp", "electricity_kwh", "situation"]].to_string(index=False))
print(get_summary())
