#!/usr/bin/env python3
"""Offline tests for the Nemotron Security Reviewer miner (verify/miner.py): no network, no model.

    python tests/test_miner.py
"""
import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from verify.miner import NemotronLLM, _json_from, distinct, handle, review  # noqa: E402

MINIMIST = {"id": "GHSA-xvch-5gv4-984h", "aliases": ["CVE-2021-44906"], "summary": "Prototype Pollution in minimist",
            "database_specific": {"severity": "CRITICAL"}}
MINIMIST_PYSEC = {"id": "OSV-2021-0001", "aliases": ["CVE-2021-44906"], "summary": "same issue, another database"}
LOW = {"id": "GHSA-2222-3333-4444", "aliases": [], "summary": "ReDoS in a rarely used helper",
       "database_specific": {"severity": "LOW"}}
AIOHTTP = {"id": "GHSA-g3cq-j2xw-wf74", "aliases": ["CVE-2026-0001"], "summary": "aiohttp issue",
           "database_specific": {"severity": "HIGH"},
           "affected": [{"package": {"ecosystem": "PyPI", "name": "aiohttp"},
                         "ranges": [{"type": "ECOSYSTEM", "events": [{"introduced": "0"}, {"fixed": "3.14.0"}]}]}]}
MAL = {"id": "MAL-2025-1234", "aliases": [], "summary": "Malicious code in evil-pkg"}


class Src:
    def __init__(self):
        self.asked = []

    def osv_query(self, pkg):
        self.asked.append((pkg.purl_type, pkg.name, pkg.version))
        return {("npm", "minimist", "1.2.5"): [MINIMIST, MINIMIST_PYSEC], ("npm", "minimist", "1.2.8"): [],
                ("npm", "tiny", "1.0.0"): [LOW], ("npm", "evil-pkg", "1.0.0"): [MAL],
                ("npm", "down", "1.0.0"): None}.get((pkg.purl_type, pkg.name, pkg.version), [])

    def version_exists(self, pkg):
        return pkg.version != "9.9.9"

    def osv_vuln(self, vid):
        return {"GHSA-g3cq-j2xw-wf74": AIOHTTP}.get(vid, False)  # OSV ids are case-sensitive


class Fake:
    """A stand-in for Nemotron that returns canned replies by system prompt and records what it saw."""
    model = "fake-nemotron"
    key = "x"

    def __init__(self, extract=None, judge=None, code=None):
        self.replies = {"read a security": extract, "dependency security": judge, "code reviewer": code}
        self.seen = []

    def __call__(self, system, user, max_tokens=700):
        self.seen.append((system[:40], user))
        for k, v in self.replies.items():
            if k in system:
                return v
        return None


