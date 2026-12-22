"""infra-footprint: providers come only from records, shared means 2+ domains, nothing is guessed."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import json
import unittest

from providers.kit.http import Response, SourceError
from providers.services import REGISTRY
from providers.services.dnstls import RESOLVERS, TYPES

SVC = REGISTRY["infra-footprint"]


def zone(records: dict[tuple[str, str], list[str]], *, google_extra=None) -> dict:
    """DoH routes for both resolvers. TXT data is quoted, as both resolvers send it."""
    routes = {}
    for (name, rtype), recs in records.items():
        for label, tmpl in RESOLVERS:
            data = list(recs) + (list((google_extra or {}).get((name, rtype), [])) if "Google" in label else [])
            ans = [{"name": name, "type": TYPES[rtype], "data": f'"{d}"' if rtype == "TXT" else d} for d in data]
            routes[tmpl.format(name=name, type=rtype)] = (200, {"Status": 0, "Answer": ans})
    return routes


class Fake:
    def __init__(self, routes, fail=()):
        self.routes, self.fail, self.asked = routes, fail, []

    def get(self, url, *, headers=None, ttl=None, max_bytes=None):
        self.asked.append(url)
        if any(x in url for x in self.fail):
            raise SourceError("simulated outage")
        status, body = self.routes.get(url, (200, {"Status": 3}))  # unknown names are NXDOMAIN
        return Response(status, json.dumps(body).encode(), url)


SHOP = {
    ("shop.example", "NS"): ["ns-1.awsdns-01.org.", "ns-2.awsdns-02.com."],
    ("shop.example", "MX"): ["10 shop-example.mail.protection.outlook.com."],
    ("shop.example", "TXT"): ["v=spf1 include:spf.protection.outlook.com include:_spf.salesforce.com include:spf.shop.example -all",
                              "atlassian-domain-verification=abc", "unknown-token-123"],
    ("spf.shop.example", "TXT"): ["v=spf1 include:sendgrid.net -all"],
    ("_dmarc.shop.example", "TXT"): ["v=DMARC1; p=reject; rua=mailto:x@emaildefense.proofpoint.com,mailto:me@shop.example"],
    ("www.shop.example", "CNAME"): ["d123.cloudfront.net."],
    ("www.shop.example", "A"): ["d123.cloudfront.net.", "3.170.3.126"],
    ("126.3.170.3.origin.asn.cymru.com", "TXT"): ["16509 | 3.170.0.0/16 | US | arin | 2024-01-01"],
    ("AS16509.asn.cymru.com", "TXT"): ["16509 | US | arin | 2005-09-29 | AMAZON-02 - Amazon.com, Inc., US"],
}
BANK = {
    ("bank.example", "NS"): ["a1-1.akam.net."],
    ("bank.example", "MX"): ["10 bank-example.mail.protection.outlook.com."],
    ("bank.example", "TXT"): ["v=spf1 include:spf.protection.outlook.com -all", "atlassian-domain-verification=zzz"],
    ("www.bank.example", "CNAME"): ["www.bank.example.edgekey.net."],
}


class Footprint(unittest.TestCase):
    def ask(self, ep, body, records, **kw):
        status, out = SVC.handle(ep, body, Fake(zone(records, **kw)))
        self.assertEqual(status, 200)
        return out

    def test_every_provider_is_tied_to_its_record(self):
        out = self.ask("/footprint", {"domain": "https://www.shop.example/path"}, SHOP)
        got = {(p["layer"], p["provider"]): p["record"] for p in out["providers"]}
        self.assertEqual(out["domain"], "shop.example")
        self.assertIn(("dns-hosting", "AWS Route 53"), got)
        self.assertIn(("email-inbound", "Microsoft 365 (Exchange Online)"), got)
        self.assertIn(("email-sending", "Salesforce"), got)
        self.assertEqual(got[("email-sending", "Twilio SendGrid")], "SPF include:sendgrid.net")  # own include followed
        self.assertIn(("dmarc-reporting", "Proofpoint"), got)
        self.assertEqual(got[("web-edge", "AWS CloudFront")], "www CNAME d123.cloudfront.net")
        self.assertIn(("network", "AS16509 AMAZON-02 - Amazon.com, Inc., US"), got)
        self.assertIn(("saas-verified", "Atlassian"), got)
        self.assertTrue(out["verified"])
        self.assertEqual(out["confidence"], 1.0)
        self.assertEqual(out["provider_count"], len({p["provider"] for p in out["providers"]}))
        self.assertTrue(any("not evidence of a shared incident" in x for x in out["limitations"]))

    def test_unknown_records_are_listed_not_guessed(self):
        recs = dict(SHOP)
        recs[("shop.example", "MX")] = ["10 mx.unknownmailhost.example."]
        out = self.ask("/footprint", {"domain": "shop.example"}, recs)
        self.assertNotIn("email-inbound", {p["layer"] for p in out["providers"]})
        self.assertIn({"layer": "email-inbound", "record": "MX 10 mx.unknownmailhost.example"}, out["unattributed"])

    def test_email_address_and_suffix_lookalikes(self):
        recs = dict(SHOP)
        recs[("shop.example", "NS")] = ["ns1.notakam.net."]  # must not match akam.net
        out = self.ask("/footprint", {"email": "ops@shop.example"}, recs)
        self.assertEqual(out["domain"], "shop.example")
        self.assertNotIn("dns-hosting", {p["layer"] for p in out["providers"]})

    def test_resolver_disagreement_lowers_confidence(self):
        out = self.ask("/footprint", {"domain": "shop.example"}, SHOP,
                       google_extra={("shop.example", "MX"): ["20 aspmx.l.google.com."]})
        self.assertEqual(out["confidence"], 0.8)
        self.assertIn("Google Workspace", [p["provider"] for p in out["providers"]])
        self.assertTrue(any("different records" in x for x in out["limitations"]))

    def test_no_resolver_means_no_answer(self):
        status, out = SVC.handle("/footprint", {"domain": "shop.example"},
                                 Fake(zone(SHOP), fail=("cloudflare-dns.com", "dns.google")))
        self.assertFalse(out["verified"])
        self.assertIsNone(out["provider_count"])

    def test_nonexistent_domain(self):
        out = self.ask("/footprint", {"domain": "nothing.example"}, {})
        self.assertEqual(out["provider_count"], 0)
        self.assertEqual(out["label"], "no-domain")

    def test_shared_needs_two_domains_and_lists_records(self):
        out = self.ask("/shared", {"domains": ["shop.example", "www.bank.example"]}, {**SHOP, **BANK})
        shared = {(s["layer"], s["provider"]): s for s in out["shared"]}
        self.assertIn(("email-inbound", "Microsoft 365 (Exchange Online)"), shared)
        self.assertIn(("saas-verified", "Atlassian"), shared)
        self.assertNotIn(("dns-hosting", "AWS Route 53"), shared)  # only shop uses it
        ms = shared[("email-inbound", "Microsoft 365 (Exchange Online)")]
        self.assertEqual(ms["domains"], ["shop.example", "bank.example"])
        self.assertIn("not evidence of a shared incident", out["answer"])
        self.assertEqual(out["shared_count"], len(out["shared"]))

    def test_bad_requests(self):
        for ep, body in (("/footprint", {}), ("/footprint", {"domain": "8.8.8.8"}),
                         ("/shared", {"domains": ["a.example"]}),
                         ("/shared", {"domains": [f"d{i}.example" for i in range(7)]})):
            status, _ = SVC.handle(ep, body, Fake({}))
            self.assertEqual(status, 400, (ep, body))

    def test_text_list_of_domains(self):
        out = self.ask("/shared", {"domains": "shop.example, bank.example"}, {**SHOP, **BANK})
        self.assertEqual(out["domains"], ["shop.example", "bank.example"])


if __name__ == "__main__":
    unittest.main()
