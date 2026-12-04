#!/usr/bin/env python3
"""Offline tests for visual inspection (integrations/inspection)."""
import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from integrations.inspection.inspect import consensus  # noqa: E402


class Inspection(unittest.TestCase):
    def test_consensus_holds_disagreement(self):
        self.assertEqual(consensus("PASS", "PASS"), "PASS")
        self.assertEqual(consensus("REJECT", "REJECT"), "REJECT")
        self.assertEqual(consensus("PASS", "REJECT"), "HOLD")
        self.assertEqual(consensus(None, "PASS"), "HOLD")

    def test_set_is_balanced_with_references(self):
        s = json.loads((ROOT / "integrations/inspection/data/set.json").read_text())
        items = s["items"]
        self.assertEqual(sum(i["role"] == "defective" for i in items), 48)
        self.assertEqual(sum(i["role"] == "good" for i in items), 48)
        self.assertEqual(sorted(i["category"] for i in items if i["role"] == "reference"), sorted(s["specs"]))
        self.assertTrue(all((ROOT / "integrations/inspection/data" / i["image"]).exists() for i in items))


if __name__ == "__main__":
    unittest.main()
