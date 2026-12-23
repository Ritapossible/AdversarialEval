"""sec-cyber-filings: counts come from EDGAR rows, cyber mode counts only incident disclosures."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import datetime as dt
import json
import unittest
import urllib.parse

from providers.kit.http import Response, SourceError
from providers.services import REGISTRY
from providers.services import filings as F

SVC = REGISTRY["sec-cyber-filings"]
TICKERS = {"0": {"cik_str": 320193, "ticker": "AAPL", "title": "Apple Inc."},
           "1": {"cik_str": 731766, "ticker": "UNH", "title": "UNITEDHEALTH GROUP INC"},
           "2": {"cik_str": 1318605, "ticker": "TSLA", "title": "Tesla, Inc."},
           "3": {"cik_str": 1650372, "ticker": "TEAM", "title": "Atlassian Corp"}}


def sub(rows):
    keys = ("accessionNumber", "filingDate", "acceptanceDateTime", "form", "items", "primaryDocument", "primaryDocDescription")
    return {"cik": "731766", "name": "UNITEDHEALTH GROUP INC",
            "filings": {"recent": {k: [r.get(k, "") for r in rows] for k in keys}, "files": []}}


UNH_ROWS = [
    {"accessionNumber": "0000731766-24-000090", "filingDate": "2024-10-22", "form": "8-K", "items": "7.01,8.01",
     "primaryDocument": "unh-8k.htm", "primaryDocDescription": "8-K"},
    {"accessionNumber": "0000731766-24-000050", "filingDate": "2024-02-22", "form": "8-K", "items": "1.05",
     "primaryDocument": "unh-cyber.htm", "primaryDocDescription": "8-K"},
    {"accessionNumber": "0000731766-24-000040", "filingDate": "2024-02-15", "form": "10-K", "items": "",
     "primaryDocument": "unh-10k.htm", "primaryDocDescription": "10-K"},
    {"accessionNumber": "0000731766-24-000041", "filingDate": "2024-04-30", "form": "10-K/A", "items": "",
     "primaryDocument": "unh-10ka.htm", "primaryDocDescription": "10-K/A"},
    {"accessionNumber": "0000731766-23-000010", "filingDate": "2023-11-01", "form": "8-K", "items": "2.02",
     "primaryDocument": "old.htm", "primaryDocDescription": "8-K"},
]


def fts_body(hits, total=None):
    return {"hits": {"total": {"value": len(hits) if total is None else total},
                     "hits": [{"_id": h.pop("_id"), "_source": h} for h in hits]}}


class Fake:
    offline_ok = True  # tests run without SEC_CONTACT

    def __init__(self, routes, fail=()):
        self.routes, self.fail, self.asked = routes, fail, []

    def get(self, url, *, headers=None, ttl=None, max_bytes=None):
        self.asked.append((url, headers))
        if any(x in url for x in self.fail):
            raise SourceError("simulated outage")
        for prefix, (status, body) in self.routes.items():
            if url.startswith(prefix):
                return Response(status, json.dumps(body).encode(), url)
        return Response(404, b"{}", url)


def routes(fts=None, fr=None):
    r = {F.TICKERS: (200, TICKERS), F.SUBMISSIONS.format(cik=731766): (200, sub(UNH_ROWS)),
         F.SUBMISSIONS.format(cik=320193): (200, sub([]))}
    r["https://efts.sec.gov/"] = (200, fts if fts is not None else fts_body([]))
    r["https://www.federalregister.gov/"] = (200, fr or {"count": 0, "results": []})
    return r


class Filings(unittest.TestCase):
    def ask(self, body, **kw):
        fake = Fake(routes(**kw))
        status, out = SVC.handle("/filings", body, fake)
        self.assertEqual(status, 200)
        return out, fake

    def test_company_filings_in_a_calendar_year(self):
        out, fake = self.ask({"entity": "UnitedHealth Group", "period": "2024"})
        self.assertEqual(out["filing_count"], 4)
        self.assertEqual(len(out["urls"]), 4)
        self.assertTrue(out["urls"][0].startswith("https://www.sec.gov/Archives/edgar/data/731766/000073176624000090/"))
        self.assertTrue(out["verified"])
        self.assertIn("CIK 731766", out["reason"])
        self.assertTrue(all(h["User-Agent"].startswith("AdversarialEval") for u, h in fake.asked if "sec.gov" in u and h))

    def test_form_word_narrows_and_includes_amendments(self):
        out, _ = self.ask({"entity": "UNH 10-K", "period": "2024"})
        self.assertEqual(out["filing_count"], 2)
        out, _ = self.ask({"entity": "UnitedHealth 8-K", "period": "Q1 2024"})
        self.assertEqual(out["filing_count"], 1)

    def test_cyber_mode_counts_item_105_and_text_mentions_once(self):
        hits = [{"_id": "0000731766-24-000050:unh-cyber.htm", "adsh": "0000731766-24-000050", "form": "8-K",
                 "file_date": "2024-02-22", "items": ["1.05"], "ciks": ["0000731766"]},
                {"_id": "0000731766-24-000090:unh-8k.htm", "adsh": "0000731766-24-000090", "form": "8-K",
                 "file_date": "2024-10-22", "items": ["7.01", "8.01"], "ciks": ["0000731766"]}]
        out, fake = self.ask({"entity": "UnitedHealth cybersecurity incident", "period": "2024"}, fts=fts_body(hits))
        self.assertEqual(out["filing_count"], 2)  # 1.05 once, plus the 8.01 text mention; the 10-K is not counted
        self.assertIn("Item 1.05", out["filings"][1])
        self.assertIn("cyber-incident wording", out["filings"][0])
        q = urllib.parse.parse_qs(urllib.parse.urlsplit(next(u for u, _ in fake.asked if "efts" in u)).query)
        self.assertEqual(q["ciks"], ["0000731766"])
        forms = {urllib.parse.parse_qs(urllib.parse.urlsplit(u).query)["forms"][0] for u, _ in fake.asked if "efts" in u}
        self.assertEqual(forms, {"8-K", "8-K/A", "6-K"})  # one form per query: EDGAR ignores comma lists
        self.assertEqual((q["startdt"], q["enddt"]), (["2024-01-01"], ["2024-12-31"]))
        self.assertTrue(any("Item 1C" in x for x in out["limitations"]))

    def test_earnings_boilerplate_is_not_an_incident(self):
        hits = [{"_id": "0000731766-24-000070:er.htm", "adsh": "0000731766-24-000070", "form": "8-K",
                 "file_date": "2024-07-16", "items": ["2.02", "7.01", "9.01"], "ciks": ["0000731766"]}]
        out, _ = self.ask({"entity": "UnitedHealth ransomware", "period": "2024"}, fts=fts_body(hits))
        self.assertEqual(out["filing_count"], 1)  # only the Item 1.05 filing
        self.assertIn("1 left out", out["evidence"][1]["detail"])

    def test_cyber_mode_survives_a_search_outage(self):
        fake = Fake(routes(), fail=("efts.sec.gov",))
        _, out = SVC.handle("/filings", {"entity": "UnitedHealth data breach", "period": "2024"}, fake)
        self.assertEqual(out["filing_count"], 1)
        self.assertEqual(out["confidence"], 0.8)

    def test_market_wide_cyber_counts_only_item_105(self):
        hits = [{"_id": "a-1:x.htm", "adsh": "a-1", "form": "8-K", "file_date": "2024-05-01", "items": ["1.05"],
                 "ciks": ["1"], "display_names": ["Acme Corp (ACME) (CIK 0000000001)"]},
                {"_id": "b-1:y.htm", "adsh": "b-1", "form": "8-K", "file_date": "2024-06-01", "items": ["8.01"],
                 "ciks": ["2"], "display_names": ["Beta"]}]
        out, _ = self.ask({"entity": "material cybersecurity incidents", "period": "2024"}, fts=fts_body(hits))
        self.assertEqual(out["filing_count"], 1)
        self.assertIn("Acme Corp", out["filings"][0])

    def test_non_sec_company_abstains(self):
        out, _ = self.ask({"entity": "Woolworths Group Ltd", "period": "last 12 months"})
        self.assertFalse(out["verified"])
        self.assertIsNone(out["filing_count"])
        self.assertIn("ASX", out["reason"])

    def test_concern_goes_to_federal_register(self):
        fr = {"count": 31, "results": [{"title": "Drug recall notice", "html_url": "https://www.federalregister.gov/d/1",
                                        "publication_date": "2024-03-01", "type": "Notice"}]}
        out, fake = self.ask({"entity": "drug recalls", "period": "2024"}, fr=fr)
        self.assertEqual(out["filing_count"], 31)
        self.assertEqual(out["label"], "federal-register")
        self.assertTrue(any("Federal Register" in x for x in out["limitations"]))

    def test_unknown_period_falls_back_and_says_so(self):
        out, _ = self.ask({"entity": "AAPL", "period": "whenever"})
        self.assertEqual(out["filing_count"], 0)
        self.assertTrue(any("not understood" in x for x in out["limitations"]))

    def test_without_a_contact_it_abstains(self):
        class Live(Fake):
            offline_ok = False
        _, out = SVC.handle("/filings", {"entity": "Apple", "period": "2024"}, Live(routes()))
        self.assertFalse(out["verified"])
        self.assertIn("SEC_CONTACT", out["reason"])

    def test_missing_entity_is_400(self):
        status, _ = SVC.handle("/filings", {"period": "2024"}, Fake(routes()))
        self.assertEqual(status, 400)

    def test_periods(self):
        T = dt.date(2026, 12, 21)
        self.assertEqual(F.parse_period("last 12 months", T)[:2], (dt.date(2025, 12, 21), T))
        self.assertEqual(F.parse_period("Q1 2025", T)[:2], (dt.date(2025, 1, 1), dt.date(2025, 3, 31)))
        self.assertEqual(F.parse_period("2023-2024", T)[:2], (dt.date(2023, 1, 1), dt.date(2024, 12, 31)))
        self.assertEqual(F.parse_period("since 2024-06-01", T)[:2], (dt.date(2024, 6, 1), T))
        self.assertFalse(F.parse_period("soonish", T)[3])

    def test_company_lookup(self):
        c = F.Companies(TICKERS)
        self.assertEqual(c.find("Apple")[0], 320193)
        self.assertEqual(c.find("TSLA")[0], 1318605)
        self.assertEqual(c.find("Tesla TSLA")[0], 1318605)
        self.assertEqual(c.find("Atlassian")[0], 1650372)
        self.assertEqual(c.find("0000731766")[0], 731766)
        self.assertIsNone(c.find("Woolworths"))



class PlainAnswer(unittest.TestCase):
    def test_breakdown_insider_split_and_plain_titles(self):
        rows = [{"accessionNumber": "0001-26-000001", "filingDate": "2026-12-07", "form": "8-K", "items": "8.01,9.01", "primaryDocument": "a.htm", "primaryDocDescription": "8-K"},
                {"accessionNumber": "0001-26-000002", "filingDate": "2026-12-05", "form": "4", "items": "", "primaryDocument": "b.xml", "primaryDocDescription": "OWNERSHIP DOCUMENT"},
                {"accessionNumber": "0001-26-000003", "filingDate": "2026-11-01", "form": "10-Q", "items": "", "primaryDocument": "c.htm", "primaryDocDescription": "10-Q"},
                {"accessionNumber": "0001-26-000004", "filingDate": "2026-10-01", "form": "4", "items": "", "primaryDocument": "d.xml", "primaryDocDescription": "OWNERSHIP DOCUMENT"}]
        r = routes()
        r["https://data.sec.gov/submissions/CIK0000320193.json"] = (200, sub(rows))
        _, out = SVC.handle("/filings", {"entity": "Apple", "period": "2026"}, Fake(r))
        self.assertEqual(out["filing_count"], 4)
        self.assertIn(": 4 2, 10-Q 1, 8-K 1; 2 excluding insider ownership forms 3/4/5 and 144.", out["answer"])
        self.assertIn("Newest company filings: 8-K: Current report (other events; financial statements and exhibits), filed 2026-12-07", out["answer"])
        self.assertEqual(out["filings"][:3], ["8-K: Current report (other events; financial statements and exhibits), filed 2026-12-07",
                                              "10-Q: Quarterly report, filed 2026-11-01", "4: Insider ownership change, filed 2026-12-05"])

if __name__ == "__main__":
    unittest.main()
