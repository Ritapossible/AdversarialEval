#!/usr/bin/env python3
"""Offline tests for security-operations triage (integrations/soc): no network, no payments."""
import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from integrations.soc.triage import SECOND, reading, two_operator  # noqa: E402


class Rules(unittest.TestCase):
    def test_reading(self):
        self.assertEqual(reading("url", {"malicious": True}), "bad")
        self.assertEqual(reading("url", {"malicious": "false"}), "good")
        self.assertEqual(reading("cert", {"certificate_valid": False}), "bad")
        self.assertIsNone(reading("hash", {"verdict": "unknown"}))
        self.assertIsNone(reading("hash", None))

    def test_two_operators_never_guess(self):
        self.assertEqual(two_operator("url", {"malicious": True}, {"malicious": True})["decision"], "GENUINE")
        self.assertEqual(two_operator("url", {"malicious": False}, {"malicious": False})["decision"], "FALSE_ALARM")
        self.assertEqual(two_operator("url", {"malicious": True}, {"malicious": False})["decision"], "INCOMPLETE")
        self.assertEqual(two_operator("cert", {"certificate_valid": False}, None)["decision"], "INCOMPLETE")


class Data(unittest.TestCase):
    def test_alerts_are_balanced_and_sourced(self):
        al = json.loads((ROOT / "integrations/soc/data/alerts.json").read_text())["alerts"]
        self.assertEqual(len(al), 20)
        self.assertEqual(sum(a["key"] == "GENUINE" for a in al), 10)
        self.assertTrue(all(a["source_url"].startswith("https://") for a in al))
        self.assertTrue(all(k in SECOND for k in {a["kind"] for a in al}))


if __name__ == "__main__":
    unittest.main()
