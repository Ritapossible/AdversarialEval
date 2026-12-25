"""FX now: how many euro, Swedish kronor or Canadian dollars one US dollar buys, mid-market.

Intents: /eur FX_NOW_EUR, /sek FX_NOW_SEK, /cad FX_NOW_CAD   rate (units of the currency per USD)

The rule: the median of five independent feeds, asked at once.
  live:  Coinbase's USD exchange rates (refreshed every minute); Kraken's FX order book mid for EUR and
         CAD (EUR/USD inverted, USD/CAD as is; Kraken has no SEK market).
  daily: the European Central Bank's reference rates (via Frankfurter), FloatRates' daily feed and
         ExchangeRate-API's open rates.
One feed that drifts (a stale daily rate, a thin live market) cannot move a median of four or five, so
the answer stays at the consensus. A feed more than 1% from the median is named and left out.
Confidence: 1.0 with four or more feeds inside 0.25% of the median, less with fewer; null when no feed
answers, never a guess.
"""
from __future__ import annotations

import statistics
import time
from concurrent.futures import ThreadPoolExecutor

from ..kit.answer import Answer, Evidence, unverified
from ..kit.http import Fetcher, SourceError
from ..kit.service import Endpoint, Param, Service, Source

COINBASE = "https://api.coinbase.com/v2/exchange-rates?currency=USD"
KRAKEN = "https://api.kraken.com/0/public/Ticker?pair={pair}"
ERAPI = "https://open.er-api.com/v6/latest/USD"
ECB = "https://api.frankfurter.dev/v1/latest?base=USD&symbols=EUR,SEK,CAD"
FLOAT = "https://www.floatrates.com/daily/usd.json"
KRAKEN_PAIR = {"EUR": ("EURUSD", True), "CAD": ("USDCAD", False)}  # (pair, invert to get CCY per USD)
TIGHT, OUTLIER = 0.0025, 0.01
UA = {"User-Agent": "adversarialeval-providers/0.1"}


def _json(url: str, f: Fetcher, ttl: int, what: str) -> dict:
    r = f.get(url, headers=UA, ttl=ttl)
    if r.status != 200:
        raise SourceError(f"{what} answered HTTP {r.status}")
    return r.json()


def coinbase(c: str, f: Fetcher) -> tuple[float | None, Evidence]:
    v = ((_json(COINBASE, f, 30, "Coinbase rates").get("data") or {}).get("rates") or {}).get(c)
    return (float(v) if v else None), Evidence("Coinbase exchange rates (live)", "https://www.coinbase.com/converter",
                                                f"1 USD = {v} {c}")


def kraken(c: str, f: Fetcher) -> tuple[float | None, Evidence | None]:
    if c not in KRAKEN_PAIR:
        return None, None
    pair, inv = KRAKEN_PAIR[c]
    res = _json(KRAKEN.format(pair=pair), f, 15, "Kraken").get("result") or {}
    if not res:
        raise SourceError(f"Kraken has no {pair} ticker")
    v = next(iter(res.values()))
    mid = (float(v["b"][0]) + float(v["a"][0])) / 2
    return (1 / mid if inv else mid), Evidence("Kraken FX order book (live)", "https://www.kraken.com/prices",
                                               f"{pair} bid {v['b'][0]}, ask {v['a'][0]}")


def ecb(c: str, f: Fetcher) -> tuple[float | None, Evidence]:
    d = _json(ECB, f, 1800, "Frankfurter (ECB)")
    v = (d.get("rates") or {}).get(c)
    return (float(v) if v else None), Evidence("ECB reference rate via Frankfurter (daily)", "https://frankfurter.dev",
                                                f"1 USD = {v} {c}, ECB date {d.get('date')}")


def floatrates(c: str, f: Fetcher) -> tuple[float | None, Evidence]:
    d = _json(FLOAT, f, 1800, "FloatRates")
    v = (d.get(c.lower()) or {})
    rate = v.get("rate")
    return (float(rate) if rate else None), Evidence("FloatRates daily feed", "https://www.floatrates.com",
                                                      f"1 USD = {rate} {c}, {v.get('date')}")


def erapi(c: str, f: Fetcher) -> tuple[float | None, Evidence]:
    d = _json(ERAPI, f, 1800, "ExchangeRate-API")
    v = (d.get("rates") or {}).get(c)
    return (float(v) if v else None), Evidence("ExchangeRate-API open rates (daily)", "https://www.exchangerate-api.com",
                                                f"1 USD = {v} {c}, updated {d.get('time_last_update_utc')}")


FEEDS = (coinbase, kraken, ecb, floatrates, erapi)


def _try(fn, c, f):
    try:
        return fn(c, f)
    except (SourceError, ValueError, KeyError, IndexError, TypeError, ZeroDivisionError, AttributeError) as e:
        return None, Evidence(fn.__name__, "", f"unavailable: {e}")


