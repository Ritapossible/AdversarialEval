#!/usr/bin/env python3
"""Offline tests for RPC assurance (integrations/rpc_assurance/core.py): no network.

    python tests/test_rpc_assurance.py
"""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from integrations.rpc_assurance.core import (classify_error, head_lags, judge, quorum, scorecard,  # noqa: E402
                                             strategies, telegraph_matches)


def ob(p, q, v, err=None, ms=100):
    return {"provider": p, "query": q, "value": v, "error_class": classify_error(err) if err else None, "ms": ms}


class Core(unittest.TestCase):
    def test_error_classes(self):
        self.assertEqual(classify_error('{"code":-32005,"message":"Rate limit exceeded"}'), "rate_limited")
        self.assertEqual(classify_error("Archive requests require a personal token"), "archive_unavailable")
        self.assertEqual(classify_error("insufficient changesets to revert to block #24000000"), "archive_unavailable")
        self.assertEqual(classify_error('{"code":100021,"message":"Apikey not found"}'), "needs_key")
        self.assertEqual(classify_error('{"code":-32603,"message":"Internal error"}'), "server_error")
        self.assertEqual(classify_error("The read operation timed out"), "timeout")
        self.assertEqual(classify_error('HTTP 403 {"code":-32601,"message":"rpc method is not whitelisted"}'),
                         "method_unsupported")
        self.assertEqual(classify_error("null result (not found)"), "missing_data")

    def test_quorum_needs_three_and_a_majority(self):
        self.assertEqual(quorum(["a", "a", "a", "b"]), ("a", 3, 4))
        self.assertEqual(quorum(["a", "a", None, None]), (None, 2, 2))          # two is not enough
        self.assertEqual(quorum(["a", "a", "a", "b", "b", "b"]), (None, 3, 6))   # no strict majority

    def test_judge_and_scorecard(self):
        obs = [ob("p1", "q", "1"), ob("p2", "q", "1"), ob("p3", "q", "1"), ob("p4", "q", "2"),
               ob("p5", "q", None, "Rate limit exceeded")]
        truth = judge(obs)
        self.assertEqual(truth["q"]["value"], "1")
        self.assertEqual([o["label"] for o in obs], ["correct"] * 3 + ["divergent", "error:rate_limited"])
        card = scorecard(obs, [{"p1": 0, "p4": 5}])
        self.assertEqual((card["p4"]["divergent"], card["p4"]["max_head_lag"]), (1, 5))
        self.assertEqual(card["p5"]["errors"], {"rate_limited": 1})
        self.assertEqual(card["p5"]["availability"], 0.0)

    def test_head_lags(self):
        self.assertEqual(head_lags({"a": 100, "b": 97, "c": None}), {"a": 0, "b": 3, "c": None})

    def test_telegraph_completes_a_quorum_but_never_overrules_or_stands_alone(self):
        wei = 5_801_590_281_237_777_000
        self.assertTrue(telegraph_matches(str(wei), wei / 1e9))
        self.assertFalse(telegraph_matches(str(wei), wei / 1e9 + 1))
        # historical query: only two providers answer (archive), they agree, Telegraph agrees -> confirmed
        obs = [ob("a", "old", str(wei)), ob("b", "old", str(wei)), ob("c", "old", None, "archive"),
               ob("a", "new", "7"), ob("b", "new", "7"), ob("c", "new", "7"),
               ob("a", "lone", str(wei)), ob("b", "lone", None, "archive"), ob("c", "lone", None, "archive")]
        truth = judge(obs)
        tg = {"old": {"gwei": wei / 1e9}, "lone": {"gwei": wei / 1e9}}
        s = strategies(truth, obs, tg, defaults=("c",))
        self.assertEqual(s["provider quorum"], 1)                    # only "new"
        self.assertEqual(s["quorum + Telegraph attester"], 2)        # "new", and "old" completed by Telegraph
        self.assertEqual(s["single provider: c"], 1)
        # Telegraph disagreeing with the two providers adds nothing
        s2 = strategies(truth, obs, {"old": {"gwei": 1.0}}, defaults=())
        self.assertEqual(s2["quorum + Telegraph attester"], 1)


if __name__ == "__main__":
    unittest.main()
