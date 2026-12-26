#!/usr/bin/env python3
"""Offline tests for the ASX share price Miner: no network."""
import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tests"))
from providers.services import REGISTRY  # noqa: E402
from providers.services.asxquote import ASX_API, YAHOO_API, asx_code  # noqa: E402
from test_providers import FakeFetcher  # noqa: E402

SVC = REGISTRY["asx-share-price"]


def asx(code, price, name="BHP GROUP LIMITED"):
    return {ASX_API.format(code): (200, {"data": {"displayName": name, "priceLast": price}})}


def yahoo(code, price):
    return {YAHOO_API.format(code): (200, {"chart": {"result": [{"meta": {
        "symbol": f"{code}.AX", "currency": "AUD", "exchangeName": "ASX",
        "regularMarketPrice": price, "regularMarketTime": 1797916731}}]}})}


def ask(body, routes=None, fail=frozenset()):
    status, out = SVC.handle("/price", json.dumps(body).encode(), FakeFetcher(routes or {}, fail))
    return status, out


class Code(unittest.TestCase):
    def test_forms(self):
        cases = {
            "BHP": {"ticker": "BHP"}, "CBA": {"ticker": "asx:cba"}, "CSL": {"symbol": "CSL.AX"},
            "A2M": {"ticker": "A2M"},
            "WBC": {"question": "What is the current share price of WBC on the ASX in Australian dollars?"},
            "NAB": {"text": "price for ASX:NAB please"}, "FMG": {"text": "FMG.AX last price"},
            "MQG": {"text": "How much is Macquarie trading at?"},
            "TLS": {"text": "What is Telstra (TLS) worth right now?"},
        }
        for want, body in cases.items():
            self.assertEqual(asx_code(body), want, body)
        self.assertIsNone(asx_code({"text": "What is the price on the ASX today?"}))


class Price(unittest.TestCase):
    def test_sources_agree(self):
        s, a = ask({"ticker": "BHP"}, {**asx("BHP", 57.550000000000004), **yahoo("BHP", 57.55)})
        self.assertEqual(s, 200)
        self.assertEqual(a["price_aud"], 57.55)
        self.assertTrue(a["verified"])
        self.assertEqual(a["confidence"], 1.0)
        self.assertEqual(a["price_source"], "asx")
        self.assertEqual(len(a["evidence"]), 2)

    def test_sources_differ_answers_exchange_price(self):
        s, a = ask({"ticker": "BHP"}, {**asx("BHP", 57.55), **yahoo("BHP", 59.0)})
        self.assertEqual(a["price_aud"], 57.55)
        self.assertEqual(a["confidence"], 0.7)
        self.assertEqual(a["yahoo_price"], 59.0)

    def test_exchange_down_uses_yahoo(self):
        s, a = ask({"ticker": "BHP"}, yahoo("BHP", 57.55), fail={"markitdigital"})
        self.assertEqual(a["price_aud"], 57.55)
        self.assertEqual(a["price_source"], "yahoo")
        self.assertEqual(a["confidence"], 0.6)

    def test_unknown_code_is_null(self):
        routes = {ASX_API.format("XYZQ"): (400, {"error": {"message": "Symbol not found"}})}
        s, a = ask({"ticker": "XYZQ"}, routes)
        self.assertIsNone(a["price_aud"])
        self.assertFalse(a["verified"])

    def test_both_down_is_null(self):
        s, a = ask({"ticker": "BHP"}, {}, fail={"markitdigital", "yahoo"})
        self.assertIsNone(a["price_aud"])
        self.assertFalse(a["verified"])

    def test_missing_code_is_400(self):
        s, a = ask({"text": "hello"})
        self.assertEqual(s, 400)


