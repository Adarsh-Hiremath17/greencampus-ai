"""Potentially avoidable energy = excess above expected load on flagged readings."""
import pandas as pd

DEFAULT_TARIFF = 8.0        # assumed, rupees per kWh
DEFAULT_RECOVERABLE = 1.0   # assumed share of the excess that can be avoided


def calculate_savings(row, tariff=DEFAULT_TARIFF, recoverable=DEFAULT_RECOVERABLE):
    """Return {'kwh': ..., 'cost': ...} for one reading."""
    if tariff < 0 or not 0 <= recoverable <= 1:
        raise ValueError("tariff must be >= 0 and recoverable between 0 and 1")
    expected = row.get("predicted_kwh")
    kwh = 0.0
    if row.get("anomaly") and pd.notna(expected):
        kwh = max(row["electricity_kwh"] - expected, 0) * recoverable
    return {"kwh": round(kwh, 2), "cost": round(kwh * tariff, 2)}
