import os
import tempfile
import unittest

import pandas as pd

from backend import services
from backend.savings import calculate_savings


def frame(**override):
    data = {"timestamp": ["2026-12-07 11:00"], "building_id": [1],
            "electricity_kwh": [95.0], "predicted_kwh": [18.0], "anomaly": [1]}
    data.update(override)
    return pd.DataFrame(data)


class BackendTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        os.environ["GREENCAMPUS_DB"] = os.path.join(self.tmp.name, "t.db")

    def tearDown(self):
        self.tmp.cleanup()

    def test_empty_database(self):
        self.assertEqual(len(services.get_anomaly_alerts()), 0)
        self.assertEqual(services.get_summary()["total_kwh"], 0)

    def test_reupload_does_not_duplicate_and_clears_alert(self):
        services.save_readings(frame())
        services.save_readings(frame())
        self.assertEqual(len(services.get_readings()), 1)
        self.assertEqual(len(services.get_anomaly_alerts()), 1)
        services.save_readings(frame(anomaly=[0]))
        self.assertEqual(len(services.get_anomaly_alerts()), 0)

    def test_rejects_bad_input(self):
        for bad in (frame(anomaly=[-1]), frame(electricity_kwh=[-5]),
                    frame(electricity_kwh=[None]), frame(timestamp=["08:00"]),
                    frame().drop(columns="building_id")):
            with self.assertRaises(ValueError):
                services.save_readings(bad)
        self.assertEqual(len(services.get_readings()), 0)

    def test_missing_prediction_and_zone(self):
        services.save_readings(frame().drop(columns="predicted_kwh"))
        self.assertEqual(services.get_summary()["avoidable_kwh"], 0)
        self.assertEqual(services.get_readings()["zone"][0], "Unassigned")

    def test_savings(self):
        self.assertEqual(calculate_savings(frame().iloc[0].to_dict(), tariff=8),
                         {"kwh": 77.0, "cost": 616.0})

    def test_repeated(self):
        times = [f"2026-12-07 {h}:00" for h in (10, 11, 12)]
        services.save_readings(pd.DataFrame({
            "timestamp": times, "building_id": [1] * 3,
            "electricity_kwh": [40] * 3, "anomaly": [1] * 3}))
        self.assertEqual(services.get_anomaly_alerts()["situation"][0], "repeated")


if __name__ == "__main__":
    unittest.main()
