"""FX now: how many euro, Swedish kronor or Canadian dollars one US dollar buys, live mid-market.

Intents: /eur FX_NOW_EUR, /sek FX_NOW_SEK, /cad FX_NOW_CAD   rate (units of the currency per USD)

The rule:
  1. Live sources, asked at once: Coinbase's USD exchange rates (refreshed every minute) and, for EUR
     and CAD, Kraken's FX order book mid (EUR/USD inverted, USD/CAD as is).
  2. The answer is the mean of the live rates when they agree within 0.25%; otherwise Kraken's order
     book mid, a traded market, is answered and both are returned.
  3. ExchangeRate-API's daily rate is a cross-check only. It is answered, with confidence 0.6, only when
     no live source answers. An unknown currency is null, never a guess.
"""
from __future__ import annotations

import time
from concurrent.futures import ThreadPoolExecutor

from ..kit.answer import Answer, Evidence, unverified
from ..kit.http import Fetcher, SourceError
from ..kit.service import Endpoint, Param, Service, Source

COINBASE = "https://api.coinbase.com/v2/exchange-rates?currency=USD"
KRAKEN = "https://api.kraken.com/0/public/Ticker?pair={pair}"
ERAPI = "https://open.er-api.com/v6/latest/USD"
KRAKEN_PAIR = {"EUR": ("EURUSD", True), "CAD": ("USDCAD", False)}  # (pair, invert to get CCY per USD)
AGREE = 0.0025
UA = {"User-Agent": "adversarialeval-providers/0.1"}


def coinbase(c: str, f: Fetcher) -> tuple[float | None, Evidence]:
    ev = Evidence("Coinbase exchange rates (USD base)", "https://www.coinbase.com/converter")
    r = f.get(COINBASE, headers=UA, ttl=30)
    if r.status != 200:
        raise SourceError(f"Coinbase rates answered HTTP {r.status}")
    v = ((r.json().get("data") or {}).get("rates") or {}).get(c)
    rate = float(v) if v else None
    ev.detail = f"1 USD = {v} {c}" if v else f"no {c} rate"
    return rate, ev


def kraken(c: str, f: Fetcher) -> tuple[float | None, Evidence]:
    if c not in KRAKEN_PAIR:
        return None, None
    pair, inv = KRAKEN_PAIR[c]
    ev = Evidence("Kraken FX order book", "https://www.kraken.com/prices")
    r = f.get(KRAKEN.format(pair=pair), headers=UA, ttl=15)
    res = (r.json().get("result") or {}) if r.status == 200 else {}
    if not res:
        raise SourceError(f"Kraken has no {pair} ticker (HTTP {r.status})")
    v = next(iter(res.values()))
    mid = (float(v["b"][0]) + float(v["a"][0])) / 2
    ev.detail = f"{pair} bid {v['b'][0]}, ask {v['a'][0]}"
    return (1 / mid if inv else mid), ev


def erapi(c: str, f: Fetcher) -> tuple[float | None, Evidence, str | None]:
    ev = Evidence("ExchangeRate-API open rates (daily)", "https://www.exchangerate-api.com")
    r = f.get(ERAPI, headers=UA, ttl=3600)
    if r.status != 200:
        raise SourceError(f"ExchangeRate-API answered HTTP {r.status}")
    d = r.json()
    v = (d.get("rates") or {}).get(c)
    ev.detail = f"1 USD = {v} {c}, updated {d.get('time_last_update_utc')}"
    return (float(v) if v else None), ev, d.get("time_last_update_utc")


def _try(fn, c, f):
    try:
        return fn(c, f)
    except (SourceError, ValueError, KeyError, IndexError, TypeError, ZeroDivisionError) as e:
        return (None, Evidence(fn.__name__, "", f"unavailable: {e}")) + ((None,) if fn is erapi else ())


