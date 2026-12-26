#!/usr/bin/env python3
"""Offline tests for site/api/telegraph.py (Cascade's Telegraph proxy). Telegraph is faked: no calls.

    python tests/test_telegraph_proxy.py
"""
import importlib.util
import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("tgproxy", ROOT / "site" / "api" / "telegraph.py")
T = importlib.util.module_from_spec(spec)
spec.loader.exec_module(T)

REPLY = {"result": {"miner_id": 6255, "miner_name": "PREFLIGHT", "endpoint": "/sanctions", "served_rank": 1,
                    "result": {"name": "Rosneft", "matched": True, "lists": ["OFAC SDN"]},
                    "field_status": {"matched": "ok"}, "signal_hash": "0xsig", "cost_usd_total": 0.01,
                    "payments": [{"miner": "a1-preflight", "amount_uusdc": "10000", "receipt_hash": "0xrc",
                                  "raw_result": {"matched": True, "reason": "listed"}}]},
         "receipt": {"receipt_hash": "0xrc", "rail": "escrow", "payer": "0xpay", "miner": "6255",
                     "amount_uusdc": "10000", "epoch_id": 263, "settlement": "epoch"}}


class Fake:
    def __init__(self, status=200, body=REPLY):
        self.status, self.body, self.calls = status, body, []

    def __call__(self, intent, params, miner):
        self.calls.append((intent, params, miner))
        return self.status, self.body


def ask(body, state=None, call=None, client="c", rank=lambda m, i: 5):
    return T.ask(json.dumps(body).encode(), client, state or T.State(), call or Fake(), rank)


class Proxy(unittest.TestCase):
    def test_routed_answer_is_shaped_with_its_receipt(self):
        fake = Fake()
        st, out = ask({"intent": "SANCTIONS_SCREENING_MATCH_GENERAL", "params": {"name": " Rosneft ", "x": "dropped"}}, call=fake)
        self.assertEqual(st, 200)
        self.assertEqual(fake.calls, [("SANCTIONS_SCREENING_MATCH_GENERAL", {"name": "Rosneft"}, None)])
        self.assertEqual((out["routed"], out["miner"]["id"], out["miner"]["rank"]), (True, "6255", 1))
        self.assertEqual(out["answer"]["matched"], True)
        self.assertEqual(out["raw"]["reason"], "listed")
        self.assertEqual((out["receipt"]["hash"], out["receipt"]["amount_usd"], out["receipt"]["signal_hash"]), ("0xrc", 0.01, "0xsig"))

    def test_params_are_checked_before_anything_is_sent(self):
        fake = Fake()
        for body, word in [({"intent": "NOPE", "params": {}}, "intent must be"),
                           ({"intent": "CORPORATE_REGISTRY_LOOKUP_GENERAL", "params": {"company": "X"}}, "jurisdiction is required"),
                           ({"intent": "SANCTIONS_SCREENING_MATCH_GENERAL", "params": {"name": "x" * 201}}, "longer than"),
                           ({"intent": "SANCTIONS_SCREENING_MATCH_GENERAL", "params": {"name": "X"}, "miner": "abc"}, "Miner id")]:
            st, out = ask(body, call=fake)
            self.assertEqual(st, 400, body)
            self.assertIn(word, out["error"])
        self.assertEqual(fake.calls, [])

    def test_never_pinned_to_our_own_miners(self):
        fake = Fake()
        ask({"intent": "SANCTIONS_SCREENING_MATCH_GENERAL", "params": {"name": "X"}, "miner": "6677"}, call=fake)
        ask({"intent": "SANCTIONS_SCREENING_MATCH_GENERAL", "params": {"name": "Y"}, "miner": "6255"}, call=fake)
        self.assertEqual([c[2] for c in fake.calls], [None, "6255"])

    def test_same_question_is_paid_once(self):
        state, fake = T.State(), Fake()
        q = {"intent": "SANCTIONS_SCREENING_MATCH_GENERAL", "params": {"name": "Rosneft"}}
        a, b = ask(q, state, fake)[1], ask(q, state, fake)[1]
        self.assertEqual(len(fake.calls), 1)
        self.assertEqual((a["cached"], b["cached"], b["receipt"]["hash"]), (False, True, "0xrc"))

    def test_rate_limit_and_daily_budget(self):
        state, now = T.State(now=lambda: 1_000_000.0), None
        for i in range(T.PER_MINUTE):
            self.assertEqual(ask({"intent": "VULNERABILITY_TRIAGE_GENERAL", "params": {"cve_id": f"CVE-2021-{i:05d}"}}, state)[0], 200)
        self.assertEqual(ask({"intent": "VULNERABILITY_TRIAGE_GENERAL", "params": {"cve_id": "CVE-2022-0001"}}, state)[0], 429)
        state.day, state.paid = "1970-01-12", T.PER_DAY  # the day of now=1e6
        st, out = ask({"intent": "VULNERABILITY_TRIAGE_GENERAL", "params": {"cve_id": "CVE-2022-0002"}}, state, client="other")
        self.assertEqual((st, "budget" in out["error"]), (429, True))
        del now

    def test_cached_answers_are_not_rate_limited(self):
        state, fake = T.State(now=lambda: 1_000_000.0), Fake()
        q = {"intent": "SANCTIONS_SCREENING_MATCH_GENERAL", "params": {"name": "Rosneft"}}
        self.assertEqual(ask(q, state, fake)[0], 200)
        for _ in range(T.PER_MINUTE + 5):  # a re-run of the same investigation is served from the cache
            self.assertEqual(ask(q, state, fake)[0], 200)
        self.assertEqual(len(fake.calls), 1)

    def test_upstream_failures_are_reported_not_hidden(self):
        st, out = ask({"intent": "SANCTIONS_SCREENING_MATCH_GENERAL", "params": {"name": "X"}},
                      call=Fake(503, {"error": "no_compatible_miner"}))
        self.assertEqual((st, out["ok"], out["upstream_status"]), (503, False, 503))
        st, out = ask({"intent": "SANCTIONS_SCREENING_MATCH_GENERAL", "params": {"name": "X"}},
                      call=Fake(400, {"message": "Payment was rejected: insufficient escrow"}))
        self.assertEqual(st, 402)
        self.assertIn("would not take payment", out["error"])
        st, out = ask({"intent": "SANCTIONS_SCREENING_MATCH_GENERAL", "params": {"name": "X"}}, call=Fake(0, {"error": "down"}))
        self.assertEqual(st, 502)
        st, out = ask({"intent": "SANCTIONS_SCREENING_MATCH_GENERAL", "params": {"name": "X"}}, call=Fake(200, {"weird": 1}))
        self.assertEqual(st, 502)


