CREATE TABLE IF NOT EXISTS readings (
    id              INTEGER PRIMARY KEY,
    timestamp       TEXT NOT NULL,              -- 'YYYY-MM-DD HH:MM:SS'
    building_id     TEXT NOT NULL,
    zone            TEXT NOT NULL DEFAULT 'Unassigned',
    electricity_kwh REAL NOT NULL CHECK (electricity_kwh >= 0),
    predicted_kwh   REAL,                       -- expected load; may be empty
    anomaly         INTEGER NOT NULL DEFAULT 0 CHECK (anomaly IN (0, 1)),
    anomaly_score   REAL,
    UNIQUE (building_id, timestamp)
);

-- One row per flagged reading. Time, building and kWh come from readings.
CREATE TABLE IF NOT EXISTS anomaly_alerts (
    id             INTEGER PRIMARY KEY,
    reading_id     INTEGER NOT NULL UNIQUE REFERENCES readings(id) ON DELETE CASCADE,
    situation      TEXT NOT NULL,
    recommendation TEXT NOT NULL
);
