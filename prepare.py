"""Turns uploaded CSVs into the backend's format. No Streamlit code here."""
import pandas as pd


def from_wide(raw, columns, time_col="timestamp"):
    """One column per building (BDG2 layout) -> one row per building per time."""
    return raw.melt(time_col, columns, "building_id", "electricity_kwh").rename(
        columns={time_col: "timestamp"})


def from_long(raw, time_col, building_col, kwh_col):
    picked = [time_col, building_col, kwh_col]
    if len(set(picked)) != 3:
        raise ValueError("Choose three different columns")
    df = raw.rename(columns=dict(zip(picked, ["timestamp", "building_id", "electricity_kwh"])))
    keep = ["timestamp", "building_id", "electricity_kwh", "zone",
            "predicted_kwh", "anomaly", "anomaly_score"]
    return df[[c for c in keep if c in df.columns]]


def add_baseline(df):
    """Clean values and fill in expected load and anomaly flags if the file has none."""
    df = df.copy()
    df["timestamp"] = pd.to_datetime(df["timestamp"])
    df["electricity_kwh"] = pd.to_numeric(df["electricity_kwh"], errors="coerce")
    df = df.dropna(subset=["timestamp", "building_id", "electricity_kwh"])
    df = df[df["electricity_kwh"] >= 0]
    if df.empty:
        raise ValueError("No usable rows. Check the columns you chose.")
    if "predicted_kwh" not in df.columns:
        keys = [df["building_id"], df["timestamp"].dt.day_of_week, df["timestamp"].dt.hour]
        df["predicted_kwh"] = df.groupby(keys)["electricity_kwh"].transform("median")
    if "anomaly" not in df.columns:
        df["anomaly"] = ((df["electricity_kwh"] > 1.5 * df["predicted_kwh"])
                         & (df["predicted_kwh"] > 0)).astype(int)
    return df


def forecast_next_day(df):
    """Median load for the same weekday and hour, for the 24 hours after the data ends."""
    frames = []
    for building, group in df.groupby("building_id"):
        t = group["timestamp"]
        usual = group.groupby([t.dt.day_of_week, t.dt.hour])["electricity_kwh"].median()
        hours = pd.date_range(t.max().floor("h") + pd.Timedelta("1h"), periods=24, freq="h")
        values = [usual.get((h.dayofweek, h.hour)) for h in hours]
        frames.append(pd.DataFrame({"timestamp": hours, "building_id": building, "kwh": values}))
    return pd.concat(frames, ignore_index=True)
