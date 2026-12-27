"""ASX company facts: market data and fundamentals of an ASX-listed company, beyond a single price.

Intent: FINANCIAL_DATA_GENERAL  asset -> asset, market_cap_usd, volume_24h_usd, metrics, as_of

Read live from the ASX's own research service (the data behind asx.com.au's company pages):
  - market capitalisation (AUD) and the day's traded volume, from the company quote;
  - P/E, EPS, dividend yield, the last dividend (amount, currency, franking, ex and pay dates),
    52-week range, shares on issue and ISIN, from the key statistics;
  - sector and industry group.
AUD figures are converted to US dollars at the ECB's daily reference rates (USD/EUR over AUD/EUR),
and the answer gives the rate and its date. The question's own metric (P/E, dividend, 52-week...)
is put first in `metrics`.

volume_24h_usd is the current (or last) session's traded shares times the last price: ASX trading
is one session a day, so it is the day's volume, not a rolling 24 hours, and the answer says so.
"""
from __future__ import annotations

import re
import time

from ..kit import params as P
from ..kit.answer import Answer, Evidence, unverified
from ..kit.http import Fetcher, SourceError
from ..kit.service import Endpoint, MissingParam, Param, Service, Source
from . import asxdata as A
from . import cryptofacts as C

# The metric each question word asks for, in the order metrics are listed when none is asked.
ASKED = [
    ("pe", r"p\s*/\s*e|pe ratio|price[\s-]to[\s-]earnings|earnings multiple"),
    ("eps", r"\beps\b|earnings per share"),
    ("yield", r"dividend yield|\byield\b"),
    ("dividend", r"dividend|franking|ex[\s-]?date|record date|pay(?:ment)? date"),
    ("range", r"52[\s-]?week|year high|year low|range"),
    ("shares", r"shares on issue|shares outstanding|share count|number of shares"),
    ("isin", r"\bisin\b"),
    ("sector", r"sector|industry"),
]


def _num(x) -> float | None:
    return float(x) if isinstance(x, (int, float)) and not isinstance(x, bool) else None


def _money(x: float) -> str:
    for unit, div in (("trillion", 1e12), ("billion", 1e9), ("million", 1e6)):
        if abs(x) >= div:
            return f"{x / div:,.2f} {unit}"
    return f"{x:,.0f}"


def metrics(head: dict, ks: dict, asked: list[str]) -> tuple[str, list[str]]:
    """The other figures, as written: the asked ones first. Returns (text, keys shown)."""
    rep = ks.get("currency") or "AUD"
    parts: dict[str, str] = {}
    if (v := _num(ks.get("priceEarningsRatio"))) is not None:
        parts["pe"] = f"P/E {v:.2f}"
    if (v := _num(ks.get("earningsPerShare"))) is not None:
        parts["eps"] = f"EPS {v:.4g} {rep} (reporting currency)"
    if (v := _num(ks.get("yieldAnnual"))) is not None:
        parts["yield"] = f"dividend yield {v:.2f}%"
    if (v := _num(ks.get("dividend"))) is not None:
        d = f"last dividend {v:.4g} {ks.get('dividendCurrency') or rep}"
        if (fr := _num(ks.get("frankingPercent"))) is not None:
            d += f", {fr:.0f}% franked"
        if ks.get("dateExDate"):
            d += f", ex-date {ks['dateExDate']}"
        if ks.get("datePayDate"):
            d += f", paid {ks['datePayDate']}"
        parts["dividend"] = d
    lo, hi = _num(ks.get("priceFiftyTwoWeekLow")), _num(ks.get("priceFiftyTwoWeekHigh"))
    if lo is not None and hi is not None:
        parts["range"] = f"52-week range {lo:.2f} to {hi:.2f} AUD"
    if (v := _num(ks.get("numOfShares"))) is not None:
        parts["shares"] = f"shares on issue {v:,.0f}"
    if ks.get("isin"):
        parts["isin"] = f"ISIN {ks['isin']}"
    if head.get("industryGroup") or head.get("sector"):
        parts["sector"] = f"sector {head.get('sector') or head.get('industryGroup')}"
    order = [k for k in asked if k in parts] + [k for k, _ in ASKED if k in parts and k not in asked]
    return "; ".join(parts[k] for k in order), order