def answer(c: str, f: Fetcher) -> Answer:
    with ThreadPoolExecutor(3) as ex:
        cb, kr, ea = ex.map(lambda fn: _try(fn, c, f), (coinbase, kraken, erapi))
    live = {n: x[0] for n, x in (("coinbase", cb), ("kraken", kr)) if x[0]}
    evidence = [x[1] for x in (cb, kr, ea) if x[1] is not None]
    extra = {"currency": c, "quote": f"{c} per USD", "live_rates": {n: round(v, 6) for n, v in live.items()},
             "daily_reference": round(ea[0], 6) if ea[0] else None}
    lim = ["Mid-market rates at the moment of asking, cached up to 30 seconds; not a dealing rate."]
    if live:
        vals = list(live.values())
        if len(vals) == 1 or max(vals) - min(vals) <= AGREE * min(vals):
            rate, conf = sum(vals) / len(vals), (1.0 if len(vals) > 1 else 0.9)
            how = " and ".join(sorted(live)) + (" agree" if len(vals) > 1 else " (one live source answered)")
        else:
            rate, conf = live.get("kraken", vals[0]), 0.8
            how = f"Kraken's order book mid; Coinbase shows {live.get('coinbase'):.6f}, more than 0.25% apart"
            lim.append("The live sources differ by more than 0.25%; the traded order book is answered.")
        if ea[0] and abs(rate - ea[0]) > 0.01 * rate:
            lim.append(f"The daily reference rate ({ea[0]}) is more than 1% away: the market has moved since it was set.")
    elif ea[0]:
        rate, conf, how = ea[0], 0.6, f"ExchangeRate-API's daily rate ({ea[2]}), because no live source answered"
        lim.append("No live source answered; this is a once-a-day reference rate and may be stale.")
    else:
        return unverified({"rate": None}, f"No source returned a USD/{c} rate just now. Nothing was guessed.",
                          evidence=evidence, limitations=lim)
    rate = round(rate, 6)
    extra["rate_source"] = how
    return Answer(fields={"rate": rate}, verified=True, label="rate", confidence=conf,
                  answer=f"One US dollar buys {rate} {c} at the current mid-market rate.",
                  reason=f"USD/{c} {rate}: {how}, {time.strftime('%Y-%m-%d %H:%M:%S', time.gmtime())} UTC.",
                  evidence=evidence, limitations=lim, extra=extra)


def _ep(c: str, name: str) -> Endpoint:
    return Endpoint(path=f"/{c.lower()}", intent=f"FX_NOW_{c}",
                    description=f"How many {name} one US dollar buys now (USD/{c} mid-market), from live Coinbase"
                                + (" and Kraken" if c in KRAKEN_PAIR else "") + " rates.",
                    params=[Param("currency", "string", f"Currency code, here {c}", required=False)],
                    handler=lambda b, f, c=c: answer(c, f), output={"rate": "rate"},
                    units={"rate": f"{c} per USD"}, empty={"rate": None})


SERVICE = Service(
    slug="fx-now-usd",
    name="FX Now USD/EUR, USD/SEK, USD/CAD (live mid-market) by AdversarialEval",
    version="1.0.0",
    description=("How many euro, Swedish kronor or Canadian dollars one US dollar buys right now, mid-market: "
                 "Coinbase's live rates and Kraken's FX order book (EUR, CAD), asked at once and averaged when "
                 "they agree within 0.25%. A once-a-day reference rate is only a cross-check and a last resort, "
                 "and the answer says when it is used."),
    endpoints=[_ep("EUR", "euro"), _ep("SEK", "Swedish kronor"), _ep("CAD", "Canadian dollars")],
    sources=[
        Source("Coinbase exchange rates API", "https://docs.cdp.coinbase.com/coinbase-app/docs/api-exchange-rates", "public API"),
        Source("Kraken public market data", "https://docs.kraken.com/api/", "public market data API"),
        Source("ExchangeRate-API open access rates", "https://www.exchangerate-api.com/docs/free", "free, attribution required: Rates By Exchange Rate API"),
    ],
    limitations=["Mid-market rates, cached up to 30 seconds; not a rate a bank would deal at.",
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
                    "None"
                ],
                "minimum": 0,
                "description": "Units of the currency one US dollar buys (mid-market); None when unknown"
            },
            "currency": {
                "type": "string"
            },
            "quote": {
                "type": "string"
            },
            "live_rates": {
                "type": "object"
            },
            "daily_reference": {
                "type": [
                    "number",
                    "None"
                ]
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