class Miner(unittest.TestCase):
    def test_purl_needs_no_model_and_counts_aliases_once(self):
        s, (st, a) = Src(), review("pkg:npm/minimist@1.2.5", Src(), None)
        self.assertEqual(st, 200)
        self.assertEqual(a["vulnerability_count"], 1)  # GHSA and OSV-2021-0001 share CVE-2021-44906
        self.assertEqual(a["issues"], ["GHSA-XVCH-5GV4-984H"])
        self.assertEqual(a["verdict"], "Insecure")  # critical, by the fixed rule
        self.assertIsNone(a["model"])

    def test_clean_version_is_secure_without_claiming_safety(self):
        st, a = review("pkg:npm/minimist@1.2.8", Src(), None)
        self.assertEqual((st, a["verdict"], a["vulnerability_count"], a["issues"]), (200, "Secure", 0, []))
        self.assertIn("not that the code is proven safe", a["summary"])

    def test_unpublished_version_is_not_called_secure(self):
        st, a = review("pkg:npm/minimist@9.9.9", Src(), None)
        self.assertEqual(a["verdict"], "Needs changes")
        self.assertIn("not a published version", a["summary"])

    def test_osv_down_gives_no_verdict(self):
        st, a = review("pkg:npm/down@1.0.0", Src(), None)
        self.assertEqual((st, a["verdict"], a["issues"], a["verified"]), (200, "Needs changes", [], False))

    def test_model_reads_plain_language(self):
        llm = Fake(extract='{"kind":"package","ecosystem":"npm","name":"minimist","version":"1.2.5"}',
                   judge='{"verdict":"Insecure","order":["GHSA-xvch-5gv4-984h"],"summary":"Prototype pollution; upgrade to 1.2.6."}')
        st, a = review("Is minimist 1.2.5 safe to use in my node app?", Src(), llm)
        self.assertEqual((st, a["verdict"], a["model"]), (200, "Insecure", "fake-nemotron"))
        self.assertEqual(a["summary"], "Prototype pollution; upgrade to 1.2.6.")

    def test_model_may_not_invent_a_version_or_name(self):
        llm = Fake(extract='{"kind":"package","ecosystem":"npm","name":"minimist","version":"1.2.5"}')
        st, a = review("Is minimist safe?", Src(), llm)  # no version in the question
        self.assertEqual((st, a["verdict"], a["vulnerability_count"], a["verified"]), (200, "Needs changes", 0, False))

    def test_model_cannot_add_ids_or_drop_malware(self):
        llm = Fake(judge='{"verdict":"Needs changes","order":["CVE-2099-0001","MAL-2025-1234"],'
                         '"summary":"Only CVE-2099-0001 matters."}')
        st, a = review("pkg:npm/evil-pkg@1.0.0", Src(), llm)
        self.assertEqual(a["verdict"], "Insecure")
        self.assertEqual(a["issues"], ["MAL-2025-1234"])
        self.assertNotIn("CVE-2099-0001", a["summary"])

    def test_model_verdict_used_within_its_two_choices(self):
        llm = Fake(judge='{"verdict":"Needs changes","order":[],"summary":"Low-risk ReDoS; upgrade when convenient."}')
        st, a = review("pkg:npm/tiny@1.0.0", Src(), llm)
        self.assertEqual((a["verdict"], a["vulnerability_count"]), ("Needs changes", 1))
        bad = Fake(judge='{"verdict":"Secure","summary":"fine"}')  # "Secure" with a listed advisory is refused
        self.assertEqual(review("pkg:npm/tiny@1.0.0", Src(), bad)[1]["verdict"], "Needs changes")

    def test_code_review_keeps_only_cwe_categories(self):
        code = "import os\ndef ping(host):\n    os.system('ping -c 1 ' + host)\n"
        llm = Fake(extract='{"kind":"code"}', code='{"verdict":"Insecure","findings":[{"category":"CWE-78","line":3,'
                   '"why":"command injection"},{"category":"GHSA-fake-fake-fake"}],"summary":"Command injection in ping."}')
        st, a = review(code, Src(), llm)
        self.assertEqual((st, a["verdict"], a["issues"], a["vulnerability_count"]), (200, "Insecure", ["CWE-78"], 1))

    def test_code_without_a_model_is_refused(self):
        st, a = review("def f(x):\n    return eval(x)\n", Src(), NemotronLLM(key=""))
        self.assertEqual((st, a["verdict"], a["issues"], a["confidence"]), (200, "Needs changes", [], 0.1))

    def test_bad_requests(self):
        self.assertEqual(handle(b"not json", Src())[0], 400)
        self.assertEqual(handle(b'{"target": ""}', Src())[0], 400)
        self.assertEqual(handle(json.dumps({"target": "x" * 40000}).encode(), Src())[0], 400)
        st, a = handle(b'{"target": "hello there"}', Src())
        self.assertEqual((st, a["verdict"], a["verified"]), (200, "Needs changes", False))

    def test_answer_fields_match_the_intent(self):
        st, a = handle(b'{"target": "pkg:npm/minimist@1.2.5"}', Src())
        self.assertIn(a["verdict"], ("Secure", "Needs changes", "Insecure"))
        self.assertIsInstance(a["vulnerability_count"], int)
        self.assertIsInstance(a["issues"], list)
        self.assertIsInstance(a["summary"], str)

    def test_json_from_handles_think_blocks_and_fences(self):
        self.assertEqual(_json_from('<think>{"no": 1}</think>```json\n{"a": {"b": 2}}\n```'), {"a": {"b": 2}})
        self.assertIsNone(_json_from("no json here"))

    def test_distinct_prefers_ghsa(self):
        self.assertEqual([v["id"] for v in distinct([MINIMIST_PYSEC, MINIMIST])], ["GHSA-xvch-5gv4-984h"])

    def test_bench_model_is_limited_to_the_allowlist(self):
        self.assertEqual(handle(b'{"target": "pkg:npm/minimist@1.2.5", "model": "some/other"}', Src())[0], 400)
        st, a = handle(b'{"target": "pkg:npm/minimist@1.2.5", "model": "nvidia/nemotron-3.5-bolt-e4b"}', Src(), NemotronLLM(key=""))
        self.assertEqual(st, 200)

    def test_no_key_means_no_call(self):
        self.assertIsNone(NemotronLLM(key="")("s", "u"))


    def test_pip_pin_is_pypi_and_a_fixed_version_is_a_false_positive(self):
        # the live miner once read "aiohttp==3.14.1" as npm and called it unpublished
        q = "Our scanner flags aiohttp==3.14.1 for GHSA-g3cq-j2xw-wf74. True positive or not?"
        s = Src()
        st, a = review(q, s, None)
        self.assertEqual(s.asked[0], ("pypi", "aiohttp", "3.14.1"))
        self.assertEqual((a["verdict"], a["vulnerability_count"], a["issues"]), ("Secure", 0, []))
        self.assertIn("False positive", a["summary"])

    def test_named_advisory_in_range_is_a_true_positive(self):
        s = Src()
        s.osv_query = lambda pkg: [AIOHTTP]
        st, a = review("Dependabot raised GHSA-G3CQ-J2XW-WF74 on aiohttp==3.13.0. Valid?", s, None)
        self.assertEqual((a["verdict"], a["vulnerability_count"]), ("Insecure", 1))
        self.assertEqual(a["issues"], ["GHSA-G3CQ-J2XW-WF74", "CVE-2026-0001"])
        self.assertIn("3.14.0", a["summary"])

    def test_pin_with_another_ecosystem_named_is_left_to_the_model(self):
        from verify.miner import pip_pin
        self.assertIsNone(pip_pin("our package.json has left-pad==1.3.0"))
        self.assertEqual(pip_pin("pins requests==2.31.0 in prod").name, "requests")


if __name__ == "__main__":
    unittest.main(verbosity=1)
