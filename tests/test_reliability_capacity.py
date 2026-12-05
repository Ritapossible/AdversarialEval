#!/usr/bin/env python3
"""Offline tests for predictive reliability and capacity planning (integrations/netintel)."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from integrations.netintel.atlas_events import connected_at, outages  # noqa: E402
from integrations.netintel.capacity import congested, pick, site_stats  # noqa: E402
from integrations.netintel.reliability import DAY, features, label, recent_rule, score  # noqa: E402


class Events(unittest.TestCase):
    def test_outages_and_state(self):
        ev = [[100, 1, "disconnect", 7], [4000, 1, "connect", None], [5000, 2, "disconnect", 9]]
        out = outages(ev, 0, 10000, {1, 2})
        self.assertEqual(out[1], [(100, 4000)])
        self.assertEqual(out[2], [(5000, 10000)])          # still down at the end: counted to the end
        self.assertEqual(connected_at(ev, 4500), {1: True})


class Reliability(unittest.TestCase):
    def test_label_rule_and_score(self):
        T = 100 * DAY
        out = {1: [(T - 5 * DAY, T - 5 * DAY + 7200)], 2: [(T + DAY, T + DAY + 7200)], 3: []}
        self.assertEqual(recent_rule(out, T, [1, 2, 3]), [1])
        lab = label(out, T, [1, 2, 3])
        self.assertTrue(lab[2]["long_outage"])
        self.assertEqual(score([2], lab)["outage_hours_covered"], 1.0)
        X = features(out, T, {1: 7, 2: 7, 3: 9}, [1, 2, 3])
        self.assertGreater(X[1][0], X[3][0])


class Capacity(unittest.TestCase):
    def test_busy_hour_inflation(self):
        rows = []
        for d in range(8):
            for h, rtt in ((4, 20.0), (20, 45.0), (12, 25.0)):
                rows.append([d * 86400 + h * 3600, rtt, 3])
        s = site_stats(rows, lon=0.0)
        self.assertEqual((s["inflation_ms"], congested(s)), (25.0, True))
        self.assertIsNone(site_stats(rows[:6], lon=0.0)["inflation_ms"])   # too few days
        stats = {1: {"median_rtt_ms": 90, "inflation_ms": 1}, 2: {"median_rtt_ms": 30, "inflation_ms": 25}}
        self.assertEqual(pick(stats, 1, "median_rtt_ms"), [1])
        self.assertEqual(pick(stats, 1, "inflation_ms"), [2])


if __name__ == "__main__":
    unittest.main()
