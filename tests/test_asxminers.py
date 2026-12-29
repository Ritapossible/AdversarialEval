#!/usr/bin/env python3
"""Offline tests for the ASX announcements and ASX company facts Miners: no network."""
import datetime as dt
import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tests"))
from providers.services import REGISTRY  # noqa: E402
from providers.services import asxdata as A  # noqa: E402
from test_providers import FakeFetcher  # noqa: E402

ANN = REGISTRY["asx-announcements"]
FACTS = REGISTRY["asx-company-facts"]
YEAR = dt.datetime.now(dt.timezone.utc).year

DIRECTORY = (b'"ASX code","Company name","GICs industry group","Listing date","Market Cap"\n'
             b'"BHP","BHP GROUP LIMITED","Materials","13/08/1885",292594697696\n'
             b'"CBA","COMMONWEALTH BANK OF AUSTRALIA.","Banks","12/09/1991",265650000000\n'
             b'"ASX","ASX LIMITED","Financial Services","01/10/1998",12000000000\n'
             b'"NWS","NEWS CORPORATION..","Media & Entertainment","01/01/2013",1000000\n'
             b'"SEK","SEEK LIMITED","Media & Entertainment","01/01/2005",9000000000\n')


def row(date, time, headline, sensitive=False, ids="03174616"):
    mark = ('<img src="/asx/v2/markets/image/icon-price-sensitive.svg" height="12.5" width="6" '
            'class="pricesens" alt="asterix" title="price sensitive">') if sensitive else "&nbsp;"
    return (f'<tr>\n<td>\n{date}<br>\n<span class="dates-time">{time}</span>\n</td>\n'
            f'<td class="pricesens" style="vertical-align: middle">\n{mark}\n</td>\n<td>\n'
            f'<a style="text-decoration: none;" target="_blank" '
            f'href="/asx/v2/statistics/displayAnnouncement.do?display=pdf&amp;idsId={ids}">\n'
            f'{headline}<br>\n<img src="/asx/v2/markets/image/pdf_icon.png"> <span class="page">4 pages</span>\n</a>\n</td>\n</tr>\n')


def page(*rows):
    return ('<html><table><thead><tr><th>Date</th><th>Price sens.</th><th>Headline</th></tr></thead><tbody>'
            + "".join(rows) + "</tbody></table></html>").encode()


def ann_routes(code="BHP", rows_this=(), rows_last=()):
    return {A.DIRECTORY: (200, DIRECTORY),
            A.ANN_PAGE.format(code=code, year=YEAR): (200, page(*rows_this)),
            A.ANN_PAGE.format(code=code, year=YEAR - 1): (200, page(*rows_last)),
            A.ANN_PAGE.format(code=code, year=YEAR - 2): (200, page())}


def d(days_ago):
    x = dt.datetime.now(dt.timezone.utc).date() - dt.timedelta(days=days_ago)
    return x.strftime("%d/%m/%Y"), x


ECB = (b'<?xml version="1.0" encoding="UTF-8"?><gesmes:Envelope xmlns:gesmes="http://www.gesmes.org/xml/2002-08-01" '
       b'xmlns="http://www.ecb.int/vocabulary/2002-08-01/eurofxref"><Cube><Cube time="2026-12-22">'
       b'<Cube currency="USD" rate="1.1000"/><Cube currency="AUD" rate="1.6000"/></Cube></Cube></gesmes:Envelope>')


def facts_routes(code="BHP", head=None, ks=None, ecb=True):
    r = {A.DIRECTORY: (200, DIRECTORY),
         A.COMPANY.format(code=code, part="header"): (200, {"data": head if head is not None else {
             "displayName": "BHP GROUP LIMITED", "priceLast": 50.0, "marketCap": 200_000_000_000, "volume": 1_000_000,
             "sector": "Materials"}}),
         A.COMPANY.format(code=code, part="key-statistics"): (200, {"data": ks if ks is not None else {
             "priceEarningsRatio": 19.3273, "earningsPerShare": 2.97766, "yieldAnnual": 4.2023, "dividend": 1.3799,
             "dividendCurrency": "USD", "frankingPercent": 100, "dateExDate": "2026-09-03", "datePayDate": "2026-09-23",
             "priceFiftyTwoWeekLow": 44.7, "priceFiftyTwoWeekHigh": 68.77, "numOfShares": 5084182410,
             "isin": "AU000000BHP4", "currency": "USD"}})}
    if ecb:
        r[A.ECB_DAILY] = (200, ECB)
    return r


def ask(svc, path, body, routes, fail=frozenset()):
    return svc.handle(path, json.dumps(body).encode(), FakeFetcher(routes, fail))


