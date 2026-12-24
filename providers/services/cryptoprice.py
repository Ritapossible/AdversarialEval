"""Crypto spot price in US dollars: the median of three exchanges' live order books.

Intent: /price  CRYPTO_PRICE_USD  price_usd

The rule:
  1. Coinbase Exchange, Kraken and Bitstamp are asked at once for the asset's USD pair; each gives
     the mid of its best bid and ask (the last trade when a book is one-sided).
  2. The answer is the median of the mids that came back. All within 0.5% of the median: verified,
     confidence 1.0. A mid further out is listed and left out of the median.
  3. With no exchange answering, CoinGecko's aggregate price is used, with confidence 0.7.
     An asset none of them lists is null, never a guess.
"""
from __future__ import annotations

import re
import statistics
import time
import urllib.parse
from concurrent.futures import ThreadPoolExecutor

from ..kit.answer import Answer, Evidence, unverified
from ..kit.http import Fetcher, SourceError
from ..kit.service import Endpoint, MissingParam, Param, Service, Source

COINBASE = "https://api.exchange.coinbase.com/products/{s}-USD/ticker"
KRAKEN = "https://api.kraken.com/0/public/Ticker?pair={s}USD"
BITSTAMP = "https://www.bitstamp.net/api/v2/ticker/{s}usd/"
GECKO = "https://api.coingecko.com/api/v3/simple/price?ids={id}&vs_currencies=usd&include_last_updated_at=true"
AGREE = 0.005
UA = {"User-Agent": "adversarialeval-providers/0.1"}
# Names people write for the largest assets, and CoinGecko's ids for the fallback.
NAMES = {"bitcoin": "BTC", "ether": "ETH", "ethereum": "ETH", "solana": "SOL", "bnb": "BNB", "binance coin": "BNB",
         "ripple": "XRP", "xrp": "XRP", "cardano": "ADA", "dogecoin": "DOGE", "tron": "TRX", "polkadot": "DOT",
         "litecoin": "LTC", "chainlink": "LINK", "avalanche": "AVAX", "polygon": "POL", "toncoin": "TON",
         "shiba inu": "SHIB", "stellar": "XLM", "monero": "XMR", "uniswap": "UNI", "sui": "SUI"}
GECKO_ID = {"BTC": "bitcoin", "ETH": "ethereum", "SOL": "solana", "BNB": "binancecoin", "XRP": "ripple",
            "ADA": "cardano", "DOGE": "dogecoin", "TRX": "tron", "DOT": "polkadot", "LTC": "litecoin",
            "LINK": "chainlink", "AVAX": "avalanche-2", "POL": "polygon-ecosystem-token", "TON": "the-open-network",
            "SHIB": "shiba-inu", "XLM": "stellar", "XMR": "monero", "UNI": "uniswap", "SUI": "sui",
            "USDT": "tether", "USDC": "usd-coin"}
STOP = {"USD", "WHAT", "THE", "IS", "PRICE", "OF", "IN", "US", "CURRENT", "NOW", "SPOT", "COIN", "TOKEN", "DOLLARS"}


def symbol(body: dict) -> str | None:
    for k in ("symbol", "asset", "ticker", "coin", "token", "base"):
        v = body.get(k)
        if isinstance(v, str) and v.strip():
            t = v.strip()
            if t.lower() in NAMES:
                return NAMES[t.lower()]
            if re.fullmatch(r"[A-Za-z0-9]{2,10}(?:[-/]USDT?)?", t, re.I):
                return re.split(r"[-/]", t)[0].upper()
            low = t.lower()
            if low in NAMES:
                return NAMES[low]
    text = " ".join(str(v) for v in body.values() if isinstance(v, str))
    low = text.lower()
    for name, sym in NAMES.items():
        if re.search(rf"\b{re.escape(name)}\b", low):
            return sym
    for m in re.finditer(r"\b([A-Z0-9]{2,10})\b", text):
        if m.group(1) not in STOP and not m.group(1).isdigit():
            return m.group(1)
    return None


