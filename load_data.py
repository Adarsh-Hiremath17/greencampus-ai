"""Usage: python load_data.py path/to/electricity.csv  (BDG2 wide format)"""
import sys

import pandas as pd

from backend.services import get_summary, save_readings

BUILDINGS = 3      # how many building columns to load
HOURS = 24 * 90    # latest 90 days

wide = pd.read_csv(sys.argv[1])
if "timestamp" not in wide.columns:
    sys.exit(f"No 'timestamp' column. Columns found: {list(wide.columns[:10])}")
wide["timestamp"] = pd.to_datetime(wide["timestamp"])
wide = wide.sort_values("timestamp").tail(HOURS)
names = [c for c in wide.columns if c != "timestamp"][:BUILDINGS]

df = wide.melt("timestamp", names, "building_id", "electricity_kwh").dropna()
df = df[df["electricity_kwh"] >= 0]

# Temporary baseline until the ML model is ready: usual load for that weekday and hour.
keys = [df["building_id"], df["timestamp"].dt.dayofweek, df["timestamp"].dt.hour]
df["predicted_kwh"] = df.groupby(keys)["electricity_kwh"].transform("median")
df["anomaly"] = ((df["electricity_kwh"] > 1.5 * df["predicted_kwh"])
                 & (df["predicted_kwh"] > 0)).astype(int)

print("Saved:", save_readings(df))
print(get_summary())