def answer(c: str, f: Fetcher) -> Answer:
    with ThreadPoolExecutor(len(FEEDS)) as ex:
        got = dict(zip((fn.__name__ for fn in FEEDS), ex.map(lambda fn: _try(fn, c, f), FEEDS)))
    rates = {n: r for n, (r, _) in got.items() if r and r > 0}
    evidence = [e for _, e in got.values() if e is not None]
    extra = {"currency": c, "quote": f"{c} per USD", "feed_rates": {n: round(v, 6) for n, v in rates.items()}}
    lim = ["Mid-market rates (live feeds cached up to 30 s, daily feeds up to 30 min); not a dealing rate."]
    if not rates:
        return unverified({"rate": None}, f"No feed returned a USD/{c} rate just now. Nothing was guessed.",
                          evidence=evidence, limitations=lim)
    med = statistics.median(rates.values())
    kept = {n: v for n, v in rates.items() if abs(v - med) <= OUTLIER * med}
    out = sorted(set(rates) - set(kept))
    if out:
        lim.append(f"Left out as more than 1% from the median: {', '.join(out)}.")
    rate = round(statistics.median(kept.values()), 6)
    tight = sum(abs(v - rate) <= TIGHT * rate for v in kept.values())
    conf = 1.0 if tight >= 4 else 0.9 if tight >= 3 else 0.8 if tight >= 2 else 0.6
    how = f"median of {len(kept)} feed{'s' if len(kept) > 1 else ''} ({', '.join(sorted(kept))})"
    extra["rate_source"] = how
    return Answer(fields={"rate": rate}, verified=True, label="rate", confidence=conf,
                  answer=f"One US dollar buys {rate} {c} at the mid-market rate.",
                  reason=f"USD/{c} {rate}: {how}, {time.strftime('%Y-%m-%d %H:%M:%S', time.gmtime())} UTC.",
                  evidence=evidence, limitations=lim, extra=extra)


def _ep(c: str, name: str) -> Endpoint:
    return Endpoint(path=f"/{c.lower()}", intent=f"FX_NOW_{c}",
                    description=f"How many {name} one US dollar buys now (USD/{c} mid-market): the median of "
                                "live and daily feeds (Coinbase, " + ("Kraken, " if c in KRAKEN_PAIR else "") +
                                "ECB, FloatRates, ExchangeRate-API).",
                    params=[Param("currency", "string", f"Currency code, here {c}", required=False)],
                    handler=lambda b, f, c=c: answer(c, f), output={"rate": "rate"},
                    units={"rate": f"{c} per USD"}, empty={"rate": None})


SERVICE = Service(
    slug="fx-now-usd",
    name="FX Now USD/EUR, USD/SEK, USD/CAD (live mid-market) by AdversarialEval",
    version="1.1.0",
    description=("How many euro, Swedish kronor or Canadian dollars one US dollar buys, mid-market: the median "
                 "of up to five independent feeds asked at once (Coinbase and Kraken live; the ECB, FloatRates "
                 "and ExchangeRate-API daily), so one drifting feed cannot move the answer. Every feed's rate is "
                 "returned beside it, and any feed more than 1% off is named and left out."),
    endpoints=[_ep("EUR", "euro"), _ep("SEK", "Swedish kronor"), _ep("CAD", "Canadian dollars")],
    sources=[
        Source("Coinbase exchange rates API", "https://docs.cdp.coinbase.com/coinbase-app/docs/api-exchange-rates", "public API"),
        Source("Kraken public market data", "https://docs.kraken.com/api/", "public market data API"),
        Source("ECB euro reference rates via Frankfurter", "https://frankfurter.dev", "open source API over ECB public data"),
        Source("FloatRates daily exchange rate feed", "https://www.floatrates.com/json-feeds.html", "free public feed"),
        Source("ExchangeRate-API open access rates", "https://www.exchangerate-api.com/docs/free", "free, attribution required: Rates By Exchange Rate API"),
    ],
    limitations=["Mid-market rates (live feeds cached up to 30 s, daily feeds up to 30 min); not a dealing rate.",
                 "Rates By Exchange Rate API (daily cross-check)."],
    output_schema={
        "type": "object",
        "required": [
            "rate",
            "verified"
        ],
        "properties": {
            "rate": {
                "type": [
                    "number",
                    "null"
                ],
                "minimum": 0,
                "description": "Units of the currency one US dollar buys (mid-market); null when unknown"
            },
            "currency": {
                "type": "string"
            },
            "quote": {
                "type": "string"
            },
            "feed_rates": {
                "type": "object"
            },
            "rate_source": {
                "type": "string"
            },
            "verified": {
                "type": "boolean"
            },
            "label": {
                "type": "string"
            },
            "confidence": {
                "type": "number",
                "minimum": 0,
                "maximum": 1
            },
            "answer": {
                "type": "string"
            },
            "reason": {
                "type": "string"
            },
            "evidence": {
                "type": "array",
                "items": {
                    "type": "object"
                }
            },
            "limitations": {
                "type": "array",
                "items": {
                    "type": "string"
                }
            }
        }
    },
    cache_ttl_sec=30,
)
