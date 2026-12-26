#!/usr/bin/env python3
"""Offline tests for the provider kit and its services: no network.

    python tests/test_providers.py
"""
import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from providers.kit import params as P, schema, yamlgen  # noqa: E402
from providers.kit.answer import Answer  # noqa: E402
from providers.kit.http import Response, SourceError  # noqa: E402
from providers.kit.service import Endpoint, MissingParam, Param, Service  # noqa: E402
from providers.services import REGISTRY  # noqa: E402
from providers.services.cvefacts import EPSS_API, KEV_FEED, MIRROR, NVD_API  # noqa: E402

FIX = ROOT / "tests" / "fixtures" / "providers"


class FakeFetcher:
    """Serves saved responses by URL; anything unknown is a 404. Records every URL asked."""

    def __init__(self, routes: dict[str, tuple[int, object]] | None = None, fail: set[str] = frozenset()):
        self.routes, self.fail, self.asked = routes or {}, fail, []

    def get(self, url, *, headers=None, ttl=None, max_bytes=None):
        self.asked.append(url)
        if any(f in url for f in self.fail):
            raise SourceError(f"{url}: simulated outage")
        status, body = self.routes.get(url, (404, {}))
        return Response(status, body if isinstance(body, bytes) else json.dumps(body).encode(), url)


def nvd_routes(*cves: str) -> dict:
    r = {NVD_API.format(c): (200, json.loads((FIX / f"nvd-{c}.json").read_text())) for c in cves}
    r[KEV_FEED] = (200, json.loads((FIX / "kev.json").read_text()))
    for c in cves:
        r[EPSS_API.format(c)] = (200, {"data": [{"cve": c, "epss": "0.5", "percentile": "0.9", "date": "2026-12-18"}]})
    return r


CVE = REGISTRY["cve-facts-nvd"]


class Params(unittest.TestCase):
    def test_cve_from_field_nested_and_text(self):
        self.assertEqual(P.cve_id({"cve_id": "cve-2024-3094"}), "CVE-2024-3094")
        self.assertEqual(P.cve_id({"params": {"cve_id": "CVE-2021-44228"}}), "CVE-2021-44228")
        self.assertEqual(P.cve_id({"params": '{"cve": "CVE-2014-0160"}'}), "CVE-2014-0160")
        self.assertEqual(P.cve_id({"question": "What is the CVSS v3 base score of CVE-2017-0144?"}), "CVE-2017-0144")
        self.assertIsNone(P.cve_id({"cve_id": "log4j"}))

    def test_body_forms(self):
        self.assertEqual(P.parse_body(b'"CVE-2024-3094"'), {"text": "CVE-2024-3094"})
        self.assertEqual(P.parse_body(b"not json"), {"text": "not json"})
        self.assertEqual(P.parse_body(b"[1,2]"), {})
        self.assertEqual(P.parse_body(b""), {})

    def test_host_url_ip_hash(self):
        self.assertEqual(P.hostname("https://User@Example.COM:8443/a?b"), "example.com")
        self.assertEqual(P.host({"question": "Is the certificate of api.github.com valid?"}), "api.github.com")
        self.assertEqual(P.url({"url": "example.com/login"}), "http://example.com/login")
        self.assertEqual(P.ip({"indicator": "seen from 8.8.8.8 today"}), "8.8.8.8")
        h = "a" * 64
        self.assertEqual(P.file_hash({"indicator": h.upper()}), h)
        self.assertEqual(P.choice({"record_type": "mx"}, ("record_type",), ("A", "MX", "TXT")), "MX")
        self.assertEqual(P.choice({"question": "TXT records of x.org"}, ("record_type",), ("A", "MX", "TXT")), "TXT")


class SchemaCheck(unittest.TestCase):
    def test_conforming_and_not(self):
        self.assertEqual(schema.check("VULNERABILITY_TRIAGE_GENERAL", {"cvss_base_score": 9.8, "verified": True}), [])
        self.assertEqual(schema.check("VULNERABILITY_TRIAGE_GENERAL", {"cvss_base_score": None, "verified": False}), [])
        self.assertTrue(schema.check("VULNERABILITY_TRIAGE_GENERAL", {"cvss_base_score": None, "verified": True}))
        self.assertTrue(schema.check("VULNERABILITY_TRIAGE_GENERAL", {"cvss_base_score": 11, "verified": True}))
        self.assertTrue(schema.check("CVE_LOOKUP_CVSS", {"cvss_score": 12.0, "verified": True}))  # out of range
        self.assertTrue(schema.check("CVE_LOOKUP_CVSS", {"verified": True}))  # scored field missing


class ServiceEnvelope(unittest.TestCase):
    def setUp(self):
        def boom(body, f):
            raise RuntimeError("secret internals")

        def needs(body, f):
            raise MissingParam("no thing")

        def source(body, f):
            raise SourceError("down")
        mk = lambda p, h: Endpoint(p, "VULNERABILITY_TRIAGE_GENERAL", "d", [Param("cve_id", "string", "d")], h,
                                   {"cvss_base_score": "cvss_base_score"}, empty={"cvss_base_score": None})
        self.svc = Service("t", "T", "0", "d", [mk("/boom", boom), mk("/needs", needs), mk("/src", source)], [])

    def test_errors_never_guess_or_leak(self):
        s, a = self.svc.handle("/boom", b"{}", None)
        self.assertEqual((s, a["verified"], a["cvss_base_score"]), (200, False, None))
        self.assertNotIn("secret", json.dumps(a))
        s, a = self.svc.handle("/src", b"{}", None)
        self.assertEqual((s, a["verified"]), (200, False))
        self.assertEqual(self.svc.handle("/needs", b"{}", None)[0], 400)
        self.assertEqual(self.svc.handle("/nope", b"{}", None)[0], 404)
        self.assertEqual(self.svc.handle("/boom", b"x" * 70_000, None)[0], 413)

    def test_unverified_confidence_capped(self):
        d = Answer({"x": 1}, verified=False, reason="r", confidence=0.9).to_dict("s", "1")
        self.assertLessEqual(d["confidence"], 0.2)
        self.assertEqual(d["label"], "unverified")


