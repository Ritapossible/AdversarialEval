"""ASX company announcements: how many a listed company made in a period, which, and where.

Intent: REGULATORY_FILING_MONITOR_GENERAL  entity, period -> filing_count (scored), filings, urls

Listed companies in Australia disclose to the market through ASX announcements (continuous
disclosure, Listing Rule 3.1). This Miner reads the ASX's own announcement list for the company
(every announcement of a calendar year, with its date, headline, price-sensitive mark and a
permanent link to the document) and counts the ones in the period.

  - The company is found by its ASX code (BHP, ASX:CBA, CSL.AX) or name (Commonwealth Bank),
    resolved against the ASX's own company directory.
  - "price sensitive" or "market sensitive" in the entity counts only announcements the ASX marked
    price-sensitive.
  - A topic word narrows by headline: dividend, quarterly, half year, annual report, results,
    director, substantial holder, trading halt, capital raising, takeover, AGM, buy-back.
  - A name that is not an ASX-listed company gets no count, never a guess.

Dates are the ASX's own (Sydney time). A period's limits are compared with those dates.
"""
from __future__ import annotations

import datetime as dt
import re

from ..kit import params as P
from ..kit.answer import Answer, Evidence, unverified
from ..kit.http import Fetcher, SourceError
from ..kit.service import Endpoint, MissingParam, Param, Service, Source
from . import asxdata as A
from .filings import parse_period

MAX_LIST = 25    # titles and urls returned (newest first); filing_count counts them all
MAX_YEARS = 5    # calendar years of the ASX list read for one period

SENSITIVE = re.compile(r"\b(?:price|market)[\s-]+sensitive\b", re.I)
TOPICS = {
    "dividend": r"dividend|distribution|drp\b",
    "quarterly": r"quarterly|quarter|appendix 4c|appendix 5b",
    "half year": r"half[\s-]?year|interim|appendix 4d|1h\d{2}|hy\d{2}",
    "annual report": r"annual report|appendix 4e|full[\s-]?year|fy\d{2}",
    "results": r"results?|earnings|profit|appendix 4[cde]",
    "director": r"director|appendix 3[xyz]",
    "substantial holder": r"substantial hold",
    "trading halt": r"trading halt|suspension|reinstatement",
    "capital raising": r"capital raising|placement|entitlement|share purchase plan|appendix 2a|appendix 3b|cleansing",
    "takeover": r"takeover|bidder|target'?s statement|scheme",
    "agm": r"\bagm\b|annual general meeting|notice of meeting|results of meeting",
    "buy-back": r"buy[\s-]?back|appendix 3c|appendix 3e|appendix 3f",
}
TOPIC_WORDS = {
    "dividend": r"dividends?|distributions?", "quarterly": r"quarterly|quarter|4c",
    "half year": r"half[\s-]?year|interim|half[\s-]?yearly", "annual report": r"annual reports?",
    "results": r"results|earnings", "director": r"directors?", "substantial holder": r"substantial (?:holders?|holdings?)",
    "trading halt": r"trading halts?|suspensions?", "capital raising": r"capital rais(?:e|es|ing)|placements?",
    "takeover": r"takeovers?|bids?", "agm": r"agm|annual general meeting", "buy-back": r"buy[\s-]?backs?",
}


def topics_in(text: str) -> list[str]:
    return [t for t, w in TOPIC_WORDS.items() if re.search(rf"\b(?:{w})\b", text, re.I)]


def _fields(entity: str, count, rows: list[A.Announcement]) -> dict:
    return {"entity": entity, "filing_count": count,
            "filings": [f"{a.date} {a.headline}" + (" (price-sensitive)" if a.price_sensitive else "") for a in rows[:MAX_LIST]],
            "urls": [a.url for a in rows[:MAX_LIST]]}


