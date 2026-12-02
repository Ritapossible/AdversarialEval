#!/usr/bin/env python3
"""Offline tests for network business-impact intelligence (integrations/netintel): no network, no payments.

    python tests/test_netintel.py
"""
import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from integrations.netintel import engine, sla  # noqa: E402
from integrations.netintel.evidence import WeatherEvidence, judge_weather  # noqa: E402
from integrations.netintel.statseeker import FixtureSource, envelope, rows  # noqa: E402

SC = ROOT / "integrations" / "netintel" / "scenarios"
SEVERE = lambda s: {"check": "verified", "severe": True}  # noqa: E731


def load(name):
    cat = json.loads((SC / name / "catalog.json").read_text())
    src = FixtureSource(SC / name / "statseeker")
    return cat, src.get("cdt_device"), src.get("cdt_port")


class Statseeker(unittest.TestCase):
    def test_envelope_round_trip_and_errors(self):
        self.assertEqual(rows(envelope("cdt_device", [{"id": 1}])), [{"id": 1}])
        with self.assertRaises(ValueError):
            rows({"data": {"success": False, "errmsg": "bad token"}})


class Engine(unittest.TestCase):
    def test_one_incident_per_root(self):
        cat, dev, ports = load("pharmacy")
        ids = [i["id"] for i in engine.assess(cat, dev, ports)["incidents"]]
        self.assertEqual(sum(i.startswith("circuit_loss:P061") for i in ids), 1)  # 5 devices, one circuit

    def test_verified_storm_leaves_the_recovery_queue(self):
        cat, dev, ports = load("retail")
        b = engine.assess(cat, dev, ports)
        c = engine.assess(cat, dev, ports, SEVERE)
        self.assertIn("regional_dark:FL-West", b["recovery_queue"])        # cause unknown: stays actionable
        self.assertEqual(c["emergency_path"], ["regional_dark:FL-West"])
        self.assertEqual(c["recovery_queue"][0], "saturation:DC07:Gi0/0")

    def test_unverified_evidence_changes_nothing(self):
        cat, dev, ports = load("retail")
        bad = lambda s: {"check": "contradicted", "severe": None}  # noqa: E731
        self.assertEqual(engine.assess(cat, dev, ports, bad)["recovery_queue"],
                         engine.assess(cat, dev, ports)["recovery_queue"])

    def test_patient_safety_outranks_revenue(self):
        cat, dev, ports = load("pharmacy")
        q = engine.assess(cat, dev, ports, SEVERE)["recovery_queue"]
        self.assertEqual(q[0], "circuit_loss:P061")
        self.assertLess(q.index("interface_down:P077:Vlan40"), q.index("interface_down:P090:Vlan50"))


class Evidence(unittest.TestCase):
    TRUTH_STORM = {"temp_max_c": 24.3, "precipitation_mm": 238.3, "gust_kmh": 153.0, "severe": True}
    TRUTH_CALM = {"temp_max_c": 23.9, "precipitation_mm": 0.0, "gust_kmh": 28.4, "severe": False}

    def test_judge(self):
        storm = {"temp_max_c": 24.4, "precipitation_mm": None, "condition": "HEAVY RAIN; FOG"}
        self.assertEqual(judge_weather(storm, self.TRUTH_STORM)["severe"], True)
        self.assertEqual(judge_weather(storm, self.TRUTH_CALM)["check"], "contradicted")   # a storm that wasn't
        self.assertEqual(judge_weather({"temp_max_c": 31.0}, self.TRUTH_CALM)["check"], "contradicted")
        self.assertEqual(judge_weather({"temp_max_c": 24.0, "condition": "Clear"}, self.TRUTH_CALM)["severe"], False)
        self.assertEqual(judge_weather(None, self.TRUTH_CALM)["check"], "no answer")
        self.assertIsNone(judge_weather(storm, None)["severe"])

    def test_cache_never_pays_twice(self):
        import tempfile
        calls = []
        ask = lambda i, p: calls.append(p) or {"ok": True, "result": {"temp_max_c": 24.4, "condition": "HEAVY RAIN"},  # noqa: E731
                                               "cost_usd": 0.01, "receipt": "0x" + "a" * 64}
        with tempfile.TemporaryDirectory() as d:
            w = WeatherEvidence(Path(d), ask=ask, archive=lambda la, lo, dt: self.TRUTH_STORM)
            w.get("Tampa, FL", 27.95, -82.46, "2024-10-09")
            w2 = WeatherEvidence(Path(d), ask=ask, archive=lambda la, lo, dt: self.TRUTH_STORM)
            self.assertEqual(w2.get("Tampa, FL", 27.95, -82.46, "2024-10-09")["check"], "verified")
        self.assertEqual(len(calls), 1)


class SLA(unittest.TestCase):
    def setUp(self):
        d = SC / "sla"
        self.contract = json.loads((d / "contract.json").read_text())
        self.claims = {c["claim"]: c for c in json.loads((d / "claims.json").read_text())}
        self.loss = {r["site"]: r["ping_lost_percent"]["vals"] for r in FixtureSource(d / "statseeker").get("cdt_device")}

    def run_claim(self, cid, mode, severe=None):
        c = self.claims[cid]
        w = (lambda claim, day: {"check": "verified", "severe": severe.get(day, False)}) if severe is not None else None
        return sla.assess_claim(c, self.loss[c["site"]], self.contract, mode, w)

    def test_modes(self):
        sev = {"2024-10-09": True, "2024-07-08": True, "2024-08-14": False}
        self.assertEqual(self.run_claim("S1", "naive")["credit_usd"], 375)
        self.assertEqual(self.run_claim("S3", "naive")["decision"], "valid")          # ignores maintenance
        self.assertEqual(self.run_claim("S3", "contract")["decision"], "not valid")
        self.assertEqual(self.run_claim("S2", "contract")["decision"], "needs review")
        self.assertEqual(self.run_claim("S2", "evidence", sev)["decision"], "not valid")
        self.assertEqual(self.run_claim("S6", "evidence", sev)["credit_usd"], 375)     # carrier's storm was not
        self.assertEqual(self.run_claim("S4", "contract")["availability_pct"], 99.406)

    def test_unverified_weather_is_never_guessed(self):
        c = self.claims["S6"]
        w = lambda claim, day: {"check": "contradicted", "severe": None}  # noqa: E731
        self.assertEqual(sla.assess_claim(c, self.loss[c["site"]], self.contract, "evidence", w)["decision"], "needs review")


if __name__ == "__main__":
    unittest.main()
