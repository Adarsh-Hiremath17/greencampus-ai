"""The only module the Streamlit app needs to import."""
import numpy as np
import pandas as pd

from backend.recommendations import RULES, classify
from backend.savings import DEFAULT_RECOVERABLE, DEFAULT_TARIFF, calculate_savings
from database.db import connect

REQUIRED = ["timestamp", "building_id", "electricity_kwh"]
COLUMNS = REQUIRED + ["zone", "predicted_kwh", "anomaly", "anomaly_score"]


def _clean(df):
    """Validate Member 1's output and normalise types. Raises ValueError."""
    missing = [c for c in REQUIRED if c not in df.columns]
    if missing:
        raise ValueError(f"Missing columns: {', '.join(missing)}")
    df = df.copy().reset_index(drop=True)
    for col, default in [("zone", "Unassigned"), ("predicted_kwh", np.nan),
                         ("anomaly", 0), ("anomaly_score", np.nan)]:
        if col not in df.columns:
            df[col] = default

    if df[["timestamp", "building_id"]].isna().any().any():
        raise ValueError("timestamp and building_id cannot be empty")
    if not pd.api.types.is_datetime64_any_dtype(df["timestamp"]):
        # Full dates only, so '08:00' is rejected rather than guessed.
        df["timestamp"] = pd.to_datetime(df["timestamp"], format="ISO8601")
    df["timestamp"] = df["timestamp"].dt.strftime("%Y-%m-%d %H:%M:%S")
    df["building_id"] = df["building_id"].astype(str)
    df["zone"] = df["zone"].fillna("Unassigned").astype(str)

    for col in ["electricity_kwh", "predicted_kwh", "anomaly_score"]:
        df[col] = pd.to_numeric(df[col])
    kwh = df["electricity_kwh"]
    if not (np.isfinite(kwh) & (kwh >= 0)).all():
        raise ValueError("electricity_kwh must be a number >= 0 in every row")
    if not df["anomaly"].isin([0, 1]).all():
        raise ValueError("anomaly must be 0 or 1 (convert Isolation Forest's -1/1 first)")
    df["anomaly"] = df["anomaly"].astype(int)
    return df[COLUMNS]


def _refresh_alerts(conn, buildings):
    """Rebuild alerts, so re-uploads and late-arriving history stay correct."""
    for building in buildings:
        conn.execute("DELETE FROM anomaly_alerts WHERE reading_id IN "
                     "(SELECT id FROM readings WHERE building_id = ?)", (building,))
        rows = pd.read_sql_query(
            "SELECT * FROM readings WHERE building_id = ? AND anomaly = 1 "
            "ORDER BY timestamp", conn, params=(building,))
        times = pd.to_datetime(rows["timestamp"])
        for i, row in enumerate(rows.to_dict("records")):
            recent = int(((times > times[i] - pd.Timedelta("24h")) & (times <= times[i])).sum())
            situation = classify(row, recent)
            conn.execute(
                "INSERT INTO anomaly_alerts (reading_id, situation, recommendation) "
                "VALUES (?, ?, ?)", (row["id"], situation, RULES[situation]))


def save_readings(df):
    """Insert or update readings and their alerts. Returns rows processed."""
    df = _clean(df)
    records = df.astype(object).where(df.notna(), None).to_dict("records")
    updates = ", ".join(f"{c} = excluded.{c}" for c in COLUMNS
                        if c not in ("timestamp", "building_id"))
    sql = (f"INSERT INTO readings ({', '.join(COLUMNS)}) "
           f"VALUES ({', '.join(':' + c for c in COLUMNS)}) "
           f"ON CONFLICT (building_id, timestamp) DO UPDATE SET {updates}")
    with connect() as conn:
        conn.executemany(sql, records)
        _refresh_alerts(conn, df["building_id"].unique())
    return len(records)


def _query(select, building_id=None, start=None, end=None, order="r.timestamp"):
    where, params = [], []
    if building_id is not None:
        where.append("r.building_id = ?")
        params.append(str(building_id))
    for value, op in [(start, ">="), (end, "<=")]:
        if value is not None:
            where.append(f"r.timestamp {op} ?")
            params.append(pd.Timestamp(value).strftime("%Y-%m-%d %H:%M:%S"))
    clause = f" WHERE {' AND '.join(where)}" if where else ""
    with connect() as conn:
        return pd.read_sql_query(f"{select}{clause} ORDER BY {order}", conn,
                                 params=params, parse_dates=["timestamp"])


def get_readings(building_id=None, start=None, end=None):
    return _query("SELECT r.* FROM readings r", building_id, start, end)


def get_anomaly_alerts(building_id=None, start=None, end=None):
    """Newest first, with the recommendation for each alert."""
    return _query(
        "SELECT r.timestamp, r.building_id, r.zone, r.electricity_kwh, r.predicted_kwh, "
        "r.anomaly, r.anomaly_score, a.situation, a.recommendation "
        "FROM anomaly_alerts a JOIN readings r ON r.id = a.reading_id",
        building_id, start, end, order="r.timestamp DESC")


def get_summary(building_id=None, start=None, end=None,
                tariff=DEFAULT_TARIFF, recoverable=DEFAULT_RECOVERABLE):
    """Numbers for the dashboard cards, over the chosen period."""
    df = get_readings(building_id, start, end)
    savings = [calculate_savings(r, tariff, recoverable) for r in df.to_dict("records")]
    kwh = sum(s["kwh"] for s in savings)
    return {
        "total_kwh": round(float(df["electricity_kwh"].sum()), 2),
        "alerts": int(df["anomaly"].sum()),
        "avoidable_kwh": round(kwh, 2),
        "avoidable_cost": round(kwh * tariff, 2),
        "period_start": df["timestamp"].min() if len(df) else None,
        "period_end": df["timestamp"].max() if len(df) else None,
    }
