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

import datetime as dt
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


# ---------------------------------------------------------------- /reaction (not registered)
# How a listed company's shares moved around a date (an incident, a disclosure): the close before
# it, the move on the day, the move after N trading days, and the same for the S&P/ASX 200 so the
# move against the market is visible. A market fact, never a cause: the answer says so.
YAHOO_HIST = ("https://query1.finance.yahoo.com/v8/finance/chart/{sym}?period1={p1}&period2={p2}"
              "&interval=1d&events=history")
INDEX = ("^AXJO", "S&P/ASX 200")
MAX_DAYS = 60


def closes(sym: str, start: dt.date, end: dt.date, f: Fetcher) -> tuple[list[tuple[str, float]], Evidence]:
    """Daily closes [(YYYY-MM-DD in Sydney, close)] between two dates, from Yahoo's chart history."""
    p1 = int(dt.datetime(start.year, start.month, start.day, tzinfo=dt.timezone.utc).timestamp())
    p2 = int(dt.datetime(end.year, end.month, end.day, tzinfo=dt.timezone.utc).timestamp()) + 86400
    url = YAHOO_HIST.format(sym=urllib.parse.quote(sym), p1=p1, p2=p2)
    ev = Evidence("Yahoo Finance daily closes", f"https://finance.yahoo.com/quote/{urllib.parse.quote(sym)}/history")
    r = f.get(url, headers=UA, ttl=3600)
    if r.status == 404:
        return [], ev  # Yahoo does not know the symbol
    if r.status != 200:
        raise SourceError(f"Yahoo history HTTP {r.status}")
    res = ((r.json() or {}).get("chart") or {}).get("result") or []
    if not res:
        return [], ev
    meta, ts = res[0].get("meta") or {}, res[0].get("timestamp") or []
    cl = (((res[0].get("indicators") or {}).get("quote") or [{}])[0]).get("close") or []
    off = int(meta.get("gmtoffset") or 36000)
    out = [(dt.datetime.fromtimestamp(t + off, dt.timezone.utc).date().isoformat(), round(float(c), 4))
           for t, c in zip(ts, cl) if isinstance(c, (int, float))]
    return out, ev


def _move(rows: list[tuple[str, float]], day: str, n: int) -> dict | None:
    before = [r for r in rows if r[0] < day]
    after = [r for r in rows if r[0] >= day]
    if not before or not after:
        return None
    base, first = before[-1], after[0]
    end = after[min(n, len(after)) - 1] if n > 0 else first
    pct = lambda a, b: round((b / a - 1) * 100, 2)
    return {"base_date": base[0], "base_close": base[1], "day_date": first[0], "day_close": first[1],
            "day_pct": pct(base[1], first[1]), "end_date": end[0], "end_close": end[1],
            "move_pct": pct(base[1], end[1]), "trading_days": after.index(end) + 1}


def _revenue(code: str, on: str, f: Fetcher) -> dict:
    """Annual revenue the company reported, from the ASX's own key statistics. With a date, the last
    financial year that ended before it (point-in-time); if none is on file, the earliest one, flagged."""
    from . import asxdata as A
    try:
        rows = A.company(code, "key-statistics", f).get("incomeStatement") or []
    except (SourceError, ValueError):
        return {}
    epoch = dt.date(1899, 12, 30)  # fPeriodEndDate is a spreadsheet day number
    rows = [dict(r, end=(epoch + dt.timedelta(days=int(r["fPeriodEndDate"]))).isoformat())
            for r in rows if isinstance(r.get("revenue"), (int, float)) and r.get("fPeriodEndDate")]
    if not rows:
        return {}
    rows.sort(key=lambda r: r["end"])
    before = [r for r in rows if not on or r["end"] < on]
    r = before[-1] if before else rows[0]
    return {"revenue_aud": r["revenue"], "revenue_period": r.get("period"), "revenue_year_end": r["end"],
            "revenue_currency": r.get("curCode") or "AUD", "net_income_aud": r.get("netIncome"),
            "revenue_reported_after_date": bool(on and not before),
            "revenue_source": f"https://www.asx.com.au/markets/company/{code.lower()}"}


