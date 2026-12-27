"""Cascade resolve: the evidence standard, spawning, and what counts as a change."""
import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tools"))

import cascade_resolve as R  # noqa: E402

YES_VERIFIED = {"outcome": "yes",
                "evidence": {"quote": "The breach compromised more than 2,600 organisations.",
                             "quote_verified": True, "url": "https://example.test/a", "title": "A"}}
YES_BARE = {"outcome": "yes", "evidence": {}}
YES_UNVERIFIED = {"outcome": "yes",
                  "evidence": {"quote": "two sentences glued. not adjacent in the source.", "quote_verified": False}}
NO_VERIFIED = {"outcome": "no",
               "evidence": {"quote": "The match was won by the other club.", "quote_verified": True}}
UNRESOLVED = {"outcome": "unresolved"}


class Verdict(unittest.TestCase):
    def test_yes_with_verified_quote_confirms(self):
        status, accepted, why = R.verdict(YES_VERIFIED)
        self.assertEqual((status, accepted), ("confirmed", True))

    def test_no_with_verified_quote_refutes(self):
        status, accepted, why = R.verdict(NO_VERIFIED)
        self.assertEqual((status, accepted), ("refuted", True))

    def test_bare_yes_changes_nothing(self):
        """A confident yes without evidence is recorded but never settles a proposition."""
        status, accepted, why = R.verdict(YES_BARE)
        self.assertEqual((status, accepted), (None, False))
        self.assertIn("not verbatim-verified", why)

    def test_unverified_quote_changes_nothing(self):
        status, accepted, why = R.verdict(YES_UNVERIFIED)
        self.assertEqual((status, accepted), (None, False))

    def test_unresolved_is_honest(self):
        status, accepted, why = R.verdict(UNRESOLVED)
        self.assertEqual((status, accepted), (None, False))
        self.assertIn("unresolved", why)

    def test_engine_wrapping_is_unnested(self):
        status, _, _ = R.verdict({"result": YES_VERIFIED})
        self.assertEqual(status, "confirmed")

    def test_evidence_fields_kept(self):
        ev = R.evidence_of(YES_VERIFIED)
        self.assertEqual(ev["url"], "https://example.test/a")
        self.assertNotIn("trust_boundary", ev)


class SpawnAndSeed(unittest.TestCase):
    def test_seed_once(self):
        state = {"propositions": []}
        e1 = R.seed(state, "t")
        e2 = R.seed(state, "t")
        self.assertEqual(len(e1), len(R.SEED))
        self.assertEqual(e2, [])  # never duplicated

    def test_spawn_template_and_dedup(self):
        state = {"propositions": []}
        inc = [{"id": "NHF-2026-12-22", "code": "NHF", "company": "NIB Holdings Limited", "date": "2026-12-22"}]
        e1 = R.spawn(state, inc, "t")
        self.assertEqual(len(e1), 1)
        text = state["propositions"][0]["proposition"]
        self.assertEqual(text, "Did the cyber incident disclosed by NIB Holdings Limited in December 2026 "
                               "expose customer data?")
        self.assertEqual(R.spawn(state, inc, "t"), [])  # the same incident never spawns twice

    def test_control_seed_never_confirms_itself(self):
        """The ransomware control is a claim the record does not support; the machinery must
        keep it open when the miner honestly answers unresolved."""
        state = {"propositions": []}
        R.seed(state, "t")
        control = next(p for p in state["propositions"] if "ransomware" in p["id"])
        events = R.resolve(state, lambda q: {"routed": False, "answer": UNRESOLVED, "miner": {}, "receipt": {}}, 99, "t")
        self.assertEqual(control["status"], "open")
        self.assertFalse(any(e["type"] in ("confirmed", "refuted") for e in events))


class Resolve(unittest.TestCase):
    def run_with(self, answer, checks=1):
        state = {"propositions": [{"id": "x", "incident_id": None, "incident": "i", "proposition": "q?",
                                   "origin": "seed", "created": "t0", "status": "open", "checks": []}]}
        for n in range(checks):
            R.resolve(state, lambda q: {"routed": True, "answer": answer, "miner": {"id": "6309"},
                                        "receipt": {"hash": "0xabc"}, "cost_usd": 0.01, "duration_ms": 100}, 1, f"t{n}")
        return state["propositions"][0]

    def test_confirmed_is_terminal_and_carries_evidence(self):
        p = self.run_with(YES_VERIFIED)
        self.assertEqual(p["status"], "confirmed")
        self.assertIn("confirmed_at", p)
        c = p["checks"][-1]
        self.assertTrue(c["accepted"])
        self.assertEqual(c["evidence"]["quote"], YES_VERIFIED["evidence"]["quote"])
        self.assertEqual(c["receipt"]["hash"], "0xabc")  # the payment receipt is kept with the check

    def test_confirmed_props_are_not_reasked(self):
        state = {"propositions": [{"id": "x", "incident_id": None, "incident": "i", "proposition": "q?",
                                   "origin": "seed", "created": "t0", "status": "confirmed", "checks": []}]}
        asked = []
        R.resolve(state, lambda q: asked.append(q) or {"answer": UNRESOLVED}, 1, "t")
        self.assertEqual(asked, [])

    def test_error_is_recorded_not_fatal(self):
        state = {"propositions": [{"id": "x", "incident_id": None, "incident": "i", "proposition": "q?",
                                   "origin": "seed", "created": "t0", "status": "open", "checks": []}]}
        events = R.resolve(state, lambda q: {"routed": True, "error": "Telegraph answered HTTP 402"}, 1, "t")
        p = state["propositions"][0]
        self.assertEqual(p["status"], "open")
        self.assertIsNone(p["checks"][-1]["outcome"])
        self.assertEqual(events[0]["type"], "error")

    def test_least_recently_checked_first(self):
        props = [{"id": a, "incident_id": None, "incident": "i", "proposition": a, "origin": "seed",
                  "created": "t0", "status": "open",
                  "checks": [] if a == "never" else [{"at": "2026-12-26T00:00:00Z"}]} for a in ("never", "checked")]
        state = {"propositions": props}
        asked = []
        R.resolve(state, lambda q: asked.append(q) or {"answer": UNRESOLVED}, 1, "t")
        self.assertEqual(asked, ["never"])  # the never-checked proposition goes before the checked one

    def test_summary_counts(self):
        state = {"propositions": [
            {"status": "confirmed", "checks": [{"receipt": {"hash": "x"}, "cost_usd": 0.01}]},
            {"status": "open", "checks": [{"receipt": {}, "cost_usd": 0.01}, {"receipt": {"hash": "y"}, "cost_usd": 0.01}]},
            {"status": "open", "checks": []}]}
        s = R.summarize(state)
        self.assertEqual((s["total"], s["confirmed"], s["open"]), (3, 1, 2))
        self.assertEqual(s["receipted_checks"], 2)
        json.dumps(state)  # the whole state stays JSON-serialisable


if __name__ == "__main__":
    unittest.main()
