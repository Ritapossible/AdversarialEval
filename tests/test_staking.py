#!/usr/bin/env python3
"""Offline tests for staking assurance (integrations/staking): no network, no payments."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from integrations.staking.beacon import missed, shortfall_gwei  # noqa: E402
from integrations.staking.specialists import answered_gwei, score  # noqa: E402


class Specialists(unittest.TestCase):
    def test_score(self):
        t = [1891000000000]
        self.assertEqual(score(answered_gwei({"effective_balance": 1891000000000}), t), "correct")
        self.assertEqual(score(answered_gwei({"effective_balance": 1891}), t), "unit_error")
        self.assertEqual(score(answered_gwei({"effective_balance": 32000000000}), t), "wrong")   # assumed 32 ETH
        self.assertEqual(score(answered_gwei(None), t), "no_answer")
        self.assertEqual(score(0.0, [0]), "correct")                                            # withdrawn


class Rewards(unittest.TestCase):
    def test_missed_and_shortfall(self):
        ideal = (100, 200, 100, 0)
        self.assertEqual(missed((0, -200, -100, 0))["offline"], True)
        self.assertEqual(missed((100, 200, 100, 0)), {"source": False, "target": False, "head": False, "offline": False})
        self.assertEqual(shortfall_gwei((0, 200, 100, 0), ideal), 100)


if __name__ == "__main__":
    unittest.main()