def _reaction(body: dict, f: Fetcher) -> Answer:
    from . import asxdata as A
    empty = {"move_pct": None}
    code, how = asx_code(body), "code as given"
    if not code:
        name = next((str(body[k]) for k in ("company", "entity", "name", "organisation", "query", "question")
                     if isinstance(body.get(k), str) and body[k].strip()), "")
        if not name:
            raise MissingParam("no ASX code or company name in the request")
        co, how = A.resolve(name, f)
        # A bare code inside a longer name is not a listing: "VersaCold Holdings LLC" is not Lendlease (LLC).
        if co and how == f"code {co.code}" and name.strip().upper() != co.code:
            co = None
        # A listed name found inside a longer one must be most of it: "National Emergency Management
        # Agency" is not a company called "Agency". Short names people use (aliases) are kept.
        if co and how.startswith("name ") and how[5:] != co.name:
            pass  # matched an alias such as "medibank"
        elif co and how.startswith("name "):
            q = A.norm(name)
            hit = max((len(n) for n in A._names(co) if f" {n} " in f" {q} "), default=0)
            if hit < 0.6 * len(q):
                co = None
        if not co:
            return unverified(empty, f"{name!r} is not an ASX-listed company (not in the ASX directory).",
                              evidence=[Evidence("ASX listed companies directory",
                                                 "https://www.asx.com.au/markets/trade-our-cash-market/directory")])
        code = co.code
    try:
        co = A.directory(f).get(code)
    except (SourceError, ValueError):
        co = None
    try:  # the head office the company gives the ASX: places it on a map when no register address is known
        office = ((A.company(code, "about", f).get("addressContact") or {}).get("address") or "").strip() or None
    except (SourceError, ValueError):
        office = None
    raw = str(body.get("date") or "").strip()[:10]
    listing = {"asx_code": code, "found_by": how, "company": co.name if co else None,
               "industry": co.industry if co else None,
               "market_cap_aud": co.market_cap if co else None, "head_office": office,
               **_revenue(code, raw, f)}
    if not raw:  # who is listed and how large, without a date to measure from
        ans = unverified(empty, f"{code} ({listing['company'] or 'ASX-listed'}) is listed; give a date to measure a reaction.",
                         evidence=[Evidence("ASX listed companies directory",
                                            "https://www.asx.com.au/markets/trade-our-cash-market/directory")])
        ans.extra = listing
        return ans
    try:
        day = dt.date.fromisoformat(raw)
    except ValueError:
        raise MissingParam("the date must be YYYY-MM-DD")
    try:
        n = max(1, min(MAX_DAYS, int(body.get("days") or 5)))
    except (TypeError, ValueError):
        n = 5
    start, end = day - dt.timedelta(days=10), day + dt.timedelta(days=int(n * 1.6) + 7)
    try:
        rows, ev = closes(code + ".AX", start, end, f)
        idx, ev_i = closes(INDEX[0], start, end, f)
    except (SourceError, ValueError) as e:
        return unverified(empty, f"Yahoo's price history could not be read: {e}.")
    m = _move(rows, day.isoformat(), n)
    if not m:
        return unverified(empty, f"No ASX closes for {code} around {day}: not an ASX code, not listed then, or no trading after it.",
                          evidence=[ev])
    mi = _move(idx, day.isoformat(), n)
    lim = ["A share-price move is a market fact, not evidence of what caused it.",
           "Base is the close on the last trading day before the date; days count trading days from the date."]
    if m["trading_days"] < n:
        lim.append(f"Only {m['trading_days']} trading day(s) after the date have closed so far.")
    rel = round(m["move_pct"] - mi["move_pct"], 2) if mi else None
    extra = {**listing, "date": day.isoformat(), "days": n, **m,
             "index": INDEX[1], "index_move_pct": mi["move_pct"] if mi else None,
             "index_day_pct": mi["day_pct"] if mi else None, "relative_pct": rel}
    vs = f", {rel:+.2f} points against the {INDEX[1]}" if rel is not None else ""
    text = (f"{code} closed at {m['base_close']} AUD on {m['base_date']}; {m['day_pct']:+.2f}% on {m['day_date']} "
            f"and {m['move_pct']:+.2f}% after {m['trading_days']} trading day(s) (to {m['end_date']}){vs}.")
    return Answer(fields={"move_pct": m["move_pct"]}, verified=True, label="reaction", confidence=0.95,
                  answer=text, reason=text, evidence=[ev] + ([ev_i] if mi else []), limitations=lim, extra=extra)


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
        Endpoint(path="/reaction", intent="ASX_SHARE_REACTION",
                 description=("How an ASX company's shares moved around a date: the close before it, the move on "
                              "the day and after N trading days, and the S&P/ASX 200 over the same days. A market "
                              "fact, not a cause. Not part of the registered Miner."),
                 params=[Param("ticker", "string", "ASX code, or give company with a listed name", required=False),
                         Param("company", "string", "Listed company name, e.g. Woolworths Group", required=False),
                         Param("date", "string", "The date, YYYY-MM-DD (an incident or a disclosure); without it, the listing and market value only", required=False),
                         Param("days", "number", "Trading days to measure after the date (1 to 60, default 5)", required=False)],
                 handler=_reaction,
                 output={"move_pct": "move_pct"},
                 units={"move_pct": "percent"},
                 empty={"move_pct": None}),
    ],
    register=("STOCK_PRICE_ASX_EQUITY",),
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
