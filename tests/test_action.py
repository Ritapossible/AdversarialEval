"""The GitHub Action's decision logic (action/telegraph_check.py), on node-shaped bodies."""
import os
import sys
import tempfile
import unittest
from unittest import mock

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "action"))
import telegraph_check as tc  # noqa: E402

SIG = "0x" + "ab" * 32
RC = "0x" + "cd" * 32


def body(result: dict, miner="6494") -> dict:
    """Shaped like a real /engine/ask/{miner} reply (20 Dec 2026)."""
    return {"result": {"miner_id": miner, "result": result, "cost_usd": 0.01, "signal_hash": SIG,
                       "payments": [{"receipt_hash": RC, "amount_uusdc": 10000}]}}


class Decide(unittest.TestCase):
    def test_tls(self):
        self.assertEqual(tc.evaluate("tls", body({"certificate_valid": True}), 7)["verdict"], "pass")
        self.assertEqual(tc.evaluate("tls", body({"certificate_valid": False}), 7)["verdict"], "fail")
        o = tc.evaluate("tls", body({"certificate_valid": None, "answer": "Could not reach x"}), 7)
        self.assertEqual(o["verdict"], "unverified")
        self.assertEqual((o["signal"], o["receipt"], o["cost"], o["miner"]), (SIG, RC, "0.01", "6494"))

    def test_cve_threshold(self):
        self.assertEqual(tc.evaluate("cve", body({"cvss_base_score": 10.0}), 7)["verdict"], "fail")
        self.assertEqual(tc.evaluate("cve", body({"cvss_base_score": 6.9}), 7)["verdict"], "pass")
        self.assertEqual(tc.evaluate("cve", body({"cvss_base_score": 7}), 7)["verdict"], "fail")
        self.assertEqual(tc.evaluate("cve", body({"cvss_base_score": True}), 7)["verdict"], "unverified")
        self.assertEqual(tc.evaluate("cve", body({}), 7)["verdict"], "unverified")

    def test_ci_and_email(self):
        self.assertEqual(tc.evaluate("ci", body({"passed": False, "conclusion": "failure"}), 7)["verdict"], "fail")
        self.assertEqual(tc.evaluate("email", body({"lookup_ok": True}), 7)["verdict"], "pass")

    def test_error_and_junk(self):
        o = tc.evaluate("tls", {"error": "Anjoman HTTP 402: low balance"}, 7)
        self.assertEqual((o["verdict"], o["reason"]), ("unverified", "Anjoman HTTP 402: low balance"))
        o = tc.evaluate("tls", {"result": {"result": "text", "signal_hash": "0x12"}}, 7)
        self.assertEqual((o["verdict"], o["signal"]), ("unverified", ""))

    def test_params(self):
        self.assertEqual(tc._cve("see cve-2024-3094 now"), {"cve_id": "CVE-2024-3094"})
        self.assertEqual(tc._email("example.com spf"), {"domain": "example.com", "record_type": "SPF"})
        self.assertEqual(tc._email("example.com"), {"domain": "example.com", "record_type": "DMARC"})
        with self.assertRaises(ValueError):
            tc._cve("log4j")


class Main(unittest.TestCase):
    def run_main(self, reply, **env):
        with tempfile.TemporaryDirectory() as d:
            out, summ = os.path.join(d, "o"), os.path.join(d, "s")
            e = {"INPUT_KEY": "k", "GITHUB_OUTPUT": out, "GITHUB_STEP_SUMMARY": summ, **env}
            with mock.patch.dict(os.environ, e, clear=True), mock.patch.object(tc, "ask", return_value=reply) as a, \
                    mock.patch("builtins.print"):
                code = tc.main()
            text = open(out).read() if os.path.exists(out) else ""
            return code, text, a

    def test_routes_to_named_miner_and_fails_on_fail(self):
        code, out, a = self.run_main(body({"cvss_base_score": 9.8}, "6493"), INPUT_CHECK="cve", INPUT_TARGET="CVE-2021-44228")
        self.assertEqual(code, 1)
        self.assertIn("verdict<<__TG_EOF__\nfail\n", out)
        url, _, intent, params, _ = a.call_args.args
        self.assertTrue(url.endswith("/engine/ask/6493"))
        self.assertEqual((intent, params), ("VULNERABILITY_TRIAGE_GENERAL", {"cve_id": "CVE-2021-44228"}))

    def test_unverified_passes_unless_asked(self):
        reply = body({"certificate_valid": None})
        self.assertEqual(self.run_main(reply, INPUT_CHECK="tls", INPUT_TARGET="x.org")[0], 0)
        self.assertEqual(self.run_main(reply, INPUT_CHECK="tls", INPUT_TARGET="x.org", INPUT_FAIL_ON="fail,unverified")[0], 1)

    def test_bad_inputs_never_ask(self):
        for env in ({"INPUT_CHECK": "nope", "INPUT_TARGET": "x"},
                    {"INPUT_CHECK": "tls", "INPUT_TARGET": "x", "INPUT_MINER": "6494; rm"},
                    {"INPUT_CHECK": "cve", "INPUT_TARGET": "no id here"},
                    {"INPUT_CHECK": "tls", "INPUT_TARGET": "x", "INPUT_KEY": ""}):
            code, _, a = self.run_main({}, **env)
            self.assertEqual(code, 2)
            a.assert_not_called()

    def test_miner_choice(self):
        ok = body({"certificate_valid": True})
        _, _, a = self.run_main(ok, INPUT_CHECK="tls", INPUT_TARGET="x.org", INPUT_MINER=" ")
        self.assertTrue(a.call_args.args[0].endswith("/engine/ask/6494"))  # blank: our Miner for the check
        _, _, a = self.run_main(ok, INPUT_CHECK="tls", INPUT_TARGET="x.org", INPUT_MINER="ranked")
        self.assertTrue(a.call_args.args[0].endswith("/engine/ask"))  # the node's own routing


if __name__ == "__main__":
    unittest.main()
