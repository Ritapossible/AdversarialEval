"""US share price: the current price of a US-listed share, in US dollars.

Intent: /price STOCK_PRICE_US_EQUITY   price_usd

The rule: two independent market-data feeds asked at once, Yahoo Finance's chart quote and
TradingView's market scanner, each looked up by ticker on its own (TradingView is asked across
NASDAQ, NYSE and NYSE American, so it does not lean on Yahoo for the listing). With both answering
inside 0.5% the answer is their mean and confidence 1.0; one feed alone gives 0.8; feeds further
apart than 2% give no answer. A ticker neither feed lists is unknown, never guessed.
Outside trading hours the price is the last regular-session price, and the answer says when it was.
"""
from __future__ import annotations

import re
import time
import urllib.parse
from concurrent.futures import ThreadPoolExecutor

from ..kit.answer import Answer, Evidence, unverified
from ..kit.http import Fetcher, SourceError
from ..kit.service import Endpoint, Param, Service, Source

YAHOO = ("https://query2.finance.yahoo.com/v8/finance/chart/{}?interval=1d&range=1d",
         "https://query1.finance.yahoo.com/v8/finance/chart/{}?interval=1d&range=1d")
YAHOO_PAGE = "https://finance.yahoo.com/quote/{}"
TV = "https://scanner.tradingview.com/america/scan"
TV_PAGE = "https://www.tradingview.com/symbols/{}-{}/"
EXCHANGES = ("NASDAQ", "NYSE", "AMEX")
UA = {"User-Agent": "Mozilla/5.0 (compatible; adversarialeval-providers/0.1)"}
AGREE, APART = 0.005, 0.02
TICK = r"[A-Z]{1,5}(?:[.\-][A-Z]{1,2})?"
NAMES = {
    "apple": "AAPL", "microsoft": "MSFT", "alphabet": "GOOGL", "google": "GOOGL", "amazon": "AMZN",
    "nvidia": "NVDA", "meta": "META", "facebook": "META", "tesla": "TSLA", "berkshire": "BRK.B",
    "netflix": "NFLX", "jpmorgan": "JPM", "visa": "V", "walmart": "WMT", "broadcom": "AVGO",
    "crowdstrike": "CRWD", "palo alto networks": "PANW", "cloudflare": "NET", "okta": "OKTA",
}
STOP = {"US", "USD", "THE", "OF", "ON", "IN", "WHAT", "IS", "PRICE", "SHARE", "CURRENT", "STOCK", "NYSE",
        "NASDAQ", "A", "I", "NOW", "DOLLARS", "DOLLAR", "HOW", "MUCH"}


def ticker(body: dict) -> str | None:
    """The ticker in a request: a ticker field, 'NASDAQ:AAPL', '$AAPL', or a question naming one."""
    for k in ("ticker", "symbol", "stock", "code", "key"):
        v = body.get(k)
        if isinstance(v, str) and v.strip():
            m = re.fullmatch(rf"(?:(?:NASDAQ|NYSE|AMEX|US)[:\s]+)?\$?({TICK})(?:\.US)?", v.strip().upper())
            if m:
                return m.group(1).replace("-", ".")
    text = " ".join(str(v) for v in body.values() if isinstance(v, str))
    for pat in (rf"\b(?:NASDAQ|NYSE|AMEX)\s*:\s*({TICK})\b", rf"\$({TICK})\b", rf"\(({TICK})\)",
                rf"\b(?:price of|for|of)\s+({TICK})(?=[\s,?.)]|$)"):
        m = re.search(pat, text) or (re.search(pat, text, re.I) if "NASDAQ" in pat else None)
        if m and m.group(1).upper() not in STOP:
            return m.group(1).upper().replace("-", ".")
    low = text.lower()
    for name, code in NAMES.items():
        if re.search(rf"\b{re.escape(name)}\b", low):
            return code
    return None


def yahoo(t: str, f: Fetcher) -> tuple[float | None, dict, Evidence]:
    sym = t.replace(".", "-")
    ev = Evidence("Yahoo Finance chart quote", YAHOO_PAGE.format(sym))
    last = None
    for url in YAHOO:
        r = f.get(url.format(urllib.parse.quote(sym)), headers=UA, ttl=60)
        if r.status == 404:
            ev.detail = f"Yahoo Finance lists no {t}"
            return None, {}, ev
        if r.status == 200:
            res = ((r.json().get("chart") or {}).get("result") or [None])[0] or {}
            m = res.get("meta") or {}
            p = m.get("regularMarketPrice")
            if m.get("currency") != "USD":
                ev.detail = f"{t} on Yahoo is quoted in {m.get('currency')}, not a US dollar listing"
                return None, m, ev
            when = time.strftime("%Y-%m-%d %H:%M UTC", time.gmtime(m.get("regularMarketTime") or 0))
            ev.detail = f"{m.get('symbol')} {p} USD on {m.get('fullExchangeName')}, at {when}"
            return (float(p) if p else None), m, ev
        last = r.status
    raise SourceError(f"Yahoo Finance answered HTTP {last}")


