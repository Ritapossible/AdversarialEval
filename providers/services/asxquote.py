"""ASX share price: the last traded price of an ASX-listed security, in Australian dollars.

Intent:
  /price  STOCK_PRICE_ASX_EQUITY   price_aud: last traded price on the ASX, AUD

The rule:
  1. The exchange's own quote, from the service behind asx.com.au's company pages (priceLast).
  2. Yahoo Finance's chart quote for <CODE>.AX is asked too, as an independent check. Within
     0.5% of each other: verified, confidence 1.0. Further apart (a trade between the two reads,
     or one feed lagging): the exchange's price is answered, both prices are returned, and
     confidence drops to 0.7.
  3. If the exchange's service is down, Yahoo's price is answered with confidence 0.6 and the
     answer says so. If neither knows the code, the price is null: never a guess.

ASX prices on these public pages are delayed (about 20 minutes during trading). Outside trading
hours the last price is the previous session's close.
"""
from __future__ import annotations

import re
import urllib.parse

from ..kit.answer import Answer, Evidence, unverified
from ..kit.http import Fetcher, SourceError
from ..kit.service import Endpoint, MissingParam, Param, Service, Source

ASX_API = "https://asx.api.markitdigital.com/asx-research/1.0/companies/{}/header"
ASX_PAGE = "https://www.asx.com.au/markets/trade-our-cash-market/overview/equities/{}"
YAHOO_API = "https://query1.finance.yahoo.com/v8/finance/chart/{}.AX?interval=1d&range=1d"
YAHOO_PAGE = "https://finance.yahoo.com/quote/{}.AX"
AGREE = 0.005  # 0.5%: inside the intent's 1% tolerance
UA = {"User-Agent": "Mozilla/5.0 (compatible; adversarialeval-providers/0.1)"}

CODE = r"[A-Z0-9]{2,6}"
# Names people use for the largest ASX companies; anything else is asked by its code.
NAMES = {
    "bhp": "BHP", "commonwealth bank": "CBA", "commbank": "CBA", "csl": "CSL",
    "national australia bank": "NAB", "westpac": "WBC", "anz": "ANZ", "macquarie": "MQG",
    "wesfarmers": "WES", "woolworths": "WOW", "fortescue": "FMG", "rio tinto": "RIO",
    "telstra": "TLS", "woodside": "WDS", "goodman": "GMG", "transurban": "TCL",
    "coles": "COL", "qantas": "QAN", "wisetech": "WTC", "xero": "XRO", "a2 milk": "A2M",
}
STOP = {"ASX", "AUD", "THE", "OF", "ON", "IN", "WHAT", "IS", "PRICE", "SHARE", "CURRENT", "STOCK", "USD", "AU"}


def asx_code(body: dict) -> str | None:
    """The ASX code in a request: a ticker field, 'ASX:BHP', 'BHP.AX', or a question naming one."""
    for k in ("ticker", "symbol", "code", "asx_code", "stock"):
        v = body.get(k)
        if isinstance(v, str) and v.strip():
            m = re.fullmatch(rf"(?:ASX[:\s]+)?({CODE})(?:\.AX)?", v.strip().upper())
            if m:
                return m.group(1)
    text = " ".join(str(v) for v in body.values() if isinstance(v, str))
    m = re.search(rf"\bASX\s*:\s*({CODE})\b|\b({CODE})\.AX\b", text, re.I)
    if m:
        return (m.group(1) or m.group(2)).upper()
    m = re.search(rf"\b(?:price of|for|of)\s+\(?({CODE})\)?(?=[\s,?.)]|$)", text)
    if m and m.group(1) not in STOP:
        return m.group(1)
    m = re.search(rf"\(({CODE})\)", text)
    if m and m.group(1) not in STOP:
        return m.group(1)
    low = text.lower()
    for name, code in NAMES.items():
        if re.search(rf"\b{re.escape(name)}\b", low):
            return code
    return None


def asx_quote(code: str, f: Fetcher) -> tuple[float | None, str | None, Evidence]:
    ev = Evidence("ASX company quote (asx.com.au)", ASX_PAGE.format(code.lower()))
    r = f.get(ASX_API.format(urllib.parse.quote(code)), headers=UA, ttl=60)
    if r.status in (400, 404):
        ev.detail = "code not found on the ASX"
        return None, None, ev
    if r.status != 200:
        raise SourceError(f"ASX quote answered HTTP {r.status}")
    d = (r.json() or {}).get("data") or {}
    price = d.get("priceLast")
    if not isinstance(price, (int, float)) or price <= 0:
        ev.detail = f"{d.get('displayName') or code}: no last price"
        return None, d.get("displayName"), ev
    price = round(float(price), 4)
    ev.detail = f"{d.get('displayName') or code}: last {price} AUD"
    return price, d.get("displayName"), ev


def yahoo_quote(code: str, f: Fetcher) -> tuple[float | None, int | None, Evidence]:
    ev = Evidence("Yahoo Finance chart quote", YAHOO_PAGE.format(code))
    r = f.get(YAHOO_API.format(urllib.parse.quote(code)), headers=UA, ttl=60)
    if r.status != 200:
        ev.detail = f"HTTP {r.status}"
        return None, None, ev
    res = ((r.json() or {}).get("chart") or {}).get("result") or []
    meta = res[0].get("meta") if res else None
    if not meta or meta.get("currency") != "AUD" or meta.get("exchangeName") != "ASX":
        ev.detail = "no ASX quote in AUD"
        return None, None, ev
    price = meta.get("regularMarketPrice")
    if not isinstance(price, (int, float)) or price <= 0:
        return None, None, ev
    price = round(float(price), 4)
    ev.detail = f"{meta.get('symbol')}: {price} AUD"
    return price, meta.get("regularMarketTime"), ev