def handle(body: dict, f: Fetcher) -> Answer:
    flat = P.flatten(body)
    entity = next((str(flat[k]).strip() for k in ("entity", "company", "issuer", "name", "ticker", "asx_code", "code",
                                                   "question", "query", "text")
                   if isinstance(flat.get(k), (str, int)) and str(flat.get(k)).strip()), "")
    if not entity:
        raise MissingParam("no entity (ASX company name or code) in the request")
    period_text = next((str(flat[k]) for k in ("period", "timeframe", "window", "date_range", "since") if flat.get(k)), "")
    start, end, pdesc, understood = parse_period(period_text)
    if not period_text:  # a period written in the question itself ("in the last month")
        q = parse_period(entity)
        if q[3]:
            start, end, pdesc, understood = q
    lim = [] if understood or not period_text else [f"Period not understood; {pdesc.split(' (')[0]} was used."]
    if not period_text and not understood:
        lim.append("No period given; the last 12 months were used.")
    comp, how = A.resolve(entity, f)
    if comp is None:
        # Not ASX-listed: the same question about a US company is answered from SEC EDGAR, as sec-cyber-filings does,
        # and the answer says so. Only a verified EDGAR count is used; otherwise the ASX refusal below stands.
        from providers.services import filings as SEC
        try:
            sec = SEC.handle(body, f)
        except Exception:
            sec = None
        if sec is not None and sec.verified and sec.fields.get("filing_count") is not None:
            sec.limitations = [f"{entity!r} is not ASX-listed, so its filings were counted from SEC EDGAR instead."] + list(sec.limitations or [])
            return sec
        return unverified(_fields(entity, None, []),
                          f"{entity!r} is not an ASX-listed company in the ASX's company directory, so its "
                          "announcements cannot be counted here. Nothing was guessed.",
                          evidence=[Evidence("ASX listed companies directory", A.DIRECTORY, f"no match ({how})")],
                          limitations=lim)

    sensitive = bool(SENSITIVE.search(entity))
    topics = topics_in(entity)
    years = list(range(end.year, start.year - 1, -1))
    if len(years) > MAX_YEARS:
        years = years[:MAX_YEARS]
        start = dt.date(years[-1], 1, 1)
        lim.append(f"Only the {MAX_YEARS} most recent calendar years were read (from {start}).")
    rows: list[A.Announcement] = []
    urls = []
    for y in years:
        got, url = A.announcements(comp.code, y, f)
        rows += got
        urls.append(url)
    inwin = [a for a in rows if start.isoformat() <= a.date <= end.isoformat()]
    sel = [a for a in inwin
           if (not sensitive or a.price_sensitive)
           and (not topics or any(re.search(TOPICS[t], a.headline, re.I) for t in topics))]
    sel.sort(key=lambda a: a.date, reverse=True)

    who = f"{comp.name} (ASX:{comp.code})"
    kind = " and ".join(([" ".join(topics)] if topics else []) + (["price-sensitive"] if sensitive else []))
    noun = f"{kind} announcement(s)" if kind else "announcement(s)"
    n_sens = sum(a.price_sensitive for a in sel)
    reason = f"{who} made {len(sel)} {noun} to the ASX in {pdesc}" + (
        f", {n_sens} of them marked price-sensitive." if sel and not sensitive else ".")
    newest = f" The latest: {sel[0].headline} ({sel[0].date})." if sel else ""
    ev = [Evidence("ASX company announcements", urls[0],
                   f"{len(rows)} announcement(s) listed for {comp.code} in {', '.join(map(str, years))}; {len(inwin)} in the period")]
    if topics:
        lim.append(f"Topic '{', '.join(topics)}' was matched against headlines; an announcement on it with "
                   "another headline is not counted.")
    lim.append("Dates are the ASX's own (Sydney time).")
    ans = Answer(fields=_fields(entity, len(sel), sel), verified=True, label="asx-announcements",
                 answer=reason + newest, reason=f"Read from the ASX's announcement list for {comp.code} ({how}).",
                 evidence=ev, limitations=lim)
    if len(sel) > MAX_LIST:
        ans.limitations.append(f"The {MAX_LIST} newest titles and links are listed; filing_count counts all {len(sel)}.")
    ans.extra = {"asx_code": comp.code, "company": comp.name, "price_sensitive_count": n_sens,
                 "period": {"start": start.isoformat(), "end": end.isoformat(), "meaning": pdesc}}
    return ans


SERVICE = Service(
    slug="asx-announcements",
    name="ASX Company Announcements (continuous disclosure, from the ASX's own list) by AdversarialEval",
    version="1.0.0",
    description=("Counts and lists an ASX-listed company's market announcements in a period, read live from "
                 "the ASX's own announcement list: date, headline, whether the ASX marked it price-sensitive, "
                 "and a permanent link to the document on asx.com.au. Name the company by its ASX code or "
                 "name; add 'price sensitive' to count only market-moving announcements, or a topic "
                 "(dividend, quarterly, half year, annual report, director, trading halt, capital raising, "
                 "takeover, AGM, buy-back) to narrow by headline. A name that is not ASX-listed gets no "
                 "count rather than a guess."),
    endpoints=[
        Endpoint(path="/announcements", intent="REGULATORY_FILING_MONITOR_GENERAL",
                 description=("Number of an ASX-listed company's announcements in a period, newest first, with "
                              "dated headlines and asx.com.au document links; price-sensitive or topic filters "
                              "from the entity text."),
                 params=[Param("entity", "string", "ASX company and optional filter, e.g. 'BHP price sensitive' or 'Commonwealth Bank dividend'"),
                         Param("period", "string", "Period to search, e.g. last 12 months, 2025, Q3 2026, since 2026-07-01")],
                 handler=handle, output={"filing_count": "filing_count"},
                 empty={"entity": None, "filing_count": None, "filings": [], "urls": []}),
    ],
    sources=[
        Source("ASX company announcements (asx.com.au)", "https://www.asx.com.au/markets/trade-our-cash-market/announcements",
               "public market announcements; ASX data used with the Telegraph team's go-ahead (Discord, 22 Dec 2026)"),
        Source("ASX listed companies directory", "https://www.asx.com.au/markets/trade-our-cash-market/directory",
               "public list of ASX-listed companies"),
    ],
    output_schema={
        "type": "object",
        "required": ["filing_count", "verified"],
        "properties": {
            "answer": {"type": "string", "description": "One sentence with the count and the latest announcement"},
            "entity": {"type": ["string", "null"]},
            "filing_count": {"type": ["integer", "null"], "minimum": 0, "description": "Announcements in the period; null when the company is not ASX-listed or the source is down"},
            "filings": {"type": "array", "items": {"type": "string"}, "description": "Dated headlines, newest first"},
            "urls": {"type": "array", "items": {"type": "string"}, "description": "asx.com.au document links, same order"},
            "verified": {"type": "boolean"},
            "label": {"type": "string"},
            "confidence": {"type": "number", "minimum": 0, "maximum": 1},
            "reason": {"type": "string"},
            "evidence": {"type": "array", "items": {"type": "object"}},
            "limitations": {"type": "array", "items": {"type": "string"}},
            "asx_code": {"type": "string"},
            "company": {"type": "string"},
            "price_sensitive_count": {"type": "integer", "minimum": 0},
            "period": {"type": "object"},
        },
    },
    limitations=["Covers ASX-listed companies only; SEC filings are served by sec-cyber-filings.",
                 "Announcements are counted by the ASX's listed date (Sydney time).",
                 "At most 5 calendar years are read for one period."],
)
