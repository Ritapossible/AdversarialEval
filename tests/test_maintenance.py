#!/usr/bin/env python3
"""Offline tests for predictive maintenance (integrations/maintenance): no network, no data download."""
import sys
import unittest
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from integrations.maintenance.predict import features, fit, model_prior, outcome, rule_flag, score  # noqa: E402


def drive(m="A", s5=0, failed=None, hist5=0):
    return {"model": m, "capacity_tb": 16, "smart_5_raw": s5, "smart_187_raw": 0, "smart_188_raw": 0, "smart_197_raw": 0,
            "smart_198_raw": 0, "smart_9_raw": 20000, "smart_194_raw": 30, "failed_on": failed,
            "history": [{"smart_5_raw": hist5, "smart_197_raw": 0, "smart_198_raw": 0}]}


class Policies(unittest.TestCase):
    def test_rule_and_costs(self):
        self.assertTrue(rule_flag(drive(s5=3)))
        self.assertFalse(rule_flag(drive()))
        o = outcome({"a", "b", "c"}, {"a", "z"}, 100)
        self.assertEqual((o["caught"], o["false_alarms"], o["missed"]), (1, 2, 1))
        self.assertEqual(o["saving_vs_run_to_failure_usd"], 700 - 600)

    def test_model_learns_reallocated_sectors(self):
        rng = np.random.default_rng(0)
        fleet = {}
        for i in range(400):
            bad = i < 40
            fleet[str(i)] = drive(s5=int(rng.integers(50, 500)) if bad else 0, failed="2025-01-01" if bad and i < 30 else None)
        prior = model_prior(fleet)
        X = np.array([features(d, prior) for d in fleet.values()])
        y = np.array([1.0 if d["failed_on"] else 0.0 for d in fleet.values()])
        m = fit(X, y)
        s = score(m, X)
        self.assertGreater(s[:30].mean(), s[100:].mean())


if __name__ == "__main__":
    unittest.main()