def _answer(code: str, f: Fetcher) -> Answer:
    empty = {"price_aud": None}
    try:
        p_asx, name, ev_asx = asx_quote(code, f)
        asx_down = None
    except (SourceError, ValueError) as e:
        p_asx, name, ev_asx, asx_down = None, None, None, str(e)
    try:
        p_y, t_y, ev_y = yahoo_quote(code, f)
    except (SourceError, ValueError):
        p_y, t_y, ev_y = None, None, None
    evidence = [e for e in (ev_asx, ev_y) if e]
    extra = {"asx_code": code, "company": name, "currency": "AUD",
             "asx_price": p_asx, "yahoo_price": p_y}
    lim = ["ASX prices on public pages are delayed about 20 minutes; outside trading hours the last "
           "price is the previous session's close."]
    if p_asx is None and p_y is None:
        why = (f"The ASX quote service could not be reached ({asx_down}) and Yahoo has no ASX quote for {code}."
               if asx_down else f"{code} is not a listed ASX code (neither the ASX nor Yahoo knows it).")
        return unverified(empty, why, evidence=evidence, limitations=lim)
    if p_asx is not None:
        price, src = p_asx, "asx"
        if p_y is None:
            conf, how = 0.9, "from the ASX; Yahoo had no quote to compare"
        elif abs(p_asx - p_y) <= AGREE * p_asx:
            conf, how = 1.0, f"from the ASX, matching Yahoo ({p_y})"
        else:
            conf, how = 0.7, f"from the ASX; Yahoo shows {p_y}, a gap of {abs(p_asx - p_y) / p_asx:.1%}"
            lim.append("The two sources differ by more than 0.5%: a trade between the two reads, or one feed lags.")
    else:
        price, src, conf = p_y, "yahoo", 0.6
        how = f"from Yahoo, because the ASX quote service could not be reached ({asx_down})"
        lim.append("The exchange's own quote was unavailable; this is Yahoo Finance's price.")
    extra.update({"price_source": src, "yahoo_market_time": t_y})
    who = name or code
    return Answer(fields={"price_aud": price}, verified=True, label="price", confidence=conf,
                  answer=f"The last traded price of {who} ({code}) on the ASX is {price} Australian dollars.",
                  reason=f"{code}: last price {price} AUD, {how}.",
                  evidence=evidence, limitations=lim, extra=extra)


def _code(body: dict) -> str:
    code = asx_code(body)
    if not code:
        raise MissingParam("no ASX code in the request (e.g. BHP, ASX:CBA or CSL.AX)")
    return code


SERVICE = Service(
    slug="asx-share-price",
    name="ASX Share Price (exchange quote, Yahoo cross-check) by AdversarialEval",
    version="1.0.0",
    description=("The current share price of an ASX-listed security in Australian dollars: the last "
                 "traded price from the exchange's own quote service (behind asx.com.au), checked "
                 "against Yahoo Finance's quote. The answer says which source it used and how far the "
                 "two agree. Prices are delayed about 20 minutes; an unknown code is null, never a guess."),
    endpoints=[
        Endpoint(path="/price", intent="STOCK_PRICE_ASX_EQUITY",
                 description=("Last traded price in Australian dollars of one ASX code (BHP, CBA, CSL...), "
                              "from the ASX's own quote, cross-checked with Yahoo Finance."),
                 params=[Param("ticker", "string", "ASX code, e.g. BHP (ASX:BHP and BHP.AX also accepted)")],
                 handler=lambda b, f: _answer(_code(b), f),
                 output={"price_aud": "price_aud"},
                 units={"price_aud": "Australian dollars"},
                 empty={"price_aud": None}),
    ],
    sources=[
        Source("ASX company quote (asx.com.au)", "https://www.asx.com.au",
               "public delayed quote; used with the Telegraph team's go-ahead (Discord, 22 Dec 2026)"),
        Source("Yahoo Finance chart quote", "https://finance.yahoo.com",
               "public delayed quote, used only as a cross-check"),
    ],
    output_schema={
        "type": "object",
        "required": ["price_aud", "verified"],
        "properties": {
            "answer": {"type": "string", "description": "One sentence with the price"},
            "price_aud": {"type": ["number", "null"], "description": "Last traded price on the ASX, in Australian dollars; null when unknown"},
            "verified": {"type": "boolean"},
            "label": {"type": "string"},
            "confidence": {"type": "number", "minimum": 0, "maximum": 1},
            "reason": {"type": "string"},
            "asx_code": {"type": "string"},
            "company": {"type": ["string", "null"]},
            "currency": {"type": "string", "enum": ["AUD"]},
            "price_source": {"type": "string", "enum": ["asx", "yahoo"]},
            "evidence": {"type": "array", "items": {"type": "object"}},
            "limitations": {"type": "array", "items": {"type": "string"}},
        },
    },
    limitations=["Prices are delayed about 20 minutes and cached for 60 seconds.",
                 "Only ASX-listed codes; the price is the last trade, not bid or ask."],
)
