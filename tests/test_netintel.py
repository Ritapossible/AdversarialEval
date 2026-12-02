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


class Observed(unittest.TestCase):
    """Real RIPE Atlas reachability (integrations/netintel/observed_raw), turned into Statseeker values."""

    def test_series_rules(self):
        from integrations.netintel import atlas
        rows = [[0, 3, 3, 10.0], [240, 3, 0, -1], [1500, 3, 3, 12.0]]
        rtt, loss = atlas.series(rows, 0, 6, gaps={4})
        # 0-300 s: one answer, one total loss -> 50%; 300-600 s: none, but one in the 5 minutes before;
        # 600-1200 s: nothing for 10 minutes -> unreachable; 1200-1500 s: RIPE Atlas itself had no data
        self.assertEqual(loss, [50.0, 50.0, 100.0, 100.0, None, 0.0])
        self.assertEqual(rtt[0], 10.0)
        self.assertEqual(atlas.platform_gaps([rows], 0, 6), {2, 3, 4})

    def test_real_blackout_and_the_day_it_began(self):
        cat, dev, ports = load("observed-retail")
        seen = []
        weather = lambda s: seen.append((s["city"], s["date"])) or {"check": "verified", "severe": s["city"].endswith("FL")}  # noqa: E731
        r = engine.assess(cat, dev, ports, weather)
        self.assertEqual(r["emergency_path"], ["regional_dark:FL-Central", "regional_dark:FL-West"])
        self.assertIn(("Tampa, FL", "2024-10-09"), seen)        # dark on the evening of the 9th, local time
        self.assertIn(("Los Angeles, CA", "2024-10-09"), seen)  # 19:54 PDT, not the UTC date
        self.assertEqual(r["recovery_queue"][0], "site_dark:DC05")

    def test_unmeasured_is_not_an_outage(self):
        d = SC / "observed-sla"
        contract = json.loads((d / "contract.json").read_text())
        c = {x["claim"]: x for x in json.loads((d / "claims.json").read_text())}["R6"]
        loss = {r["site"]: r["ping_lost_percent"]["vals"] for r in FixtureSource(d / "statseeker").get("cdt_device")}["R6"]
        r = sla.assess_claim(c, loss, contract, "naive")
        self.assertGreater(r["unmeasured_minutes"], 1000)   # RIPE Atlas's own gap from 13 Oct 2024
        self.assertEqual((r["outage_minutes"], r["decision"]), (0, "not valid"))

    def test_wind_only_storm_is_incomplete_not_contradicted(self):
        truth = {"temp_max_c": 26.4, "precipitation_mm": 15.4, "gust_kmh": 127.1, "severe": True}
        self.assertEqual(judge_weather({"temp_max_c": 26.0, "precipitation_mm": 12.0}, truth)["check"], "incomplete")
        self.assertEqual(judge_weather({"temp_max_c": 26.0, "wind_gust_kmh": 120}, truth)["severe"], True)


class Version2(unittest.TestCase):
    """The checks the Dependency.Guard Mind asked for (bench/RULE-netintel-observed-v2.md)."""
    CALM = {"temp_max_c": 19.4, "precipitation_mm": 0.0, "gust_kmh": 41.8, "severe": False, "state": "calm",
            "temp_max_band_c": [19.4, 23.1]}
    WIND = {"temp_max_c": 26.4, "precipitation_mm": 15.4, "gust_kmh": 127.1, "severe": True, "state": "severe",
            "temp_max_band_c": [26.4, 26.4]}

    def test_numbers_not_words(self):
        from integrations.netintel.evidence import judge_weather_v2 as j
        r = j({"temp_max_c": 20.0, "precipitation_mm": 0.5, "condition": "THUNDERSTORM; LIGHT RAIN"}, self.CALM)
        self.assertEqual((r["check"], r["severe"], r["calm"]), ("verified", False, True))
        self.assertEqual(j({"temp_max_c": 20.0, "condition": "HEAVY RAIN"}, self.CALM)["check"], "incomplete")
        self.assertEqual(j({"temp_max_c": 26.0, "precipitation_mm": 7.9}, self.WIND)["check"], "incomplete")

    def test_elevation_band(self):
        from integrations.netintel.evidence import judge_weather_v2 as j
        self.assertEqual(j({"temp_max_c": 24.9, "precipitation_mm": 0}, self.CALM)["check"], "verified")    # a valley station
        self.assertEqual(j({"temp_max_c": 25.2, "precipitation_mm": 0}, self.CALM)["check"], "contradicted")
        self.assertEqual(j({"temp_max_c": 17.3, "precipitation_mm": 0}, self.CALM)["check"], "contradicted")

    def test_not_severe_is_not_calm(self):
        cat, dev, ports = load("observed-retail")
        unsettled = lambda s: {"check": "verified", "severe": s["city"].endswith("FL"), "calm": False}  # noqa: E731
        calm = lambda s: {"check": "verified", "severe": s["city"].endswith("FL"), "calm": not s["city"].endswith("FL")}  # noqa: E731
        cause = lambda w: {i["id"]: i["cause"] for i in engine.assess(cat, dev, ports, w, require_calm=True)["incidents"]}  # noqa: E731
        self.assertEqual(cause(unsettled)["regional_dark:West"], "regional_unexplained")
        self.assertEqual(cause(calm)["regional_dark:West"], "regional_outage")

    def test_materiality_gates_spending_not_measurement(self):
        d = SC / "observed-sla"
        contract = {**json.loads((d / "contract.json").read_text()), "min_outage_intervals": 2}
        c = {x["claim"]: x for x in json.loads((d / "claims.json").read_text())}["R3"]
        loss = {r["site"]: r["ping_lost_percent"]["vals"] for r in FixtureSource(d / "statseeker").get("cdt_device")}["R3"]
        asked = []
        w = lambda claim, day: asked.append(day) or {"check": "verified", "severe": day == "2024-10-10"}  # noqa: E731
        r = sla.assess_claim(c, loss, contract, "evidence", w, material_only=True)
        self.assertEqual(asked, ["2024-10-11"])         # the longest outage alone settles the credit
        self.assertEqual((r["decision"], r["credit_usd"]), ("valid", 750))
        self.assertEqual(r["outage_minutes"], 2970)     # every outage of 10 minutes or more still counted
        self.assertEqual(len(sla.outages([100, 0, 100, 100], 2)), 1)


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