def handle(body: dict, f: Fetcher) -> Answer:
    flat = P.flatten(body)
    text = next((str(flat[k]).strip() for k in ("asset", "company", "ticker", "symbol", "code", "entity", "name",
                                                 "question", "query", "text")
                 if isinstance(flat.get(k), (str, int)) and str(flat.get(k)).strip()), "")
    if not text:
        raise MissingParam("no asset (ASX company name or code) in the request")
    whole = " ".join(str(v) for v in flat.values() if isinstance(v, str))
    asked = [k for k, rx in ASKED if re.search(rx, whole, re.I)]
    empty = {"asset": text, "market_cap_usd": None, "volume_24h_usd": None, "metrics": None, "as_of": None}
    # Which register answers: a crypto asset named exactly beats the ASX; a bare ticker that is both a
    # top-100 coin's symbol and an ASX code ("BTC", "SOL") is the coin, unless the question says ASX.
    says_asx = bool(re.search(r"\bASX\b", whole))
    hit, why = None, ""
    if not says_asx:
        try:
            hit, why = C.find(text, f)
        except (SourceError, ValueError) as e:
            why = f"CoinGecko could not be read ({e})"
    comp, how = (None, "the question names a crypto asset") if hit and why == "exact name" else A.resolve(text, f)
    if hit and comp is not None and why == "ticker symbol" and (not how.startswith("code") or hit["market_cap_rank"] > 100
                                                               or C.wants_crypto(whole) is False and len(text) > 6):
        hit = None  # the ASX company was named, or the coin is too small to outrank a listed code
    if hit and (comp is None or why in ("exact name", "ticker symbol")):
        try:
            ans = C.answer(hit, why, f, asked)
            if ans:
                return ans
        except (SourceError, ValueError) as e:
            why = f"CoinGecko could not be read ({e})"
    if comp is None:
        return unverified(empty, f"{text!r} is neither an ASX-listed company nor a crypto asset in CoinGecko's "
                          f"top {C.MAX_RANK}; this Miner covers those only. Nothing was guessed.",
                          evidence=[Evidence("ASX listed companies directory", A.DIRECTORY, f"no match ({how})"),
                                    Evidence("CoinGecko coin list", "https://www.coingecko.com", why or "no match")])
    head = A.company(comp.code, "header", f)
    if not head:
        return unverified(empty, f"The ASX has no quote for {comp.code} just now (suspended or delisted?). Nothing was guessed.")
    ks = A.company(comp.code, "key-statistics", f)
    as_of = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
    page = A.COMPANY_PAGE.format(code=comp.code.lower())
    ev = [Evidence("ASX company quote and key statistics", page,
                   f"{comp.code}: market cap {head.get('marketCap')} AUD, last {head.get('priceLast')} AUD, volume {head.get('volume')}")]
    lim = ["ASX quotes on public pages are delayed about 20 minutes; outside trading hours they are the last session's.",
           "volume_24h_usd is the current (or last) trading session's volume times the last price: the ASX trades one "
           "session a day, so it is the day's volume, not a rolling 24 hours."]

    cap_aud, price, vol = _num(head.get("marketCap")), _num(head.get("priceLast")), _num(head.get("volume"))
    try:
        rate, day, ev_fx = A.aud_usd(f)
        ev.append(ev_fx)
    except (SourceError, ValueError) as e:
        rate, day = None, None
        lim.append(f"The ECB reference rate could not be read ({e}), so the USD figures are null; AUD figures are in metrics.")
    cap_usd = round(cap_aud * rate) if cap_aud is not None and rate else None
    vol_usd = round(vol * price * rate) if vol is not None and price is not None and rate else None
    mtext, shown = metrics(head, ks, asked)
    aud_bits = []
    if cap_aud is not None:
        aud_bits.append(f"market cap {_money(cap_aud)} AUD")
    if price is not None:
        aud_bits.append(f"last price {price:.4g} AUD")
    if vol is not None:
        aud_bits.append(f"volume today {vol:,.0f} shares")
    mtext = "; ".join(x for x in [mtext] + aud_bits if x)
    if rate:
        mtext += f"; USD at the ECB rate of {day}: 1 AUD = {rate:.4f} USD"
    missing = [k for k in asked if k not in shown]
    if missing:
        lim.append(f"Not published for {comp.code} by the ASX: {', '.join(missing)}.")
    if "dividend" in asked and re.search(r"\b(next|upcoming|coming)\b", whole, re.I):
        lim.append("The ASX key statistics give the latest declared dividend; a later one, once declared, "
                   "appears first in the company's ASX announcements.")
    if not ks:
        lim.append("The ASX key statistics were not available; only quote figures are given.")

    who = f"{comp.name} (ASX:{comp.code})"
    n_asked = len([k for k in asked if k in shown])
    first = "; ".join(mtext.split("; ")[:n_asked]) if n_asked else None
    sent = f"{who}: market cap {_money(cap_usd)} USD" if cap_usd else f"{who}: market cap {_money(cap_aud)} AUD" if cap_aud else who
    if vol_usd:
        sent += f", traded {_money(vol_usd)} USD today"
    if first:
        sent += f"; {first}"
    sent += "."
    return Answer(fields={"asset": f"{comp.name} (ASX:{comp.code})", "market_cap_usd": cap_usd, "volume_24h_usd": vol_usd,
                          "metrics": mtext, "as_of": as_of},
                  verified=cap_usd is not None, label="asx-company-facts", confidence=1.0 if cap_usd else 0.5,
                  answer=sent, reason=f"Read from the ASX's company quote and key statistics for {comp.code} ({how}).",
                  evidence=ev, limitations=lim,
                  extra={"asx_code": comp.code, "industry": comp.industry or None, **_revenue_for(comp.code, body, f)})