class OwnMiners(unittest.TestCase):
    def test_not_sent_when_our_miner_ranks_first(self):
        fake, seen = Fake(), []
        st, out = ask({"intent": "SANCTIONS_SCREENING_MATCH_GENERAL", "params": {"name": "X"}}, call=fake,
                      rank=lambda m, i: (seen.append((m, i)), 1)[1])
        self.assertEqual((st, out["own_leads"], fake.calls), (409, True, []))
        self.assertEqual(seen, [("6677", "SANCTIONS_SCREENING_MATCH_GENERAL")])

    def test_rank_is_cached_and_unknown_counts_as_not_leading(self):
        state, n = T.State(), []
        for name in ("A", "B"):
            st, _ = ask({"intent": "EMAIL_SECURITY_GENERAL", "params": {"domain": name, "record_type": "TXT"}}, state,
                        rank=lambda m, i: (n.append(m), None)[1])
            self.assertEqual(st, 200)
        self.assertEqual(n, ["6494"])

    def test_own_rank_reads_our_row_of_the_intent_list(self):
        rec = [{"id": "9999", "scores": [{"intent_id": "EMAIL_SECURITY_GENERAL", "epoch_id": 263, "rank": 1}]},
               {"id": "6494", "scores": [{"intent_id": "EMAIL_SECURITY_GENERAL", "epoch_id": 262, "rank": 1},
                                    {"intent_id": "EMAIL_SECURITY_GENERAL", "epoch_id": 263, "rank": 28},
                                    {"intent_id": "DNS_RECORD_LOOKUP_GENERAL", "epoch_id": 263, "rank": 1}]}]

        class Resp:
            def __enter__(self):
                return self

            def __exit__(self, *a):
                return False

            def read(self):
                return json.dumps(rec).encode()

        real, T.urllib.request.urlopen = T.urllib.request.urlopen, lambda req, timeout=0: Resp()
        try:
            self.assertEqual(T.own_rank("6494", "EMAIL_SECURITY_GENERAL"), 28)
            self.assertEqual(T.own_rank("6494", "DNS_RECORD_LOOKUP_GENERAL"), 1)
            self.assertIsNone(T.own_rank("6494", "VULNERABILITY_TRIAGE_GENERAL"))
        finally:
            T.urllib.request.urlopen = real

    def test_answer_from_our_miner_is_marked(self):
        body = json.loads(json.dumps(REPLY))
        body["result"]["miner_id"] = 6677
        st, out = ask({"intent": "SANCTIONS_SCREENING_MATCH_GENERAL", "params": {"name": "X"}}, call=Fake(200, body))
        self.assertTrue(out["own_miner"])
        self.assertFalse(ask({"intent": "SANCTIONS_SCREENING_MATCH_GENERAL", "params": {"name": "Y"}})[1]["own_miner"])

    def test_request_carries_budget_cap_and_retry_key(self):
        sent = {}

        class Resp:
            status = 200

            def __enter__(self):
                return self

            def __exit__(self, *a):
                return False

            def read(self):
                return json.dumps(REPLY).encode()

        def fake_open(req, timeout=0):
            sent.update(json.loads(req.data))
            return Resp()

        real, T.urllib.request.urlopen = T.urllib.request.urlopen, fake_open
        try:
            T.upstream("VULNERABILITY_TRIAGE_GENERAL", {"cve_id": "CVE-2021-44228"}, None)
        finally:
            T.urllib.request.urlopen = real
        self.assertEqual(sent["maxBudgetUsd"], 0.01)
        self.assertEqual(len(sent["idempotencyKey"]), 36)


