#!/usr/bin/env python3
"""Offline tests for the CVE CVSS, crypto spot and FX now Miners: no network."""
import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tests"))
from providers.kit import schema  # noqa: E402
from providers.services import REGISTRY  # noqa: E402
from providers.services import cryptoprice as CP  # noqa: E402
from providers.services import fxnow as FX  # noqa: E402
from test_providers import FakeFetcher  # noqa: E402

CRYPTO, FXS, CVSS = REGISTRY["crypto-spot-usd"], REGISTRY["fx-now-usd"], REGISTRY["cve-cvss-nvd"]


def ask(svc, path, body, routes, fail=frozenset(), intent=None):
    st, out = svc.handle(path, json.dumps(body).encode(), FakeFetcher(routes, fail))
    if st == 200 and intent:
        problems = schema.check(intent, out)
        assert problems == [], problems
    return st, out


def books(cb=(100.0, 100.2), kr=("100.05", "100.15"), bs=("100.1", "100.2"), cg=100.12, pp=100.08, ll=100.11):
    r = {}
    if cb:
        r[CP.COINBASE.format(s="SOL")] = (200, {"bid": str(cb[0]), "ask": str(cb[1]), "price": "100.1", "time": "t"})
    if kr:
        r[CP.KRAKEN.format(s="SOL")] = (200, {"error": [], "result": {"SOLUSD": {"b": [kr[0]], "a": [kr[1]], "c": ["100.1"]}}})
    if bs:
        r[CP.BITSTAMP.format(s="sol")] = (200, {"bid": bs[0], "ask": bs[1], "last": "100.1", "timestamp": "1"})
    if cg:
        r[CP.GECKO.format(id="solana")] = (200, {"solana": {"usd": cg, "last_updated_at": 1}})
    if pp:
        r[CP.PAPRIKA.format(id="sol-solana")] = (200, {"quotes": {"USD": {"price": pp}}, "last_updated": "t"})
    if ll:
        r[CP.LLAMA.format(id="solana")] = (200, {"coins": {"coingecko:solana": {"price": ll, "timestamp": 1}}})
    return r


class Crypto(unittest.TestCase):
    def test_median_of_six_feeds(self):
        st, out = ask(CRYPTO, "/price", {"symbol": "SOL"}, books(), intent="CRYPTO_PRICE_USD")
        # feeds: 100.1, 100.1, 100.15, 100.12, 100.08, 100.11 -> median 100.105 (rounded 2 dp at >= 100)
        self.assertEqual((st, out["confidence"]), (200, 1.0))
        self.assertAlmostEqual(out["price_usd"], 100.1, delta=0.011)
        self.assertEqual(len(out["feed_prices"]), 6)

    def test_outlier_left_out_and_named(self):
        _, out = ask(CRYPTO, "/price", {"symbol": "SOL"}, books(bs=("110", "110.2")))
        self.assertAlmostEqual(out["price_usd"], 100.1, delta=0.011)
        self.assertTrue(any("bitstamp" in x for x in out["limitations"]))

    def test_question_and_names(self):
        for body in ({"query": "What is the current price of SOL in US dollars?"}, {"asset": "Solana"}, {"symbol": "sol-usd"}):
            self.assertEqual(CP.symbol(body), "SOL", body)
        self.assertEqual(CP.symbol({"query": "price of bitcoin"}), "BTC")

    def test_aggregates_only_and_unknown(self):
        _, out = ask(CRYPTO, "/price", {"symbol": "SOL"}, books(cb=None, kr=None, bs=None, pp=None, ll=None))
        self.assertEqual((out["price_usd"], out["confidence"]), (100.12, 0.7))
        _, out = ask(CRYPTO, "/price", {"symbol": "ZZZQ"}, {})
        self.assertIsNone(out["price_usd"])
        self.assertFalse(out["verified"])


def fx_routes(cb="0.9300", kr=("1.0750", "1.0752"), ecb=0.9310, fl=0.9305, ea=0.9302, sek=10.5):
    r = {}
    if cb:
        r[FX.COINBASE] = (200, {"data": {"currency": "USD", "rates": {"EUR": cb, "SEK": str(sek - 0.02), "CAD": "1.43"}}})
    if kr:
        r[FX.KRAKEN.format(pair="EURUSD")] = (200, {"error": [], "result": {"ZEURZUSD": {"b": [kr[0]], "a": [kr[1]]}}})
    if ecb:
        r[FX.ECB] = (200, {"date": "2026-12-24", "rates": {"EUR": ecb, "SEK": sek, "CAD": 1.436}})
    if fl:
        r[FX.FLOAT] = (200, {"eur": {"rate": fl, "date": "d"}, "sek": {"rate": sek - 0.005, "date": "d"}})
    if ea:
        r[FX.ERAPI] = (200, {"rates": {"EUR": ea, "SEK": sek - 0.01, "CAD": 1.435}, "time_last_update_utc": "d"})
    return r


class Fx(unittest.TestCase):
    def test_median_of_five_feeds(self):
        st, out = ask(FXS, "/eur", {"currency": "EUR"}, fx_routes(), intent="FX_NOW_EUR")
        self.assertEqual(st, 200)
        vals = sorted([0.93, 1 / 1.0751, 0.931, 0.9305, 0.9302])
        self.assertAlmostEqual(out["rate"], vals[2], places=6)
        self.assertEqual(len(out["feed_rates"]), 5)
        self.assertEqual(out["confidence"], 1.0)

    def test_one_drifting_feed_cannot_move_it(self):
        _, out = ask(FXS, "/eur", {}, fx_routes(cb="0.9600"))       # Coinbase 3% off: named and left out
        self.assertLess(abs(out["rate"] - 0.9305), 0.001)
        self.assertTrue(any("coinbase" in x for x in out["limitations"]))

    def test_sek_from_four_feeds(self):
        _, out = ask(FXS, "/sek", {}, fx_routes(), intent="FX_NOW_SEK")
        self.assertEqual(len(out["feed_rates"]), 4)                  # no Kraken SEK market
        self.assertAlmostEqual(out["rate"], (10.49 + 10.495) / 2, places=6)
        self.assertEqual(out["confidence"], 1.0)

    def test_single_feed_and_nothing(self):
        _, out = ask(FXS, "/eur", {}, fx_routes(cb=None, kr=None, ecb=None, fl=None))
        self.assertEqual((out["rate"], out["confidence"]), (0.9302, 0.6))
        _, out = ask(FXS, "/eur", {}, {})
        self.assertIsNone(out["rate"])


class Cvss(unittest.TestCase):
    def test_same_handler_as_cve_facts_and_reads_a_question(self):
        from test_providers import nvd_routes
        st, out = ask(CVSS, "/cvss", {"query": "What is the CVSS v3 base score of CVE-2020-1472?"},
                      nvd_routes("CVE-2020-1472"), intent="CVE_LOOKUP_CVSS")
        self.assertEqual((st, out["cvss_score"]), (200, 10.0))   # NVD's own 10.0, not the CNA's 5.5


class Yaml(unittest.TestCase):
    def test_intents_in_yaml(self):
        from providers.kit.yamlgen import render
        for svc, intents in ((CRYPTO, ["CRYPTO_PRICE_USD"]), (FXS, ["FX_NOW_EUR", "FX_NOW_SEK", "FX_NOW_CAD"]),
                             (CVSS, ["CVE_LOOKUP_CVSS"])):
            y = render(svc, "https://adversarialeval.vercel.app")
            for i in intents:
                self.assertIn(i, y)


if __name__ == "__main__":
    unittest.main()
