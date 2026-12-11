"""Rule-based suggestions. They name things to check, never a confirmed fault."""
import pandas as pd

NIGHT_START, NIGHT_END = 22, 6   # 10 pm to 6 am
SPIKE_RATIO = 1.5                # actual / expected

RULES = {
    "low_usage": "Consumption is far below expected. Check the meter and data feed.",
    "repeated": "Unusual usage keeps recurring. Review this building's consumption pattern and electrical systems.",
    "night": "High night-time consumption. Check whether equipment was left running.",
    "weekend": "High weekend consumption. Review operating schedules and equipment usage.",
    "spike": "Sudden spike. Inspect equipment and verify the meter readings.",
    "general": "Unusual consumption. Compare with the room timetable and inspect if it continues.",
}


def classify(row, recent_anomalies=1):
    time = pd.Timestamp(row["timestamp"])
    actual = row["electricity_kwh"]
    expected = row.get("predicted_kwh")
    has_expected = pd.notna(expected)

    if has_expected and actual < expected:
        return "low_usage"
    if recent_anomalies >= 3:
        return "repeated"
    if time.hour >= NIGHT_START or time.hour < NIGHT_END:
        return "night"
    if time.dayofweek >= 5:
        return "weekend"
    if has_expected and actual >= SPIKE_RATIO * expected:
        return "spike"
    return "general"


def get_recommendation(row, recent_anomalies=1):
    """Return suggestion text for a reading, or None if it is not anomalous."""
    if not row.get("anomaly"):
        return None
    return RULES[classify(row, recent_anomalies)]