class FootingCall(unittest.TestCase):
    def test_organisation_call_pinned_to_7039(self):
        fake = Fake()
        st, out = ask({"call": "footing", "params": {"organisation": "Woolworths Group Limited", "depth": 2}}, call=fake)
        self.assertEqual(st, 200)
        self.assertEqual(fake.calls, [("footing", {"organisation": "Woolworths Group Limited", "depth": "2"}, "7039")])
        self.assertEqual((out["call"], out["intent"], out["endpoint"]), ("footing", "DNS_RECORD_LOOKUP_GENERAL", "/footing"))
        self.assertEqual(T.ask_body("footing", {"incident": "yotpo-2026-12"}, "7039"),
                         {"method": "GET", "endpoint": "/footing", "payload": {"incident": "yotpo-2026-12"}})

    def test_bad_calls_refused_before_sending(self):
        fake = Fake()
        for req in ({"call": "other", "params": {"incident": "yotpo-2026-12"}},
                    {"call": "footing", "params": {"incident": "../x"}},
                    {"call": "footing", "params": {"organisation": "A", "depth": 5}},
                    {"call": "footing", "params": {"organisation": "A", "incident": "yotpo-2026-12"}}):
            self.assertEqual(ask(req, call=fake)[0], 400, req)
        self.assertEqual(fake.calls, [])


class CostCall(unittest.TestCase):
    def test_sends_only_the_fixed_examples_to_7040(self):
        fake = Fake()
        st, out = ask({"call": "cost"}, call=fake)
        self.assertEqual(st, 200)
        self.assertEqual(fake.calls, [("cost", T.COST_PAYLOAD, "7040")])
        self.assertEqual((out["intent"], out["endpoint"]), ("CONTRACT_OBLIGATION_AUDIT_GENERAL", "/disruption-cost"))
        body = T.ask_body("cost", T.COST_PAYLOAD, "7040")
        self.assertEqual((body["method"], body["endpoint"]), ("POST", "/disruption-cost"))
        self.assertTrue(all(c["supplier"].startswith("Example ") for c in body["payload"]["contracts"]))

    def test_visitor_text_is_refused(self):
        fake = Fake()
        self.assertEqual(ask({"call": "cost", "params": {"contracts": [{"terms": "my real contract"}]}}, call=fake)[0], 400)
        self.assertEqual(fake.calls, [])


class CveLookup(unittest.TestCase):
    def test_pinned_to_nightshift_cve_with_a_plain_question(self):
        fake = Fake()
        st, _ = ask({"intent": "CVE_LOOKUP_CVSS", "params": {"cve_id": "cve-2021-44228"}}, call=fake,
                    rank=lambda m, i: 1)  # the own-rank guard applies only to routed asks
        self.assertEqual(st, 200)
        self.assertEqual(fake.calls, [("CVE_LOOKUP_CVSS", {"cve_id": "CVE-2021-44228"}, "6227")])
        body = T.ask_body("CVE_LOOKUP_CVSS", {"cve_id": "CVE-2021-44228"}, "6227")
        self.assertEqual(body, {"query": "What is the CVSS v3 base score of CVE-2021-44228?", "intent": "CVE_LOOKUP_CVSS"})

    def test_other_miners_and_bad_ids_refused(self):
        self.assertEqual(ask({"intent": "CVE_LOOKUP_CVSS", "params": {"cve_id": "CVE-2021-44228"}, "miner": "6255"})[0], 400)
        self.assertEqual(ask({"intent": "CVE_LOOKUP_CVSS", "params": {"cve_id": "log4shell"}})[0], 400)

    def test_named_miner_route_gets_no_budget_fields(self):
        self.assertNotIn("maxBudgetUsd", T.ask_body("SANCTIONS_SCREENING_MATCH_GENERAL", {"name": "X"}, "6255"))
        self.assertIn("idempotencyKey", T.ask_body("SANCTIONS_SCREENING_MATCH_GENERAL", {"name": "X"}, None))


if __name__ == "__main__":
    unittest.main(verbosity=1)
