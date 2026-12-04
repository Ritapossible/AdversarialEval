#!/usr/bin/env python3
"""Offline tests for weather-claim adjustment (integrations/claims)."""
import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from integrations.claims.adjust import archive_calm, fact_reading, research_reading  # noqa: E402
from integrations.claims.noaa import km, qualifying  # noqa: E402


class Rules(unittest.TestCase):
    def test_policy_peril(self):
        ev = [{"date": "2024-05-01", "lat": 40.0, "lon": -100.0, "type": "Hail", "magnitude": 1.0},
              {"date": "2024-05-01", "lat": 40.0, "lon": -100.0, "type": "Hail", "magnitude": 0.75},
              {"date": "2024-05-02", "lat": 40.0, "lon": -100.0, "type": "Thunderstorm Wind", "magnitude": 49}]
        self.assertEqual(len(qualifying(ev, 40.1, -100.0, "2024-05-01")), 1)   # about 11 km away, 1.00 in
        self.assertEqual(qualifying(ev, 41.0, -100.0, "2024-05-01"), [])        # about 111 km away
        self.assertEqual(qualifying(ev, 40.0, -100.0, "2024-05-02"), [])        # 49 kt is below the limit
        self.assertAlmostEqual(km((0, 0), (0, 1)), 111.2, places=0)

    def test_readings(self):
        self.assertEqual(research_reading({"answer": "Yes. NOAA recorded 1.75 inch hail"}), "yes")
        self.assertEqual(research_reading({"answer": "No qualifying report was found"}), "no")
        self.assertIsNone(research_reading({"answer": "I could not verify this"}))
        self.assertEqual(fact_reading({"verdict": "False"}), "no")
        self.assertIsNone(fact_reading({"verdict": "Unverified"}))
        self.assertTrue(archive_calm({"precipitation_mm": 0, "gust_kmh": 20}))
        self.assertFalse(archive_calm({"precipitation_mm": 12, "gust_kmh": 70}))

    def test_claim_set(self):
        cl = json.loads((ROOT / "integrations/claims/data/claims.json").read_text())["claims"]
        self.assertEqual((len(cl), sum(c["key"] == "PAY" for c in cl)), (12, 6))


if __name__ == "__main__":
    unittest.main()