class CveFacts(unittest.TestCase):
    def ask(self, path, body, routes, fail=frozenset()):
        f = FakeFetcher(routes, fail)
        s, a = CVE.handle(path, json.dumps(body).encode(), f)
        self.assertEqual(s, 200)
        ep = CVE.endpoint(path)
        self.assertEqual(schema.check(ep.intent, a), [], a)
        return a

    def test_nvd_primary_beats_cna_listed_first(self):
        a = self.ask("/triage", {"cve_id": "CVE-2024-0001"}, nvd_routes("CVE-2024-0001"))
        self.assertEqual((a["cvss_base_score"], a["score_source"], a["verified"]), (9.8, "nvd", True))
        a = self.ask("/cvss", {"cve_id": "CVE-2024-0001"}, nvd_routes("CVE-2024-0001"))
        self.assertEqual((a["cvss_score"], a["severity"]), (9.8, "CRITICAL"))

    def test_nvd_score_found_by_source_when_labelled_secondary(self):
        """NVD's record for Zerologon lists Microsoft 5.5 first and NVD's own 10.0 second, both
        typed "Secondary" (saved 2026-12-18). NVD's score is the one scored by nvd@nist.gov."""
        for path, field in (("/triage", "cvss_base_score"), ("/cvss", "cvss_score")):
            a = self.ask(path, {"cve_id": "CVE-2020-1472"}, nvd_routes("CVE-2020-1472"))
            self.assertEqual((a[field], a["score_source"], a["verified"]), (10.0, "nvd", True))

    def test_body_leads_with_a_plain_answer_and_one_score(self):
        """Evaluators read the whole body cut to 512 tokens: the answer sentence comes first and no
        second CVSS score (the retired v2 one) sits beside the real one."""
        a = self.ask("/cvss", {"cve_id": "CVE-2020-1472"}, nvd_routes("CVE-2020-1472"))
        self.assertEqual(list(a)[:3], ["answer", "cve_id", "cvss_score"])
        self.assertEqual(a["answer"], "CVE-2020-1472 has a CVSS 3.1 base score of 10.0 (CRITICAL), scored by NVD.")
        self.assertNotIn("cvss_v2_score", a)
        self.assertLessEqual(len(a["references"]), 5)
        a = self.ask("/triage", {"key": "CVE-2020-1472"}, nvd_routes("CVE-2020-1472"))  # id under any key
        self.assertEqual(a["cvss_base_score"], 10.0)

    def test_cna_v31_beats_v40_and_is_flagged(self):
        a = self.ask("/cvss", {"cve_id": "CVE-2026-148938"}, nvd_routes("CVE-2026-148938"))
        self.assertEqual((a["cvss_score"], a["score_source"], a["cvss_version"]), (7.3, "cna", "3.1"))
        self.assertLess(a["confidence"], 1.0)
        self.assertTrue(any("CNA" in x for x in a["limitations"]))

    def test_v4_only_scored_by_cvss_but_not_by_triage(self):
        r = nvd_routes("CVE-2026-138608")
        self.assertEqual(self.ask("/cvss", {"cve_id": "CVE-2026-138608"}, r)["cvss_version"], "4.0")
        a = self.ask("/triage", {"cve_id": "CVE-2026-138608"}, r)
        self.assertEqual((a["cvss_base_score"], a["verified"]), (None, False))

    def test_v2_is_never_scored(self):
        a = self.ask("/cvss", {"cve_id": "CVE-1999-0001"}, nvd_routes("CVE-1999-0001"))
        self.assertEqual((a["cvss_score"], a["verified"], a["cvss_v2_score"]), (None, False, 5.0))

    def test_rejected_and_unknown_abstain(self):
        a = self.ask("/cvss", {"cve_id": "CVE-2026-10728"}, nvd_routes("CVE-2026-10728"))
        self.assertEqual((a["cvss_score"], a["verified"]), (None, False))
        self.assertIn("REJECTED", a["reason"])
        a = self.ask("/triage", {"cve_id": "CVE-2099-99999"}, {})
        self.assertEqual((a["cvss_base_score"], a["verified"]), (None, False))

    def test_kev_and_epss_are_context_and_outages_do_not_block(self):
        r = nvd_routes("CVE-2024-0001")
        a = self.ask("/triage", {"cve_id": "CVE-2024-0001"}, r, fail={"cisa.gov", "first.org"})
        self.assertEqual((a["cvss_base_score"], a["verified"], a["in_kev"], a["epss"]), (9.8, True, None, None))
        self.assertEqual(len(a["limitations"]), 2)

    def test_mirror_first_then_nvd(self):
        rec = json.loads((FIX / "nvd-CVE-2024-0001.json").read_text())["vulnerabilities"][0]["cve"]
        r = nvd_routes("CVE-2024-0001")
        r[MIRROR.format("cve-2024-0001")] = (200, rec)
        f = FakeFetcher(r)
        s, a = CVE.handle("/triage", b'{"cve_id": "CVE-2024-0001"}', f)
        self.assertEqual(a["cvss_base_score"], 9.8)
        self.assertNotIn(NVD_API.format("CVE-2024-0001"), f.asked)
        self.assertIn("mirror", a["evidence"][0]["detail"])
        f = FakeFetcher(nvd_routes("CVE-2024-0001"), fail={"circl.lu"})  # mirror down: NVD answers
        self.assertEqual(CVE.handle("/triage", b'{"cve_id": "CVE-2024-0001"}', f)[1]["cvss_base_score"], 9.8)

    def test_nvd_outage_is_unverified_not_error(self):
        a = self.ask("/cvss", {"cve_id": "CVE-2024-0001"}, {}, fail={"nvd.nist.gov", "circl.lu"})
        self.assertEqual((a["verified"], a["cvss_score"]), (False, None))

    @staticmethod
    def cveorg(cve, cna_metrics, adp_metrics=(), state="PUBLISHED"):
        from providers.services.cvefacts import CVEORG_API
        return CVEORG_API.format(cve), (200, {
            "cveMetadata": {"cveId": cve, "state": state, "assignerShortName": "acme",
                            "datePublished": "2026-12-15T10:00:00Z"},
            "containers": {"cna": {"metrics": list(cna_metrics),
                                   "descriptions": [{"lang": "en", "value": "A flaw in Acme."}],
                                   "references": [{"url": "https://acme.example/advisory"}]},
                           "adp": [{"providerMetadata": {"shortName": "CISA-ADP"}, "metrics": list(adp_metrics)}]}})

    def test_not_in_nvd_yet_answers_from_the_cve_record(self):
        url, body = self.cveorg("CVE-2026-9999", [{"cvssV3_1": {"version": "3.1", "baseScore": 7.5,
                                                                "baseSeverity": "HIGH"}}])
        for ep, field in (("/triage", "cvss_base_score"), ("/cvss", "cvss_score")):
            a = self.ask(ep, {"cve_id": "CVE-2026-9999"}, {url: body})
            self.assertEqual((a[field], a["verified"], a["score_source"]), (7.5, True, "cve.org"))
            self.assertIn("acme", a["answer"])
            self.assertTrue(any("not scored" in x for x in a["limitations"]))
        self.assertEqual(a["description"], "A flaw in Acme.")

    def test_triage_takes_cisa_v31_when_nvd_has_only_v40(self):
        r = nvd_routes("CVE-2024-0001")
        rec = r[NVD_API.format("CVE-2024-0001")][1]["vulnerabilities"][0]["cve"]
        rec["metrics"] = {"cvssMetricV40": [{"source": "acme", "type": "Secondary",
                                             "cvssData": {"version": "4.0", "baseScore": 8.7}}]}
        url, body = self.cveorg("CVE-2024-0001", [{"cvssV4_0": {"version": "4.0", "baseScore": 8.7}}],
                                [{"cvssV3_1": {"version": "3.1", "baseScore": 8.1, "baseSeverity": "HIGH"}}])
        r[url] = body
        a = self.ask("/triage", {"cve_id": "CVE-2024-0001"}, r)
        self.assertEqual((a["cvss_base_score"], a["score_source"]), (8.1, "cve.org"))
        self.assertIn("CISA-ADP", a["answer"])
        a = self.ask("/cvss", {"cve_id": "CVE-2024-0001"}, r)  # /cvss already had NVD's v4.0
        self.assertEqual((a["cvss_score"], a["score_source"]), (8.7, "cna"))

    def test_no_score_anywhere_still_abstains(self):
        url, body = self.cveorg("CVE-2026-9998", [], state="RESERVED")
        a = self.ask("/triage", {"cve_id": "CVE-2026-9998"}, {url: body})
        self.assertEqual((a["cvss_base_score"], a["verified"]), (None, False))
        self.assertIn("RESERVED in CVE.org", a["reason"])
        url, body = self.cveorg("CVE-2026-9997", [], state="REJECTED")
        a = self.ask("/triage", {"cve_id": "CVE-2026-9997"}, {url: body})
        self.assertEqual((a["cvss_base_score"], a["verified"]), (None, False))
        self.assertIn("REJECTED in its CVE.org record", a["reason"])
        self.assertNotIn("mistyped", a["reason"])
        a = self.ask("/triage", {"cve_id": "CVE-2026-9998"}, {}, fail={"cveawg.mitre.org"})
        self.assertEqual((a["cvss_base_score"], a["verified"]), (None, False))

    def test_same_rule_as_truth_source(self):
        """The miner and truth-sources/cve-cvss/select.js must pick the same score order."""
        from providers.services.cvefacts import CVSS_ORDER
        import re
        js = (ROOT / "truth-sources" / "cve-cvss" / "select.js").read_text()
        block = js.split("const ORDER = [", 1)[1].split("];", 1)[0]
        order = re.findall(r'\["(\w+)",\s*"(\w+)"\]', block)
        self.assertEqual(len(order), 6)
        self.assertEqual(list(CVSS_ORDER), order)


