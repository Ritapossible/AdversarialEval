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


if __name__ == "__main__":
    unittest.main()
