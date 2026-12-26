"""CVE_LOOKUP_CVSS truth source (site/api/truth_cvss.py): the selection rule on saved NVD records,
and the source order (mirror, then NVD) with fake fetches. No network."""
import importlib.util
import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("truth_cvss", ROOT / "site/api/truth_cvss.py")
T = importlib.util.module_from_spec(spec)
spec.loader.exec_module(T)
FIX = ROOT / "truth-sources/cve-cvss/test/fixtures"


def cve(name):
    v = json.loads((FIX / f"{name}.json").read_text()).get("vulnerabilities") or []
    return v[0]["cve"] if v else {}


class Rule(unittest.TestCase):
    def test_nvd_primary_v31(self):
        a = T.select(cve("CVE-2021-44228"))
        self.assertEqual((a["cvss_score"], a["severity"], a["scored_by"]), (10.0, "CRITICAL", "NVD"))
        self.assertEqual(T.select(cve("CVE-2014-0160"))["cvss_score"], 7.5)

    def test_v30_when_no_v31(self):
        self.assertEqual(T.select(cve("CVE-2018-1000164"))["cvss_version"], "3.0")

    def test_cna_v31_beats_v40(self):
        a = T.select(cve("CVE-2026-65915"))
        self.assertEqual((a["cvss_score"], a["cvss_version"]), (6.5, "3.1"))
        self.assertNotEqual(a["scored_by"], "NVD")

    def test_v4_or_v2_only_is_no_score(self):
        self.assertIsNone(T.select(cve("CVE-2025-47278")))   # v4.0 only: the intent asks for v3
        self.assertIsNone(T.select(cve("CVE-2014-1402")))    # v2 only


class Sources(unittest.TestCase):
    def fake(self, answers):
        calls = []

        def get(url, timeout):
            calls.append(url)
            for prefix, resp in answers:
                if url.startswith(prefix):
                    return resp
            return 0, None
        return get, calls

    def test_mirror_first(self):
        get, calls = self.fake([("https://vulnerability.circl.lu", (200, cve("CVE-2021-44228")))])
        st, a = T.lookup("CVE-2021-44228", get)
        self.assertEqual((st, a["cvss_score"]), (200, 10.0))
        self.assertIn("CIRCL", a["source"])
        self.assertEqual(len(calls), 1)

    def test_nvd_when_mirror_misses(self):
        rec = json.loads((FIX / "CVE-2014-0160.json").read_text())
        get, calls = self.fake([("https://vulnerability.circl.lu", (404, None)),
                                ("https://services.nvd.nist.gov", (200, rec))])
        st, a = T.lookup("CVE-2014-0160", get)
        self.assertEqual((st, a["source"]), (200, "NVD CVE API 2.0"))

    def test_missing_and_down(self):
        get, _ = self.fake([("https://vulnerability.circl.lu", (404, None)),
                            ("https://services.nvd.nist.gov", (200, {"vulnerabilities": []}))])
        self.assertEqual(T.lookup("CVE-2099-0001", get)[0], 404)
        get, _ = self.fake([])
        self.assertEqual(T.lookup("CVE-2021-44228", get)[0], 503)
        get, _ = self.fake([("https://vulnerability.circl.lu", (200, cve("CVE-2025-47278")))])
        self.assertEqual(T.lookup("CVE-2025-47278", get)[0], 404)   # record found, but no v3 score


if __name__ == "__main__":
    unittest.main()