class Reaction(unittest.TestCase):
    """/reaction: the move around a date, against the S&P/ASX 200, from Yahoo daily closes."""

    @staticmethod
    def hist(closes):
        import datetime as dt
        ts = [int(dt.datetime.fromisoformat(d + "T00:00:00+00:00").timestamp()) - 36000 for d, _ in closes]
        return {"chart": {"result": [{"meta": {"gmtoffset": 36000}, "timestamp": ts,
                                      "indicators": {"quote": [{"close": [c for _, c in closes]}]}}]}}

    def routes(self, stock, index):
        from providers.services import asxquote as Q

        class R(dict):
            def get(self, url, default=None):
                return (200, Reaction.hist(index if "AXJO" in url else stock)) if "query1" in url else default
        return R()

    def ask(self, body, stock, index):
        f = FakeFetcher()
        f.routes = self.routes(stock, index)
        return SVC.handle("/reaction", json.dumps(body).encode(), f)

    def test_move_against_the_index(self):
        stock = [("2022-10-11", 4.00), ("2022-10-12", 3.52), ("2022-10-13", 3.52), ("2022-10-14", 3.30), ("2022-10-17", 2.87)]
        index = [("2022-10-11", 100.0), ("2022-10-12", 100.0), ("2022-10-13", 101.0), ("2022-10-14", 102.0), ("2022-10-17", 103.0)]
        st, a = self.ask({"ticker": "MPL", "date": "2022-10-13", "days": 3}, stock, index)
        self.assertEqual(st, 200)
        self.assertEqual((a["base_date"], a["base_close"], a["day_pct"], a["end_date"]), ("2022-10-12", 3.52, 0.0, "2022-10-17"))
        self.assertEqual((a["move_pct"], a["index_move_pct"], a["relative_pct"]), (-18.47, 3.0, -21.47))
        self.assertTrue(any("not evidence of what caused" in x for x in a["limitations"]))

    def test_fewer_days_than_asked_is_said(self):
        stock = [("2026-12-23", 10.0), ("2026-12-24", 10.5)]
        st, a = self.ask({"ticker": "WOW", "date": "2026-12-24", "days": 5}, stock, stock)
        self.assertEqual((st, a["trading_days"], a["move_pct"]), (200, 1, 5.0))
        self.assertTrue(any("Only 1 trading day" in x for x in a["limitations"]))

    def test_code_inside_a_longer_name_is_not_a_listing(self):
        from providers.services import asxdata as A
        real = A.resolve
        A.resolve = lambda text, f: (A.Company("LLC", "LENDLEASE GROUP", "Real Estate", 1e9), "code LLC")
        try:
            st, a = self.ask({"company": "VERSACOLD HOLDINGS LLC", "date": "2022-10-13"}, [], [])
        finally:
            A.resolve = real
        self.assertEqual((st, a["move_pct"], a.get("asx_code")), (200, None, None))

    def test_a_listed_word_inside_a_longer_name_is_not_a_listing(self):
        from providers.services import asxdata as A
        real = A.resolve
        A.resolve = lambda text, f: (A.Company("AU1", "THE AGENCY GROUP AUSTRALIA LIMITED", "Real Estate", 1e7),
                                     "name THE AGENCY GROUP AUSTRALIA LIMITED")
        try:
            st, a = self.ask({"company": "National Emergency Management Agency", "date": "2022-10-13"}, [], [])
        finally:
            A.resolve = real
        self.assertEqual(a.get("asx_code"), None)

    def test_unknown_and_missing(self):
        st, a = self.ask({"ticker": "OPT", "date": "2022-09-22"}, [], [])
        self.assertEqual((st, a["move_pct"], a["verified"]), (200, None, False))
        st, a = self.ask({"ticker": "WOW"}, [], [])  # no date: the listing only, and no move
        self.assertEqual((st, a["move_pct"], a["asx_code"]), (200, None, "WOW"))
        self.assertEqual(self.ask({"ticker": "WOW", "date": "last week"}, [], [])[0], 400)


if __name__ == "__main__":
    unittest.main()