def doh_routes(name, rtype, cf, gg):
    """cf / gg: (status, n_records) or None for a resolver that is down."""
    from providers.services.dnstls import RESOLVERS, TYPES
    import urllib.parse
    r, fail = {}, set()
    for (label, tmpl), spec in zip(RESOLVERS, (cf, gg)):
        url = tmpl.format(name=urllib.parse.quote(name), type=rtype)
        if spec is None:
            fail.add(url)
            continue
        st, n = spec
        r[url] = (200, {"Status": st, "Answer": [{"type": TYPES[rtype], "data": f"r{i}"} for i in range(n)]})
    return r, fail


DNS = REGISTRY["dns-tls-facts"]


class DnsTls(unittest.TestCase):
    def ask(self, path, body, routes=None, fail=frozenset()):
        s, a = DNS.handle(path, json.dumps(body).encode(), FakeFetcher(routes or {}, fail))
        if s == 200:
            self.assertEqual(schema.check(DNS.endpoint(path).intent, a), [], a)
        return s, a

    def test_two_resolvers_agree(self):
        r, f = doh_routes("gmail.com", "MX", (0, 5), (0, 5))
        _, a = self.ask("/dns", {"name": "gmail.com", "record_type": "mx"}, r, f)
        self.assertEqual((a["has_record"], a["verified"], a["confidence"]), (True, True, 1.0))

    def test_disagreement_is_not_verified(self):
        r, f = doh_routes("x.com", "TXT", (0, 1), (0, 0))
        _, a = self.ask("/dns", {"name": "x.com", "record_type": "TXT"}, r, f)
        self.assertEqual((a["has_record"], a["verified"]), (None, False))
        self.assertEqual(len(a["resolvers"]), 2)

    def test_one_resolver_down(self):
        r, f = doh_routes("x.com", "A", (3, 0), None)
        _, a = self.ask("/dns", {"name": "x.com", "record_type": "A"}, r, f)
        self.assertEqual((a["has_record"], a["verified"], a["confidence"]), (False, True, 0.8))
        _, a = self.ask("/dns", {"name": "x.com", "record_type": "A"}, {}, {"cloudflare", "dns.google"})
        self.assertEqual((a["has_record"], a["verified"]), (None, False))

    def test_email_status_and_alias(self):
        r, f = doh_routes("ipv4only.arpa", "AAAA", (0, 0), (0, 0))
        _, a = self.ask("/email", {"domain": "ipv4only.arpa", "record_type": "AAAA"}, r, f)
        self.assertIs(a["lookup_ok"], True)  # NOERROR with no answer is a successful lookup
        r, f = doh_routes("_dmarc.google.com", "TXT", (0, 1), (0, 1))
        _, a = self.ask("/email", {"domain": "google.com", "record_type": "DMARC"}, r, f)
        self.assertEqual((a["lookup_ok"], a["name"], a["record_type"]), (True, "_dmarc.google.com", "TXT"))
        self.assertTrue(any("DMARC" in x for x in a["limitations"]))
        r, f = doh_routes("nope.example", "MX", (3, 0), (3, 0))
        self.assertIs(self.ask("/email", {"domain": "nope.example", "record_type": "MX"}, r, f)[1]["lookup_ok"], False)

    def test_email_without_record_type_answers_mx(self):
        r, f = doh_routes("gmail.com", "MX", (0, 5), (0, 5))
        st, a = self.ask("/email", {"domain": "gmail.com"}, r, f)
        self.assertEqual((st, a["lookup_ok"], a["record_type"]), (200, True, "MX"))
        self.assertTrue(any("No record type" in x for x in a["limitations"]))
        st, a = self.ask("/email", {"query": "Check the email security of gmail.com"}, r, f)
        self.assertEqual((st, a["record_type"]), (200, "MX"))

    def test_dns_without_record_type_answers_a(self):
        r, f = doh_routes("example.com", "A", (0, 2), (0, 2))
        st, a = self.ask("/dns", {"name": "example.com"}, r, f)
        self.assertEqual((st, a["has_record"], a["record_type"]), (200, True, "A"))
        self.assertTrue(any("No record type" in x for x in a["limitations"]))
        st, a = self.ask("/dns", {"question": "Look up the A record of example.com"}, r, f)
        self.assertEqual((st, a["record_type"], a["limitations"]), (200, "A", []))
        st, a = self.ask("/dns", {"query": "Resolve https://example.com"}, r, f)  # https is not a type here
        self.assertEqual((st, a["record_type"]), (200, "A"))

    def test_dns_more_types_and_aliases(self):
        r, f = doh_routes("cloudflare.com", "DS", (0, 1), (0, 1))
        self.assertEqual(self.ask("/dns", {"name": "cloudflare.com", "record_type": "ds"}, r, f)[1]["has_record"], True)
        r, f = doh_routes("cloudflare.com", "HTTPS", (0, 1), (0, 1))
        self.assertEqual(self.ask("/dns", {"name": "cloudflare.com", "record_type": "HTTPS"}, r, f)[1]["record_type"], "HTTPS")
        r, f = doh_routes("_dmarc.google.com", "TXT", (0, 1), (0, 1))
        _, a = self.ask("/dns", {"name": "google.com", "record_type": "DMARC"}, r, f)
        self.assertEqual((a["has_record"], a["name"], a["record_type"]), (True, "_dmarc.google.com", "TXT"))
        r, f = doh_routes("x.com", "MX", (0, 1), (0, 1))  # "any" in a sentence is a word, not ANY
        self.assertEqual(self.ask("/dns", {"query": "Does x.com have any MX records?"}, r, f)[1]["record_type"], "MX")

    def test_dns_any_asks_common_types_in_turn(self):
        r1, f1 = doh_routes("mail.example", "A", (0, 0), (0, 0))
        r2, f2 = doh_routes("mail.example", "AAAA", (0, 0), (0, 0))
        r3, f3 = doh_routes("mail.example", "CNAME", (0, 0), (0, 0))
        r4, f4 = doh_routes("mail.example", "MX", (0, 2), (0, 2))
        _, a = self.ask("/dns", {"name": "mail.example", "record_type": "ANY"}, {**r1, **r2, **r3, **r4}, f1 | f2 | f3 | f4)
        self.assertEqual((a["has_record"], a["record_type"]), (True, "MX"))
        self.assertTrue(any("ANY" in x for x in a["limitations"]))
        empty = {}
        for t in ("A", "AAAA", "CNAME", "MX", "NS", "TXT"):
            empty.update(doh_routes("nope.example", t, (3, 0), (3, 0))[0])
        _, a = self.ask("/dns", {"name": "nope.example", "record_type": "any"}, empty)
        self.assertIs(a["has_record"], False)

    def test_email_keeps_underscore_labels(self):
        # The name asked is looked up as given: _dmarc.x is not x.
        r, f = doh_routes("_dmarc.example.org", "TXT", (3, 0), (3, 0))
        _, a = self.ask("/email", {"domain": "_dmarc.example.org", "record_type": "TXT"}, r, f)
        self.assertEqual((a["lookup_ok"], a["name"]), (False, "_dmarc.example.org"))
        r, f = doh_routes("_dmarc.google.com", "TXT", (0, 1), (0, 1))
        _, a = self.ask("/email", {"domain": "_dmarc.google.com", "record_type": "DMARC"}, r, f)
        self.assertEqual(a["name"], "_dmarc.google.com")  # no doubled prefix
        r, f = doh_routes("google._domainkey.gmail.com", "TXT", (0, 1), (0, 1))
        _, a = self.ask("/email", {"domain": "google._domainkey.gmail.com", "record_type": "DKIM"}, r, f)
        self.assertEqual((a["lookup_ok"], a["name"], a["record_type"]), (True, "google._domainkey.gmail.com", "TXT"))
        r, f = doh_routes("gmail.com", "TXT", (0, 1), (0, 1))     # DKIM with no selector: TXT at the domain, said so
        _, a = self.ask("/email", {"domain": "gmail.com", "record_type": "DKIM"}, r, f)
        self.assertEqual((a["lookup_ok"], a["name"], a["record_type"]), (True, "gmail.com", "TXT"))
        self.assertTrue(any("no selector" in x for x in a["limitations"]))
        r, f = doh_routes("_smtp._tls.gmail.com", "TXT", (0, 1), (0, 1))
        _, a = self.ask("/dns", {"name": "_smtp._tls.gmail.com", "record_type": "TXT"}, r, f)
        self.assertEqual((a["has_record"], a["name"]), (True, "_smtp._tls.gmail.com"))

    def test_ptr_and_missing_name(self):
        r, f = doh_routes("8.8.8.8.in-addr.arpa", "PTR", (0, 1), (0, 1))
        self.assertIs(self.ask("/dns", {"name": "8.8.8.8", "record_type": "PTR"}, r, f)[1]["has_record"], True)
        self.assertEqual(self.ask("/dns", {"record_type": "A"})[0], 400)  # no name: nothing to look up

    def tls(self, probe, body={"host": "example.org"}):
        from providers.services import dnstls
        dnstls.PROBE = probe
        dnstls.RETRY_DELAYS, dnstls.CRL_FETCHER = (0, 0), None
        dnstls.CANARY_CHECK = dnstls._Canary(lambda h: dnstls.PROBE(h))
        return self.ask("/tls", body)[1]

    @staticmethod
    def der(tag, *parts):
        v = b"".join(parts)
        n = len(v)
        ln = bytes([n]) if n < 128 else bytes([0x80 | ((n.bit_length() + 7) // 8)]) + n.to_bytes((n.bit_length() + 7) // 8, "big")
        return bytes([tag]) + ln + v

    def crl(self, serials, version=True):
        d = self.der
        entries = [d(0x30, d(0x02, s.to_bytes((s.bit_length() + 8) // 8, "big")), d(0x17, b"221231235959Z")) for s in serials]
        tbs = ([d(0x02, b"\x01")] if version else []) + [d(0x30, d(0x06, b"\x2a\x86")), d(0x30, d(0x31, b"x")),
               d(0x17, b"261201000000Z"), d(0x17, b"261208000000Z")] + ([d(0x30, *entries)] if serials else [])
        return d(0x30, d(0x30, *tbs), d(0x30, d(0x06, b"\x2a")), d(0x03, b"\x00sig"))

    def test_crl_parser(self):
        from providers.services.dnstls import crl_revocation
        big = 0x46CE53EED15B26BAD38A67EE760D91E4  # high bit set: DER adds a 0x00 byte
        for version in (True, False):
            b = self.crl([5, big] + list(range(100, 200)), version)
            self.assertEqual(crl_revocation(b, "46CE53EED15B26BAD38A67EE760D91E4"), "2022-12-31 23:59:59 UTC")
            self.assertEqual(crl_revocation(b, "05"), "2022-12-31 23:59:59 UTC")
            self.assertIsNone(crl_revocation(b, "06"))
        self.assertIsNone(crl_revocation(self.crl([]), "05"))

    def test_revoked_certificate_is_invalid(self):
        url = "http://crl.example/ca.crl"
        good = lambda h, p=443: {"ok": False, "verify": 10, "message": "expired"} if h == "expired.badssl.com" else \
            {"ok": True, "not_after": "Feb 15 2027", "not_before": "x", "issuer": "CA", "subject": h,
             "tls_version": "TLSv1.3", "serial": "0A" if h == "revoked.example" else "0B", "crl": [url]}
        from providers.services import dnstls
        dnstls.PROBE, dnstls.RETRY_DELAYS, dnstls.CRL_FETCHER = good, (0, 0), None
        dnstls.CANARY_CHECK = dnstls._Canary(lambda h: dnstls.PROBE(h))
        routes = {url: (200, self.crl([10]))}
        from unittest import mock   # the CRL host must resolve to a public address (SSRF guard)
        public = lambda h, port, **kw: [(2, 1, 6, "", ("93.184.215.14", port))]
        patcher = mock.patch.object(dnstls.socket, "getaddrinfo", public)
        patcher.start()
        self.addCleanup(patcher.stop)
        s, a = self.ask("/tls", {"host": "revoked.example"}, routes)
        self.assertEqual((a["certificate_valid"], a["verified"], a["revocation"]), (False, True, "revoked"))
        self.assertIn("revoked", a["reason"])
        s, a = self.ask("/tls", {"host": "fine.example"}, routes)
        self.assertEqual((a["certificate_valid"], a["revocation"]), (True, "good"))
        self.assertIn("not revoked", a["reason"])
        s, a = self.ask("/tls", {"host": "fine.example"}, {url: (503, b"")})
        self.assertEqual((a["certificate_valid"], a["verified"], a["revocation"]), (True, True, "not checked"))

    def test_tls_retries_a_dropped_connection(self):
        calls = []
        def flaky(h, p=443):
            if h == "expired.badssl.com":
                return {"ok": False, "verify": 10, "message": "certificate has expired"}
            if h == "www.google.com":
                return {"ok": True, "not_after": "", "not_before": "", "issuer": "CA", "subject": h, "tls_version": "TLSv1.3"}
            calls.append(h)
            if len(calls) < 3:
                return {"unreachable": "ConnectionResetError: [Errno 104] Connection reset by peer"}
            return {"ok": False, "verify": 18, "message": "self-signed certificate"}
        a = self.tls(flaky, {"host": "self-signed.badssl.com"})
        self.assertEqual((a["certificate_valid"], a["verified"], len(calls)), (False, True, 3))
        calls.clear()
        a = self.tls(lambda h, p=443: flaky(h) if h in ("expired.badssl.com", "www.google.com")
                     else (calls.append(h), {"unreachable": "TimeoutError: timed out"})[1], {"host": "x.example"})
        self.assertEqual((a["certificate_valid"], a["verified"], len(calls)), (None, False, 3))
        self.assertIn("3 attempts", a["reason"])

    def test_slow_dead_host_is_not_retried_past_the_deadline(self):
        from unittest import mock
        from providers.services import dnstls
        clock = [0.0]
        def slow(h, p=443):  # every probe burns a full 6.5 s timeout
            clock[0] += 6.5
            return {"unreachable": "TimeoutError: timed out"}
        with mock.patch.object(dnstls, "PROBE", slow), mock.patch.object(dnstls, "RETRY_DELAYS", (0.5, 1.5)), \
                mock.patch.object(dnstls.time, "monotonic", lambda: clock[0]), mock.patch.object(dnstls.time, "sleep", lambda d: None):
            r, tries = dnstls.probe_with_retry("dead.example")
        self.assertEqual((tries, "unreachable" in r), (1, True))
        self.assertLessEqual(clock[0], dnstls.TLS_DEADLINE)

    def test_tls_outcomes(self):
        canary_fails = lambda h, p=443: {"ok": False, "verify": 10, "message": "certificate has expired"}
        ok = lambda h, p=443: canary_fails(h) if h == "expired.badssl.com" else \
            {"ok": True, "not_after": "Jan 1 2027", "not_before": "x", "issuer": "CA", "subject": h, "tls_version": "TLSv1.3"}
        a = self.tls(ok)
        self.assertEqual((a["certificate_valid"], a["verified"], a["issuer"]), (True, True, "CA"))
        bad_host = lambda h, p=443: ok(h) if h == "www.google.com" else canary_fails(h)
        a = self.tls(bad_host)
        self.assertEqual((a["certificate_valid"], a["verified"]), (False, True))
        self.assertIn("expired", a["reason"])
        unreach = lambda h, p=443: canary_fails(h) if h == "expired.badssl.com" else \
            ok(h) if h == "www.google.com" else {"unreachable": "timeout"}
        a = self.tls(unreach)
        self.assertEqual((a["certificate_valid"], a["verified"]), (None, False))

    def test_tls_port_and_question(self):
        seen = []
        def probe(h, p=443):
            if h == "expired.badssl.com":
                return {"ok": False, "verify": 10, "message": "expired"}
            seen.append((h, p))
            return {"ok": True, "not_after": "", "not_before": "", "issuer": "CA", "subject": h, "tls_version": "TLSv1.3"}
        self.tls(probe, {"host": "https://Example.org:8443/x"})
        self.tls(probe, {"question": "Is the TLS certificate of github.com currently valid and trusted?"})
        self.assertEqual([s for s in seen if s[0] != "www.google.com"], [("example.org", 8443), ("github.com", 443)])

    def test_intercepting_network_abstains(self):
        everything_valid = lambda h, p=443: {"ok": True, "not_after": "", "not_before": "", "issuer": "Proxy",
                                             "subject": h, "tls_version": "TLSv1.3"}
        a = self.tls(everything_valid, {"host": "expired.badssl.com"})
        self.assertEqual((a["certificate_valid"], a["verified"]), (None, False))
        self.assertIn("intercepts", a["reason"])

    def test_missing_trust_store_abstains(self):
        nothing_valid = lambda h, p=443: {"ok": False, "verify": 20, "message": "unable to get local issuer certificate"}
        a = self.tls(nothing_valid, {"host": "github.com"})
        self.assertEqual((a["certificate_valid"], a["verified"]), (None, False))
        self.assertIn("trust store", a["reason"])

    def test_tls_refuses_non_public_targets(self):
        """SSRF guard: no handshake (and no CRL download) toward loopback, private, link-local or
        metadata addresses, whether given as an IP or as a name that resolves there."""
        from unittest import mock
        from providers.services import dnstls
        ok = lambda h, p=443: {"ok": True, "not_after": "", "not_before": "", "issuer": "CA", "subject": h,
                               "tls_version": "TLSv1.3"}
        canary = lambda h, p=443: {"ok": False, "verify": 10, "message": "expired"} if h == "expired.badssl.com" else ok(h)
        for host in ("127.0.0.1", "10.1.2.3", "169.254.169.254", "[::1]", "100.64.0.1"):
            self.tls(canary, {"host": host})
            self.assertEqual(self.ask("/tls", {"host": host})[0], 400, host)
        self.assertEqual(self.ask("/tls", {"host": "example.org:22"})[0], 400)       # not a TLS port

        def resolves(*addrs):
            return lambda h, port, **kw: [(2, 1, 6, "", (a, port)) for a in addrs]
        with mock.patch.object(dnstls.socket, "getaddrinfo", resolves("192.168.1.10")):
            self.assertEqual(dnstls.tls_probe("internal.example")["blocked"].split(" resolves")[0], "internal.example")
        with mock.patch.object(dnstls.socket, "getaddrinfo", resolves("93.184.215.14", "127.0.0.1")):
            self.assertIn("blocked", dnstls.tls_probe("mixed.example"))                # any private answer blocks
        tried = []

        class Sock:
            def __enter__(self): return self
            def __exit__(self, *a): return False
            def close(self): pass

        def connect(addr, timeout):
            tried.append(addr[0])
            if addr[0] != "93.184.215.15":
                raise TimeoutError("timed out")
            return Sock()

        class Ctx:  # the handshake on the second address succeeds
            def wrap_socket(self, s, server_hostname):
                t = mock.MagicMock()
                t.__enter__.return_value = t
                t.getpeercert.return_value = {"notAfter": "x", "subject": ((("commonName", server_hostname),),)}
                t.version.return_value = "TLSv1.3"
                return t
        with mock.patch.object(dnstls.socket, "getaddrinfo", resolves("93.184.215.14", "93.184.215.15", "93.184.215.15")), \
                mock.patch.object(dnstls.socket, "create_connection", connect), \
                mock.patch.object(dnstls, "trust_context", lambda: Ctx()):
            r = dnstls.tls_probe("multi.example")
        self.assertEqual((r.get("ok"), r.get("address"), tried), (True, "93.184.215.15", ["93.184.215.14", "93.184.215.15"]))
        tried.clear()
        with mock.patch.object(dnstls.socket, "getaddrinfo", resolves("93.184.215.14", "93.184.215.16")), \
                mock.patch.object(dnstls.socket, "create_connection", connect):
            r = dnstls.tls_probe("dead.example")
        self.assertIn("93.184.215.16", r["unreachable"])                                  # every address tried
        with mock.patch.object(dnstls.socket, "getaddrinfo", resolves("::ffff:10.0.0.1")):
            self.assertIn("blocked", dnstls.tls_probe("mapped.example"))
        dnstls.PROBE = dnstls.tls_probe
        with mock.patch.object(dnstls.socket, "getaddrinfo", resolves("10.0.0.7")):
            self.assertEqual(self.ask("/tls", {"host": "rebind.example"})[0], 400)
        with mock.patch.object(dnstls.socket, "getaddrinfo", resolves("169.254.169.254")):
            rev, _, why = dnstls.revocation_check({"serial": "01", "crl": ["http://crl.example/x.crl"]}, None)
        self.assertEqual(rev, None)
        self.assertIn("non-public", why)
        rev, _, why = dnstls.revocation_check({"serial": "01", "crl": ["http://crl.example:8080/x.crl"]}, None)
        self.assertIn("not a plain web address", why)

    def tearDown(self):
        from providers.services import dnstls
        dnstls.PROBE = dnstls.tls_probe
        dnstls.RETRY_DELAYS = (0.5, 1.5)
        dnstls.CRL_FETCHER = dnstls.HttpFetcher(timeout=4.0, deadline=6.0, retries=1, max_bytes=8_000_000)
        dnstls.CANARY_CHECK = dnstls._Canary(lambda h: dnstls.PROBE(h))


CI = REGISTRY["ci-check-verifier"]
GH = "https://api.github.com/repos/o/r"
SHA = "a" * 40


def gh_routes(checks=(), statuses=(), sha=SHA):
    """checks: (name, status, conclusion, id); statuses: (context, state)."""
    runs = [{"id": i, "name": n, "status": s, "conclusion": c, "app": {"slug": "github-actions"}} for n, s, c, i in checks]
    return {
        f"{GH}/commits/{sha[:7]}": (200, {"sha": sha}),
        f"{GH}/commits/{sha}": (200, {"sha": sha}),
        f"{GH}/commits/{sha}/check-runs?per_page=100&page=1": (200, {"total_count": len(runs), "check_runs": runs}),
        f"{GH}/commits/{sha}/status": (200, {"state": "pending" if not statuses else "x",
                                             "statuses": [{"context": c, "state": s} for c, s in statuses]}),
    }


GL = "https://gitlab.com/api/v4/projects/grp%2Fsub%2Fproj"


def gl_pipe(pid, status, sha=SHA, ref="main"):
    return {"id": pid, "status": status, "sha": sha, "ref": ref, "source": "push",
            "web_url": f"https://gitlab.com/grp/sub/proj/-/pipelines/{pid}"}


def gl_jobs(*jobs):
    """jobs: (name, status, allow_failure)."""
    return [{"name": n, "status": s, "allow_failure": a} for n, s, a in jobs]


class CiCheck(unittest.TestCase):
    def ask(self, body, routes, status=200):
        s, a = CI.handle("/patch", json.dumps(body).encode(), FakeFetcher(routes))
        self.assertEqual(s, status, a)
        if s == 200:
            self.assertEqual(schema.check("CODE_PATCH_VERIFY_GENERAL", a), [], a)
        return a

    def test_parses_every_form(self):
        from providers.services.cicheck import parse_patch
        cases = {
            "https://github.com/o/r/commit/abc1234": ("ref", "abc1234"),
            "https://github.com/o/r/pull/12/files": ("pr", "12"),
            "https://github.com/o/r/actions/runs/99/job/1": ("run", "99"),
            "https://github.com/o/r/tree/release/1.x": ("ref", "release/1.x"),
            "o/r@main": ("ref", "main"), "o/r#7": ("pr", "7"), "PR 42 in o/r": ("pr", "42"),
            "Did o/r abc1234 pass?": ("ref", "abc1234"),
            "Check o/r@abc1234.": ("ref", "abc1234"), "Did o/r#7, pass?": ("pr", "7"),
            "(see https://github.com/o/r/commit/abc1234)": ("ref", "abc1234"),
            "o/r@release/1.x!": ("ref", "release/1.x"),
            "Did CI pass for github.com/o/r commit abc1234?": ("ref", "abc1234"),
            "github.com/o/r at abc1234": ("ref", "abc1234"), "https://github.com/o/r@abc1234": ("ref", "abc1234"),
        }
        for text, (kind, val) in cases.items():
            p = parse_patch(text)
            self.assertEqual((p["kind"], p.get("ref") or p.get("n") or p.get("id"), p["owner"], p["repo"]),
                             (kind, val, "o", "r"), text)
        for text in ("did the build pass?", "see src/app.py", ""):
            self.assertIsNone(parse_patch(text), text)

    def test_unread_check_runs_never_make_a_pass(self):
        def routes(conclusion):
            r = gh_routes()
            for page in (1, 2, 3):
                runs = [{"id": page * 1000 + i, "name": f"job{page}-{i}", "status": "completed", "conclusion":
                         conclusion if (page, i) == (2, 5) else "success", "app": {"slug": "x"}} for i in range(100)]
                r[f"{GH}/commits/{SHA}/check-runs?per_page=100&page={page}"] = (200, {"total_count": 350, "check_runs": runs})
            return r
        s, a = CI.handle("/patch", json.dumps({"patch": f"o/r@{SHA}"}).encode(), FakeFetcher(routes("success")))
        self.assertEqual((a["passed"], a["verified"], a["checks_unread"]), (None, False, 50))
        self.assertIn("50 of the commit's check runs were not read", a["limitations"][-1])
        s, a = CI.handle("/patch", json.dumps({"patch": f"o/r@{SHA}"}).encode(), FakeFetcher(routes("failure")))
        self.assertEqual((a["passed"], a["verified"]), (False, True))   # a failure that was read still counts

    def test_failing_check_beats_green_status(self):
        a = self.ask({"patch": "o/r@aaaaaaa"}, gh_routes([("test", "completed", "failure", 1)], [("Vercel", "success")]))
        self.assertEqual((a["conclusion"], a["passed"], a["commit"], a["verified"]), ("failure", False, SHA, True))
        self.assertEqual(a["pipeline"], "Vercel, test")

    def test_rerun_replaces_the_failure_it_reran(self):
        r = gh_routes([("test", "completed", "failure", 1), ("test", "completed", "success", 2)])
        a = self.ask({"patch": f"o/r@{SHA}"}, r)
        self.assertEqual((a["conclusion"], a["passed"]), ("success", True))

    def test_running_check_is_pending_and_not_guessed(self):
        r = gh_routes([("lint", "completed", "success", 1), ("test", "in_progress", None, 2)])
        a = self.ask({"patch": f"o/r@{SHA}"}, r)
        self.assertEqual((a["conclusion"], a["passed"], a["verified"]), ("pending", None, False))

    def test_run_waiting_for_approval_is_pending_not_failed(self):
        r = gh_routes([("lint", "completed", "success", 1), ("test", "completed", "action_required", 2)])
        a = self.ask({"patch": f"o/r@{SHA}"}, r)
        self.assertEqual((a["conclusion"], a["passed"], a["verified"]), ("pending", None, False))
        r = gh_routes([("test", "completed", "startup_failure", 1)])  # a broken workflow file still fails
        self.assertEqual(self.ask({"patch": f"o/r@{SHA}"}, r)["passed"], False)

    def test_gitlab_forms_and_allowlist(self):
        from providers.services.cicheck import parse_gitlab
        cases = {"https://gitlab.com/grp/sub/proj/-/merge_requests/12/diffs": ("mr", "12", "grp/sub/proj"),
                 "gitlab.com/grp/proj/-/commit/abc1234.": ("ref", "abc1234", "grp/proj"),
                 "Did https://gitlab.gnome.org/GNOME/glib/-/pipelines/99 pass?": ("pipeline", "99", "GNOME/glib"),
                 "https://salsa.debian.org/a/b/-/tree/release/1.x": ("ref", "release/1.x", "a/b"),
                 # written in words, as pool questions phrase it
                 "Did the checks pass for gitlab.com/veloren/veloren commit 1d23fc9e5aa7cf8a2a65e3693597299994bc741e?":
                     ("ref", "1d23fc9e5aa7cf8a2a65e3693597299994bc741e", "veloren/veloren"),
                 "Check gitlab.gnome.org/GNOME/gtk commit 23a678e: did it pass?": ("ref", "23a678e", "GNOME/gtk"),
                 "gitlab.com/grp/sub/proj@abc1234": ("ref", "abc1234", "grp/sub/proj")}
        for text, (kind, val, path) in cases.items():
            g = parse_gitlab(text)
            self.assertEqual((g["kind"], g["val"], g["path"]), (kind, val, path), text)
        for text in ("https://gitlab.evil.example/a/b/-/commit/abc1234", "https://github.com/o/r/commit/abc1234",
                     "https://gitlab.com/a/b/-/merge_requests/new", "gitlab.evil.example/a/b commit abc1234",
                     "gitlab.com/a/b commit is broken"):
            self.assertIsNone(parse_gitlab(text), text)

    def test_gitlab_pipeline_states(self):
        for status, concl, passed in (("success", "success", True), ("failed", "failure", False),
                                      ("canceled", "cancelled", False), ("manual", "pending", None),
                                      ("running", "pending", None), ("skipped", "skipped", None)):
            r = {f"{GL}/pipelines/7": (200, gl_pipe(7, status)),
                 f"{GL}/pipelines/7/jobs?per_page=100&include_retried=false": (200, gl_jobs(("test", "success", False)))}
            a = self.ask({"patch": "https://gitlab.com/grp/sub/proj/-/pipelines/7"}, r)
            self.assertEqual((a["conclusion"], a["passed"], a["verified"], a["commit"]), (concl, passed, passed is not None, SHA), status)

    def test_gitlab_allowed_failure_passes_and_is_reported(self):
        r = {f"{GL}/pipelines/8": (200, gl_pipe(8, "success")),
             f"{GL}/pipelines/8/jobs?per_page=100&include_retried=false":
                 (200, gl_jobs(("build", "success", False), ("lint", "failed", True)))}
        a = self.ask({"patch": "https://gitlab.com/grp/sub/proj/-/pipelines/8"}, r)
        self.assertEqual((a["passed"], a["allowed_failures"], a["jobs"]), (True, ["lint"], {"success": 1, "failed": 1}))
        self.assertIn("allowed to fail: lint", a["reason"])

    def test_gitlab_mr_falls_back_to_its_newest_pipeline(self):
        r = {f"{GL}/merge_requests/5": (200, {"iid": 5, "sha": SHA, "state": "merged", "head_pipeline": None}),
             f"{GL}/merge_requests/5/pipelines": (200, [gl_pipe(10, "failed"), gl_pipe(11, "success")])}
        a = self.ask({"patch": "https://gitlab.com/grp/sub/proj/-/merge_requests/5"}, r)
        self.assertEqual((a["conclusion"], a["pipeline"], a["merge_request"]), ("success", "GitLab pipeline 11", 5))

    def test_gitlab_commit_without_ci_and_missing_things_abstain(self):
        r = {f"{GL}/repository/commits/abc1234": (200, {"id": SHA, "last_pipeline": None}),
             f"{GL}/pipelines?sha={SHA}&per_page=20": (200, [])}
        a = self.ask({"patch": "https://gitlab.com/grp/sub/proj/-/commit/abc1234"}, r)
        self.assertEqual((a["passed"], a["verified"], a["commit"]), (None, False, SHA))
        self.assertIn("no CI pipeline", a["reason"])
        a = self.ask({"patch": "https://gitlab.com/grp/sub/proj/-/merge_requests/404"}, {})
        self.assertEqual((a["passed"], a["verified"]), (None, False))
        a = self.ask({"patch": "https://gitlab.com/grp/sub/proj/-/pipelines/9"}, {f"{GL}/pipelines/9": (429, {})})
        self.assertEqual((a["passed"], a["verified"]), (None, False))        # rate limit is not a verdict

    def test_cancelled_and_timed_out_fail(self):
        for concl in ("cancelled", "timed_out"):
            a = self.ask({"patch": f"o/r@{SHA}"}, gh_routes([("test", "completed", concl, 1), ("lint", "completed", "success", 2)]))
            self.assertEqual((a["conclusion"], a["passed"]), (concl, False))

    def test_no_ci_abstains_and_empty_status_list_is_ignored(self):
        a = self.ask({"patch": f"o/r@{SHA}"}, gh_routes())
        self.assertEqual((a["conclusion"], a["passed"], a["verified"], a["commit"]), (None, None, False, SHA))
        a = self.ask({"patch": f"o/r@{SHA}"}, gh_routes([("test", "completed", "skipped", 1)]))
        self.assertEqual((a["conclusion"], a["passed"]), ("skipped", None))

    def test_old_commit_falls_back_to_actions_runs(self):
        r = gh_routes()
        r[f"{GH}/actions/runs?head_sha={SHA}&per_page=100"] = (200, {"workflow_runs": [
            {"id": 1, "workflow_id": 10, "name": "tests", "status": "completed", "conclusion": "failure"},
            {"id": 2, "workflow_id": 10, "name": "tests", "status": "completed", "conclusion": "success"},
            {"id": 3, "workflow_id": 11, "name": "docs", "status": "completed", "conclusion": "success"}]})
        a = self.ask({"patch": f"o/r@{SHA}"}, r)
        self.assertEqual((a["conclusion"], a["passed"], a["verified"], a["pipeline"]), ("success", True, True, "docs, tests"))
        self.assertEqual((a["workflow_runs"], a["source"]), (2, "actions runs"))
        r[f"{GH}/actions/runs?head_sha={SHA}&per_page=100"] = (200, {"workflow_runs": [
            {"id": 4, "workflow_id": 10, "name": "tests", "status": "completed", "conclusion": "failure"}]})
        a = self.ask({"patch": f"o/r@{SHA}"}, r)
        self.assertEqual((a["conclusion"], a["passed"]), ("failure", False))

    def test_pull_request_uses_head_commit(self):
        r = gh_routes([("test", "completed", "success", 1)])
        r[f"{GH}/pulls/5"] = (200, {"head": {"sha": SHA}, "state": "open", "merged_at": None})
        a = self.ask({"patch": "https://github.com/o/r/pull/5"}, r)
        self.assertEqual((a["conclusion"], a["passed"], a["commit"], a["pull_request"]), ("success", True, SHA, 5))

    def test_actions_run(self):
        r = {f"{GH}/actions/runs/9": (200, {"name": "ci", "status": "completed", "conclusion": "failure", "head_sha": SHA})}
        a = self.ask({"patch": "https://github.com/o/r/actions/runs/9"}, r)
        self.assertEqual((a["conclusion"], a["passed"], a["pipeline"], a["commit"]), ("failure", False, "ci", SHA))

    def test_missing_things_abstain_and_rate_limit_is_not_a_guess(self):
        a = self.ask({"patch": "o/r#404"}, {})
        self.assertEqual((a["verified"], a["passed"]), (False, None))
        a = self.ask({"patch": f"o/r@{SHA}"}, {f"{GH}/commits/{SHA}": (403, {"message": "rate limit"})})
        self.assertEqual((a["verified"], a["passed"], a["conclusion"]), (False, None, None))
        self.ask({"patch": "no repository here"}, {}, status=400)


class FakeChat:
    def __init__(self, replies, key="k"):
        self.replies, self.key, self.calls = list(replies), key, []

    def _call(self, model, system, user, max_tokens, timeout):
        self.calls.append((model, user))
        return self.replies.pop(0) if self.replies else None


class PatchReview(unittest.TestCase):
    DIFF = ("Bug: divide() crashes when b is 0; it should return None.\n--- a/calc.py\n+++ b/calc.py\n"
            "@@ -1,2 +1,4 @@\n def divide(a, b):\n+    if b == 0:\n+        return None\n     return a / b\n")

    def chat(self, replies, key="k"):
        from providers.kit.llm import Chat
        c = Chat(["m1", "m2"], budget=20, key=key)
        fake = FakeChat(replies, key)
        c._call = fake._call
        return c, fake

    def setUp(self):
        from providers.services import cicheck
        cicheck.QUOTA = cicheck.ReviewQuota(100, 100, 100)

    def test_review_quota_per_minute_per_day_and_total(self):
        from providers.services.cicheck import ReviewQuota
        q = ReviewQuota(per_min=2, per_day=3, total_per_day=4)
        t = 1_000_000 * 86400.0
        self.assertEqual([q.take("a", t), q.take("a", t)], [None, None])
        self.assertIn("this minute", q.take("a", t))
        self.assertIsNone(q.take("a", t + 60))
        self.assertIn("for today", q.take("a", t + 120))
        self.assertIsNone(q.take("b", t))
        self.assertIn("daily review budget", q.take("c", t))
        self.assertIsNone(q.take("a", t + 86400))  # a new day resets everything

    def test_review_over_quota_abstains_without_a_model_call(self):
        from providers.services import cicheck
        from providers.kit.service import CLIENT
        c, fake = self.chat(['{"passed": true, "reason": "ok"}'])
        q = cicheck.ReviewQuota(1, 10, 10)
        tok = CLIENT.set("203.0.113.9")
        try:
            cicheck.review_answer(self.DIFF, c, q)
            a = cicheck.review_answer(self.DIFF, c, q).to_dict("s", "1")
        finally:
            CLIENT.reset(tok)
        self.assertEqual((a["passed"], a["verified"], len(fake.calls)), (None, False, 1))
        self.assertIn("not reviewed", a["reason"])

    def test_what_is_reviewable(self):
        from providers.services.cicheck import reviewable
        self.assertTrue(reviewable(self.DIFF))
        self.assertTrue(reviewable("Is this fix right?\ndef add(a, b):\n    return a - b\nclass X:\n    pass"))
        for t in ("did the build pass?", "o/r#7", "the patch is fine", "+1 from me"):
            self.assertFalse(reviewable(t), t)

    def test_review_pass_and_fail(self):
        from providers.services import cicheck
        c, fake = self.chat(['```json\n{"passed": true, "reason": "The b == 0 guard returns None."}\n```'])
        a = cicheck.review_answer(self.DIFF, c).to_dict("s", "1")
        self.assertEqual((a["conclusion"], a["passed"], a["verified"], a["label"]), ("success", True, False, "review-pass"))
        self.assertEqual((a["pipeline"], a["model"]), ("patch review (no CI run)", "m1"))
        self.assertIn("b == 0", a["answer"])
        self.assertIn("no tests or CI were run", a["limitations"][0])
        self.assertEqual(schema.check("CODE_PATCH_VERIFY_GENERAL", a), [])
        self.assertIn("divide", fake.calls[0][1])
        c, _ = self.chat(['{"passed": false, "reason": "It still divides by zero."}'])
        a = cicheck.review_answer(self.DIFF, c).to_dict("s", "1")
        self.assertEqual((a["conclusion"], a["passed"], a["label"]), ("failure", False, "review-fail"))

    def test_unreadable_reply_falls_back_to_the_next_model(self):
        from providers.services import cicheck
        c, fake = self.chat(["I think it is fine", '{"passed": "yes"}', '{"passed": true, "reason": "ok"}'])
        a = cicheck.review_answer(self.DIFF, c).to_dict("s", "1")
        self.assertEqual([m for m, _ in fake.calls], ["m1", "m2"])        # two models, no third call
        self.assertIsNone(a["passed"])
        self.assertIn("did not answer", a["reason"])

    def test_no_key_abstains_without_a_call(self):
        from providers.services import cicheck
        c, fake = self.chat(['{"passed": true}'], key="")
        a = cicheck.review_answer(self.DIFF, c).to_dict("s", "1")
        self.assertEqual((a["passed"], a["verified"], fake.calls), (None, False, []))
        self.assertIn("No review model is configured", a["reason"])

    def test_a_ci_reference_still_wins_over_review(self):
        from providers.services import cicheck
        called = []
        orig = cicheck.review_answer
        cicheck.review_answer = lambda *a, **k: called.append(1)
        try:
            s, a = CI.handle("/patch", json.dumps({"patch": f"o/r@{SHA}\n" + self.DIFF}).encode(),
                             FakeFetcher(gh_routes([("test", "completed", "success", 1)])))
        finally:
            cicheck.review_answer = orig
        self.assertEqual((s, a["passed"], called), (200, True, []))


class StandaloneServer(unittest.TestCase):
    def test_routes_match_vercel(self):
        import threading
        import urllib.error
        import urllib.request
        from http.server import ThreadingHTTPServer
        from providers import serve
        r = nvd_routes("CVE-2024-0001")
        serve.FETCHER = FakeFetcher(r)
        serve.Handler.limiter = serve.RateLimiter(3)
        srv = ThreadingHTTPServer(("127.0.0.1", 0), serve.Handler)
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        base = f"http://127.0.0.1:{srv.server_port}"
        try:
            with urllib.request.urlopen(base + "/healthz") as h:
                self.assertEqual(json.loads(h.read()), {"ok": True})
            self.assertIn("cve-facts-nvd", json.loads(urllib.request.urlopen(base + "/p").read())["miners"])
            post = lambda path: urllib.request.urlopen(urllib.request.Request(
                base + path, data=b'{"cve_id": "CVE-2024-0001"}', headers={"Content-Type": "application/json"}))
            self.assertEqual(json.loads(post("/p/cve-facts-nvd/triage").read())["cvss_base_score"], 9.8)
            with self.assertRaises(urllib.error.HTTPError) as e:
                post("/p/nope/triage")
            self.assertEqual(e.exception.code, 404)
            got = json.loads(urllib.request.urlopen(base + "/p/cve-facts-nvd/triage?cve_id=CVE-2024-0001").read())
            self.assertEqual(got["cvss_base_score"], 9.8)  # GET with query params: 3rd call, allowed
            with self.assertRaises(urllib.error.HTTPError) as e:  # 4th: over the limit of 3
                post("/p/cve-facts-nvd/triage")
            self.assertEqual(e.exception.code, 429)
        finally:
            srv.shutdown()


class Yaml(unittest.TestCase):
    def test_committed_yaml_matches_the_code(self):
        """miner/<slug>.yaml is what gets registered; it must be exactly what the code generates."""
        for slug, svc in REGISTRY.items():
            if not svc.registered():  # served for direct use only (proposed intents): nothing to register
                continue
            committed = ROOT / "miner" / f"{slug}.yaml"
            self.assertTrue(committed.exists(), f"run: python -m providers.kit.yamlgen {slug} --out {committed}")
            text = committed.read_text()
            url = next(l for l in text.splitlines() if l.startswith("base_url:")).split('"')[1]
            self.assertEqual(text, yamlgen.render(svc, url), f"regenerate miner/{slug}.yaml")

    def test_top_level_required_only_when_every_endpoint_needs_it(self):
        self.assertEqual(yamlgen.build(CVE, "https://x")["input_schema"]["required"], ["cve_id"])
        self.assertNotIn("required", yamlgen.build(DNS, "https://x")["input_schema"])

    def test_generated_yaml_is_stable_and_complete(self):
        t1 = yamlgen.render(CVE, "https://adversarialeval.vercel.app")
        self.assertEqual(t1, yamlgen.render(CVE, "https://adversarialeval.vercel.app/"))
        doc = yamlgen.build(CVE, "https://adversarialeval.vercel.app")
        # /cvss is served but not registered (CVE.register), so the YAML names triage only
        self.assertEqual(doc["semantics"]["supported_intents"], ["VULNERABILITY_TRIAGE_GENERAL"])
        self.assertEqual([e["path"] for e in doc["endpoints"]], ["/triage"])
        self.assertEqual(list(doc["intent_mapping"]), ["VULNERABILITY_TRIAGE_GENERAL"])
        for e in doc["endpoints"]:
            self.assertTrue(e["description"] and e["intents"] and e["params"]["body"]["required"])
        # every scored field of every intent is mapped
        for e in CVE.registered():
            for f in schema.scored_fields(e.intent):
                self.assertIn(f, doc["intent_mapping"][e.intent]["output"])
        try:
            import yaml  # optional: proves the emitter writes valid YAML
        except ImportError:
            return
        self.assertEqual(yaml.safe_load(t1), doc)


if __name__ == "__main__":
    unittest.main(verbosity=1)


class NoRedirect(unittest.TestCase):
    """A fetcher built with follow_redirects=False returns the 3xx instead of following it."""

    def test_redirect_is_returned_not_followed(self):
        import http.server
        import threading
        from providers.kit.http import HttpFetcher
        hits = []

        class H(http.server.BaseHTTPRequestHandler):
            def do_GET(self):
                hits.append(self.path)
                if self.path == "/crl":
                    self.send_response(302)
                    self.send_header("Location", "/internal")
                    self.end_headers()
                else:
                    self.send_response(200)
                    self.end_headers()
                    self.wfile.write(b"ok")

            def log_message(self, *a):
                pass

        import os
        from unittest import mock
        srv = http.server.HTTPServer(("127.0.0.1", 0), H)
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        with mock.patch.dict(os.environ, {"no_proxy": "127.0.0.1", "NO_PROXY": "127.0.0.1"}):
            self._run(srv, hits, HttpFetcher)

    def _run(self, srv, hits, HttpFetcher):
        try:
            url = f"http://127.0.0.1:{srv.server_port}/crl"
            r = HttpFetcher(follow_redirects=False, retries=0).get(url, ttl=0)
            self.assertEqual((r.status, hits), (302, ["/crl"]))
            r = HttpFetcher(retries=0).get(url, ttl=0)
            self.assertEqual((r.status, hits[-1]), (200, "/internal"))
        finally:
            srv.shutdown()


class Pacing(unittest.TestCase):
    def test_requests_to_a_limited_host_are_spaced(self):
        from providers.kit.http import Pacer
        p = Pacer()
        p.limit("sec.gov", 20.0)                   # 50 ms apart
        import time
        t0 = time.monotonic()
        waits = [p.wait("https://efts.sec.gov/LATEST/search-index?q=x") for _ in range(4)]
        self.assertEqual(waits[0], 0.0)
        self.assertGreater(time.monotonic() - t0, 0.14)   # 4 requests take at least 3 slots
        self.assertEqual(p.wait("https://example.com/"), 0.0)
        self.assertEqual(p.wait("https://notsec.gov/"), 0.0)   # suffix match is by whole label

    def test_filings_registers_the_sec_limit(self):
        from providers.kit.http import PACER
        from providers.services import filings  # noqa: F401
        self.assertAlmostEqual(PACER.rules["sec.gov"], 1 / 8.0)


class RequestDeadline(unittest.TestCase):
    def test_calls_after_the_budget_fail_fast_and_share_it(self):
        import time
        from providers.kit.http import Deadline, HttpFetcher, SourceError, unbounded

        class Slow:
            calls = 0

            def get(self, url, **kw):
                Slow.calls += 1
                time.sleep(0.4)
                return None

        inner = Slow()
        d = Deadline(inner, 1.2)
        d.get("u1")
        with self.assertRaises(SourceError):
            d.get("u2")                       # 0.8 s left: the 0.5 s margin is not crossed yet
            d.get("u3")
            d.get("u4")
        self.assertLessEqual(Slow.calls, 3)
        self.assertIs(unbounded(d), inner)
        h = HttpFetcher()
        kw = {}
        h.get = lambda url, **k: kw.update(k)
        Deadline(h, 5).get("x")
        self.assertIn("until", kw)            # a real fetcher shortens its own timeouts to the deadline