def _mid(bid, ask, last=None) -> float | None:
    try:
        b, a = float(bid), float(ask)
        if b > 0 and a > 0 and a >= b:
            return (a + b) / 2
    except (TypeError, ValueError):
        pass
    try:
        return float(last) if last and float(last) > 0 else None
    except (TypeError, ValueError):
        return None


def coinbase(s: str, f: Fetcher) -> tuple[float | None, Evidence]:
    ev = Evidence("Coinbase Exchange ticker", f"https://exchange.coinbase.com/trade/{s}-USD")
    r = f.get(COINBASE.format(s=urllib.parse.quote(s)), headers=UA, ttl=10)
    if r.status != 200:
        ev.detail = f"no {s}-USD pair (HTTP {r.status})"
        return None, ev
    d = r.json()
    p = _mid(d.get("bid"), d.get("ask"), d.get("price"))
    ev.detail = f"bid {d.get('bid')}, ask {d.get('ask')} at {d.get('time')}"
    return p, ev


def kraken(s: str, f: Fetcher) -> tuple[float | None, Evidence]:
    ev = Evidence("Kraken ticker", "https://www.kraken.com/prices")
    q = "XBT" if s == "BTC" else s
    r = f.get(KRAKEN.format(s=urllib.parse.quote(q)), headers=UA, ttl=10)
    d = r.json() if r.status == 200 else {}
    res = d.get("result") or {}
    if not res:
        ev.detail = f"no {s}/USD pair ({'; '.join(d.get('error') or []) or r.status})"
        return None, ev
    v = next(iter(res.values()))
    p = _mid(v["b"][0], v["a"][0], v["c"][0])
    ev.detail = f"{next(iter(res))}: bid {v['b'][0]}, ask {v['a'][0]}"
    return p, ev


def bitstamp(s: str, f: Fetcher) -> tuple[float | None, Evidence]:
    ev = Evidence("Bitstamp ticker", f"https://www.bitstamp.net/markets/{s.lower()}/usd/")
    r = f.get(BITSTAMP.format(s=urllib.parse.quote(s.lower())), headers=UA, ttl=10)
    if r.status != 200 or not r.body.startswith(b"{"):
        ev.detail = f"no {s}/USD pair (HTTP {r.status})"
        return None, ev
    d = r.json()
    p = _mid(d.get("bid"), d.get("ask"), d.get("last"))
    ev.detail = f"bid {d.get('bid')}, ask {d.get('ask')} at {d.get('timestamp')}"
    return p, ev


def _safe(fn, s, f):
    try:
        return fn(s, f)
    except (SourceError, ValueError, KeyError, IndexError, TypeError) as e:
        return None, Evidence(fn.__name__.capitalize(), "", f"unavailable: {e}")


def _round(p: float) -> float:
    return round(p, 2) if p >= 100 else round(p, 6) if p >= 0.01 else float(f"{p:.6g}")