class Resolve(unittest.TestCase):
    def test_names_codes_and_ordinary_words(self):
        f = FakeFetcher({A.DIRECTORY: (200, DIRECTORY)})
        want = {"BHP": "BHP", "ASX:CBA": "CBA", "CBA.AX": "CBA", "Commonwealth Bank dividend": "CBA",
                "What is BHP's P/E ratio?": "BHP", "SEEK results": "SEK", "ASX Limited results": "ASX"}
        for text, code in want.items():
            c, _ = A.resolve(text, f)
            self.assertEqual(c.code if c else None, code, text)
        # ordinary words and the exchange's own name are not companies
        for text in ("Any news on how far prices fell?", "NAB ASX announcements", "Apple P/E", "seek dividends"):
            c, _ = A.resolve(text, f)
            self.assertIsNone(c, text)

    def test_trailing_dots_trimmed(self):
        self.assertEqual(A.directory(FakeFetcher({A.DIRECTORY: (200, DIRECTORY)}))["CBA"].name, "COMMONWEALTH BANK OF AUSTRALIA")


class Announcements(unittest.TestCase):
    def setUp(self):
        (s1, self.d1), (s2, _), (s3, _) = d(3), d(40), d(500)
        self.this = [row(s1, "1:27 pm", "Quarterly Activities Report", True, "1"),
                     row(s2, "9:00 am", "Dividend/Distribution - BHP", False, "2")]
        self.last = [row(s3, "8:00 am", "Annual Report 2025", True, "3")]

    def test_counts_period_and_links(self):
        st, out = ask(ANN, "/announcements", {"entity": "BHP", "period": "last 12 months"}, ann_routes(rows_this=self.this))
        self.assertEqual(st, 200)
        self.assertTrue(out["verified"])
        self.assertEqual(out["filing_count"], 2)
        self.assertEqual(out["filings"][0], f"{self.d1} Quarterly Activities Report (price-sensitive)")
        self.assertEqual(out["urls"][0], "https://www.asx.com.au/asx/v2/statistics/displayAnnouncement.do?display=pdf&idsId=1")
        self.assertIn("1 of them marked price-sensitive", out["answer"])
        self.assertEqual(out["asx_code"], "BHP")

    def test_price_sensitive_and_topic_filters(self):
        r = ann_routes(rows_this=self.this)
        _, out = ask(ANN, "/announcements", {"entity": "BHP price sensitive", "period": "last 12 months"}, r)
        self.assertEqual(out["filing_count"], 1)
        _, out = ask(ANN, "/announcements", {"entity": "BHP dividends", "period": "last 12 months"}, r)
        self.assertEqual(out["filing_count"], 1)
        self.assertIn("Dividend", out["filings"][0])

    def test_period_in_question_and_two_years(self):
        r = ann_routes(rows_this=self.this, rows_last=self.last)
        _, out = ask(ANN, "/announcements", {"question": "Has BHP announced anything in the last week?"}, r)
        self.assertEqual(out["filing_count"], 1)
        _, out = ask(ANN, "/announcements", {"entity": "BHP", "period": "last 2 years"}, r)
        self.assertEqual(out["filing_count"], 3)

    def test_not_listed_is_null(self):
        _, out = ask(ANN, "/announcements", {"entity": "Tesla", "period": "last month"}, {A.DIRECTORY: (200, DIRECTORY)})
        self.assertFalse(out["verified"])
        self.assertIsNone(out["filing_count"])

    def test_not_listed_us_company_counted_from_sec(self):
        # A US company asked of the filings intent is answered from SEC EDGAR (as sec-cyber-filings does), and says so.
        from unittest import mock
        from providers.kit.answer import Answer
        from providers.services import filings as SEC
        sec = Answer(fields={"entity": "Tesla", "filing_count": 69, "filings": [], "urls": []}, verified=True,
                     label="sec-filings", answer="Tesla, Inc. made 69 filing(s) with the SEC.", reason="EDGAR",
                     evidence=[], limitations=[])
        with mock.patch.object(SEC, "handle", return_value=sec):
            _, out = ask(ANN, "/announcements", {"entity": "Tesla"}, {A.DIRECTORY: (200, DIRECTORY)})
        self.assertTrue(out["verified"])
        self.assertEqual(out["filing_count"], 69)
        self.assertIn("not ASX-listed", " ".join(out["limitations"]))

    def test_outage_is_unverified_not_zero(self):
        _, out = ask(ANN, "/announcements", {"entity": "BHP", "period": "2026"}, ann_routes(), fail={"announcements.do"})
        self.assertFalse(out["verified"])
        self.assertIsNone(out["filing_count"])

    def test_missing_entity_is_400(self):
        st, _ = ask(ANN, "/announcements", {"period": "2026"}, {})
        self.assertEqual(st, 400)