def _revenue_for(code: str, body: dict, f: Fetcher) -> dict:
    """Reported annual revenue, for callers that size an outage (Cascade's Follow the money). With
    `on` (YYYY-MM-DD) the last financial year that ended before that day is used, for replay."""
    from .asxquote import _revenue
    on = str(body.get("on") or body.get("as_of_date") or "")[:10]
    return _revenue(code, on if re.fullmatch(r"\d{4}-\d{2}-\d{2}", on) else "", f)


SERVICE = Service(
    slug="asx-company-facts",
    name="ASX Company Facts (market cap, volume, P/E, dividends, from the ASX) by AdversarialEval",
    version="1.1.0",
    description=("Market data and fundamentals of an ASX-listed company, read live from the ASX's own research "
                 "service: market capitalisation and today's traded value in US dollars (converted at the ECB's "
                 "daily reference rate, stated in the answer), plus P/E, EPS, dividend yield, the last dividend "
                 "with franking and dates, 52-week range, shares on issue, ISIN and sector. The figure the "
                 "question asks for comes first. Name the company by ASX code or name. Crypto assets in "
                 "CoinGecko's top 300 (named exactly, by name or ticker) get market cap and 24-hour volume in USD "
                 "from CoinGecko. Anything else gets null figures, never a guess."),
    endpoints=[
        Endpoint(path="/facts", intent="FINANCIAL_DATA_GENERAL",
                 description=("Market cap and daily traded value in USD, with P/E, EPS, dividend, 52-week range "
                              "and other ASX figures, for one ASX-listed company."),
                 params=[Param("asset", "string", "ASX company name or code, e.g. BHP, Commonwealth Bank, ASX:CSL")],
                 handler=handle, output={"market_cap_usd": "market_cap_usd", "volume_24h_usd": "volume_24h_usd"},
                 units={"market_cap_usd": "USD", "volume_24h_usd": "USD"},
                 empty={"asset": None, "market_cap_usd": None, "volume_24h_usd": None, "metrics": None, "as_of": None}),
    ],
    sources=[
        Source("ASX company quote and key statistics (asx.com.au)", "https://www.asx.com.au",
               "public delayed market data; ASX data used with the Telegraph team's go-ahead (Discord, 22 Dec 2026)"),
        Source("ASX listed companies directory", "https://www.asx.com.au/markets/trade-our-cash-market/directory",
               "public list of ASX-listed companies"),
        Source("ECB euro foreign exchange reference rates", A.ECB_PAGE, "public; ECB reference rates, for information"),
        Source("CoinGecko public API (crypto market data)", "https://www.coingecko.com",
               "public API, data provided by CoinGecko, attribution given in every crypto answer"),
    ],
    output_schema={
        "type": "object",
        "required": ["market_cap_usd", "verified"],
        "properties": {
            "answer": {"type": "string", "description": "One sentence with the market cap, traded value and the asked figure"},
            "asset": {"type": ["string", "null"]},
            "market_cap_usd": {"type": ["number", "null"], "minimum": 0, "description": "Market capitalisation in US dollars; null when unknown"},
            "volume_24h_usd": {"type": ["number", "null"], "minimum": 0, "description": "The day's traded value in US dollars"},
            "metrics": {"type": ["string", "null"]},
            "as_of": {"type": ["string", "null"]},
            "verified": {"type": "boolean"},
            "label": {"type": "string"},
            "confidence": {"type": "number", "minimum": 0, "maximum": 1},
            "reason": {"type": "string"},
            "evidence": {"type": "array", "items": {"type": "object"}},
            "limitations": {"type": "array", "items": {"type": "string"}},
            "asx_code": {"type": "string"},
            "industry": {"type": ["string", "null"]},
            "coingecko_id": {"type": "string"},
            "matched_by": {"type": "string"},
        },
    },
    limitations=["ASX-listed companies and CoinGecko's top 300 crypto assets only; ASX prices delayed about 20 minutes.",
                 "USD figures use the ECB's daily reference rate, not a live rate.",
                 "Fundamentals are as the ASX publishes them; financials may be in the company's reporting currency (stated)."],
)