def answer(s: str, f: Fetcher) -> Answer:
    empty = {"price_usd": None}
    with ThreadPoolExecutor(3) as ex:
        got = list(ex.map(lambda fn: (fn.__name__, *_safe(fn, s, f)), (coinbase, kraken, bitstamp)))
    evidence = [e for _, _, e in got]
    mids = {n: p for n, p, _ in got if p}
    extra = {"symbol": s, "exchange_mids": {n: _round(p) for n, p in mids.items()}}
    lim = ["Spot mids from public exchange tickers at the moment of asking, cached 10 seconds."]
    if mids:
        med = statistics.median(mids.values())
        inside = {n: p for n, p in mids.items() if abs(p - med) <= AGREE * med}
        price = _round(statistics.median(inside.values()))
        out = sorted(set(mids) - set(inside))
        conf = 1.0 if len(inside) >= 2 and not out else 0.85 if len(inside) >= 2 else 0.75
        if out:
            lim.append(f"Left out as more than 0.5% from the median: {', '.join(out)}.")
        how = f"median of {len(inside)} exchange mid{'s' if len(inside) > 1 else ''} ({', '.join(sorted(inside))})"
    else:
        gid = GECKO_ID.get(s)
        price = None
        if gid:
            try:
                r = f.get(GECKO.format(id=gid), headers=UA, ttl=30)
                v = (r.json().get(gid) or {}) if r.status == 200 else {}
                if isinstance(v.get("usd"), (int, float)) and v["usd"] > 0:
                    price = _round(float(v["usd"]))
                    evidence.append(Evidence("CoinGecko simple price", f"https://www.coingecko.com/en/coins/{gid}",
                                             f"{v['usd']} USD, updated {v.get('last_updated_at')}"))
            except (SourceError, ValueError):
                pass
        if price is None:
            return unverified(empty, f"No exchange asked lists a {s}/USD market, and CoinGecko has no price for it. "
                              "Nothing was guessed.", evidence=evidence, limitations=lim)
        conf, how = 0.7, "CoinGecko's aggregate price, because no exchange answered"
        lim.append("Data provided by CoinGecko.")
    extra["price_source"] = how
    return Answer(fields={"price_usd": price}, verified=True, label="price", confidence=conf,
                  answer=f"The current price of {s} is {price} US dollars.",
                  reason=f"{s}/USD {price}: {how}, {time.strftime('%Y-%m-%d %H:%M:%S', time.gmtime())} UTC.",
                  evidence=evidence, limitations=lim, extra=extra)


def _sym(body: dict) -> str:
    s = symbol(body)
    if not s:
        raise MissingParam("no asset symbol in the request (e.g. BTC, ETH, SOL)")
    return s


SERVICE = Service(
    slug="crypto-spot-usd",
    name="Crypto Spot USD (median of Coinbase, Kraken, Bitstamp) by AdversarialEval",
    version="1.0.0",
    description=("The current US dollar price of a crypto asset: the median of the bid/ask mids on Coinbase "
                 "Exchange, Kraken and Bitstamp, asked live and at once, with any exchange more than 0.5% off "
                 "the median left out and named. CoinGecko is the fallback when no exchange answers. Every "
                 "exchange's mid is returned beside the answer."),
    endpoints=[
        Endpoint(path="/price", intent="CRYPTO_PRICE_USD",
                 description="Current USD price of one crypto asset (BTC, ETH, SOL, BNB, XRP...), the median of three exchanges.",
                 params=[Param("symbol", "string", "Asset symbol, e.g. BTC")],
                 handler=lambda b, f: answer(_sym(b), f),
                 output={"price_usd": "price_usd"}, units={"price_usd": "US dollars"},
                 empty={"price_usd": None}),
    ],
    sources=[
        Source("Coinbase Exchange public market data", "https://docs.cdp.coinbase.com/exchange/", "public market data API"),
        Source("Kraken public market data", "https://docs.kraken.com/api/", "public market data API"),
        Source("Bitstamp public market data", "https://www.bitstamp.net/api/", "public market data API"),
        Source("CoinGecko public API (fallback)", "https://www.coingecko.com", "public API, attribution given when used"),
    ],
    limitations=["Spot mids at the moment of asking (cached 10 s); a fast market can move between two reads.",
                 "USD pairs only; stablecoins are priced against USD, not assumed to be 1."],
    output_schema={
        "type": "object",
        "required": [
            "price_usd",
            "verified"
        ],
        "properties": {
            "price_usd": {
                "type": [
                    "number",
                    "None"
                ],
                "minimum": 0,
                "description": "Current price in US dollars; None when unknown"
            },
            "symbol": {
                "type": "string"
            },
            "exchange_mids": {
                "type": "object"
            },
            "price_source": {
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
    cache_ttl_sec=10,
)