class Facts(unittest.TestCase):
    def test_usd_conversion_and_metrics(self):
        st, out = ask(FACTS, "/facts", {"asset": "BHP"}, facts_routes())
        self.assertEqual(st, 200)
        self.assertTrue(out["verified"])
        rate = 1.1 / 1.6
        self.assertEqual(out["market_cap_usd"], round(200_000_000_000 * rate))
        self.assertEqual(out["volume_24h_usd"], round(1_000_000 * 50.0 * rate))
        self.assertTrue(out["metrics"].startswith("P/E 19.33"))
        self.assertIn("1 AUD = 0.6875 USD", out["metrics"])
        self.assertIn("100% franked", out["metrics"])

    def test_asked_metric_first(self):
        _, out = ask(FACTS, "/facts", {"question": "What is BHP's dividend yield and 52-week range?"}, facts_routes())
        self.assertTrue(out["metrics"].startswith("dividend yield 4.20%"))
        self.assertIn("52-week range 44.70 to 68.77 AUD", out["answer"])

    def test_no_fx_keeps_aud_and_drops_usd(self):
        _, out = ask(FACTS, "/facts", {"asset": "BHP"}, facts_routes(ecb=False))
        self.assertIsNone(out["market_cap_usd"])
        self.assertFalse(out["verified"])
        self.assertIn("market cap 200.00 billion AUD", out["metrics"])

    def test_not_listed_and_no_quote(self):
        _, out = ask(FACTS, "/facts", {"asset": "bitcoin"}, facts_routes())
        self.assertFalse(out["verified"])
        self.assertIsNone(out["market_cap_usd"])
        r = facts_routes()
        r[A.COMPANY.format(code="BHP", part="header")] = (404, {})
        _, out = ask(FACTS, "/facts", {"asset": "BHP"}, r)
        self.assertFalse(out["verified"])

    def test_crypto_by_name_and_ticker(self):
        from providers.services import cryptofacts as C
        btc = {"id": "bitcoin", "name": "Bitcoin", "symbol": "BTC", "market_cap_rank": 1}
        junk = {"id": "apple-token", "name": "Apple", "symbol": "APPLE", "market_cap_rank": 2400}
        mk = [{"id": "bitcoin", "name": "Bitcoin", "symbol": "btc", "market_cap": 1.9e12, "total_volume": 3.2e10,
               "current_price": 95000, "market_cap_rank": 1, "last_updated": "2026-12-24T18:00:00Z"}]
        r = facts_routes()
        for q in ("Bitcoin", "BTC", "bitcoin"):
            r[C.SEARCH.format(q=q)] = (200, {"coins": [btc]})
        r[C.SEARCH.format(q="Apple")] = (200, {"coins": [junk]})
        r[C.MARKETS.format(ids="bitcoin")] = (200, mk)
        for q in ("Bitcoin", "What is the market cap of bitcoin?"):
            _, out = ask(FACTS, "/facts", {"asset": q}, r)
            self.assertEqual((out["market_cap_usd"], out["volume_24h_usd"], out["verified"]), (1_900_000_000_000, 32_000_000_000, True), q)
            self.assertIn("CoinGecko", out["answer"])
        _, out = ask(FACTS, "/facts", {"asset": "Apple"}, r)      # a small look-alike token is never used
        self.assertIsNone(out["market_cap_usd"])
        _, out = ask(FACTS, "/facts", {"asset": "BHP"}, r)        # ASX companies are unchanged
        self.assertEqual(out["asx_code"], "BHP")

    def test_coingecko_outage_falls_back_to_the_asx(self):
        _, out = ask(FACTS, "/facts", {"asset": "BHP"}, facts_routes(), fail={"coingecko"})
        self.assertTrue(out["verified"])
        _, out = ask(FACTS, "/facts", {"asset": "Bitcoin"}, facts_routes(), fail={"coingecko"})
        self.assertIsNone(out["market_cap_usd"])
        self.assertIn("CoinGecko could not be read", json.dumps(out["evidence"]))

    def test_yaml_maps_intent_fields(self):
        from providers.kit.yamlgen import render
        y = render(FACTS, "https://adversarialeval.vercel.app")
        self.assertIn("FINANCIAL_DATA_GENERAL", y)
        self.assertIn('path: "market_cap_usd"', y)
        y = render(ANN, "https://adversarialeval.vercel.app")
        self.assertIn("REGULATORY_FILING_MONITOR_GENERAL", y)


if __name__ == "__main__":
    unittest.main()