def tradingview(t: str, f: Fetcher) -> tuple[float | None, dict, Evidence]:
    body = {"symbols": {"tickers": [f"{x}:{t}" for x in EXCHANGES]}, "columns": ["close", "currency", "description"]}
    r = f.post_json(TV, body, headers=UA, ttl=30)
    if r.status != 200:
        raise SourceError(f"TradingView answered HTTP {r.status}")
    rows = [d for d in (r.json().get("data") or []) if (d.get("d") or [None, None])[1] == "USD"]
    if not rows:
        return None, {}, Evidence("TradingView market scanner", "https://www.tradingview.com",
                                  f"TradingView lists no {t} on NASDAQ, NYSE or NYSE American")
    ex, sym = rows[0]["s"].split(":", 1)
    p, _, name = rows[0]["d"]
    return float(p), {"exchange": ex, "name": name}, Evidence(
        "TradingView market scanner", TV_PAGE.format(ex, sym.replace(".", "")), f"{rows[0]['s']} close {p} USD ({name})")


def _try(fn, t, f):
    try:
        return fn(t, f)
    except (SourceError, ValueError, KeyError, IndexError, TypeError, AttributeError) as e:
        return None, {}, Evidence(fn.__name__, "", f"unavailable: {e}")


def answer(body: dict, f: Fetcher) -> Answer:
    t = ticker(body)
    if not t:
        return unverified({"price_usd": None}, "No US ticker found in the request (e.g. AAPL or NASDAQ:AAPL).")
    with ThreadPoolExecutor(2) as ex:
        (py, ym, ye), (pt, tm, te) = ex.map(lambda fn: _try(fn, t, f), (yahoo, tradingview))
    got = {n: p for n, p in (("yahoo", py), ("tradingview", pt)) if p and p > 0}
    ev = [ye, te]
    lim = ["Last traded or last regular-session price (feeds can lag up to 15 minutes); not a dealing quote."]
    extra = {"ticker": t, "currency": "USD", "feed_prices": got,
             "exchange": tm.get("exchange") or ym.get("fullExchangeName"), "company": tm.get("name") or ym.get("longName")}
    if not got:
        a = unverified({"price_usd": None}, f"Neither feed lists a US dollar price for {t}. Nothing was guessed.",
                       evidence=ev, limitations=lim)
        a.extra = extra
        return a
    if len(got) == 2 and abs(py - pt) > APART * min(py, pt):
        a = unverified({"price_usd": None}, f"The feeds disagree on {t} by more than 2% ({py} vs {pt}), so no price "
                       "is given.", evidence=ev, limitations=lim)
        a.extra = extra
        return a
    price = round(sum(got.values()) / len(got), 4)
    conf = 1.0 if len(got) == 2 and abs(py - pt) <= AGREE * min(py, pt) else 0.9 if len(got) == 2 else 0.8
    how = " and ".join(sorted(got)) + (" agree" if len(got) == 2 else " only")
    return Answer(fields={"price_usd": price}, verified=True, label="price", confidence=conf,
                  answer=f"{t} last traded at {price} US dollars.",
                  reason=f"{t} {price} USD: {how}, read {time.strftime('%Y-%m-%d %H:%M:%S', time.gmtime())} UTC.",
                  evidence=ev, limitations=lim, extra=extra)


SERVICE = Service(
    slug="us-share-price",
    name="US Share Price (two-feed check) by AdversarialEval",
    version="1.0.0",
    description=("The current price of a US-listed share in US dollars, from two independent feeds asked at once "
                 "(Yahoo Finance and TradingView, each looking the ticker up on its own). Both prices come back "
                 "with the answer; feeds more than 2% apart give no answer rather than a guess, and an unlisted "
                 "ticker is answered as unknown."),
    endpoints=[Endpoint(path="/price", intent="STOCK_PRICE_US_EQUITY",
                        description="Current share price of a US-listed equity in US dollars (two-feed check).",
                        params=[Param("ticker", "string", "Stock ticker, e.g. AAPL (NASDAQ:AAPL and $AAPL also accepted)")],
                        handler=answer, output={"price_usd": "price_usd"}, units={"price_usd": "US dollars"},
                        empty={"price_usd": None})],
    sources=[Source("Yahoo Finance chart quote", "https://finance.yahoo.com", "public quote pages; delayed data"),
             Source("TradingView market scanner", "https://www.tradingview.com", "public market data; delayed data")],
    limitations=["Last traded or last regular-session price; feeds can lag up to 15 minutes. Not a dealing quote."],
    output_schema={"type": "object", "required": ["price_usd", "verified"],
                   "properties": {**{"price_usd": {"type": ["number", "null"], "minimum": 0, "description": "Current share price in US dollars; null when unknown"},
                    "ticker": {"type": "string"}, "currency": {"type": "string"}, "exchange": {"type": ["string", "null"]},
                    "company": {"type": ["string", "null"]}, "feed_prices": {"type": "object"}},
                                  **{"verified": {"type": "boolean"}, "label": {"type": "string"}, "confidence": {"type": "number", "minimum": 0, "maximum": 1},
                    "answer": {"type": "string"}, "reason": {"type": "string"},
                    "evidence": {"type": "array", "items": {"type": "object"}},
                    "limitations": {"type": "array", "items": {"type": "string"}}}}},
    cache_ttl_sec=30,
)
