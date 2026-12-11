# GreenCampus AI: backend

    pip install -r requirements.txt
    python demo.py
    python -m unittest

## For Member 1 (ML): DataFrame to pass in
Required: `timestamp` (full date and time), `building_id`, `electricity_kwh`.
Optional: `zone`, `predicted_kwh` (expected load for that timestamp), `anomaly` (0 or 1, not -1/1), `anomaly_score`.
Without `predicted_kwh`, savings are zero.

## For Member 3 (frontend): `backend/services.py`
- `save_readings(df)` -> rows processed; raises `ValueError` with a message to show the user
- `get_readings(building_id, start, end)` -> DataFrame
- `get_anomaly_alerts(building_id, start, end)` -> DataFrame, newest first, with recommendations
- `get_summary(building_id, start, end, tariff, recoverable)` -> dict for dashboard cards

All filters are optional. An `end` given as a date only means midnight at the start of that day.

## Assumptions to state in the report
Tariff 8 rupees/kWh; 100% of excess on flagged readings counted as avoidable (an upper bound);
night is 10 pm to 6 am; spike is 1.5x expected; "repeated" is 3 flags in 24 hours.
