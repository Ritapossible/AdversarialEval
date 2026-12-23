"""Regulatory Filings (SEC EDGAR, cyber-incident aware): how many filings, which, and where.

Intent: REGULATORY_FILING_MONITOR_GENERAL  entity, period -> filing_count (scored), filings, urls

Three ways to answer, chosen from the entity text:

  1. A company (name, ticker or CIK) that files with the SEC: its filings in the period, read from
     EDGAR's submissions API. A form word in the entity ("Apple 10-K") narrows to that form.
  2. A company plus a cyber word ("UnitedHealth cybersecurity incident"): only its cyber-incident
     disclosures. That is 8-K filings that report Item 1.05 (Material Cybersecurity Incidents,
     from EDGAR's own item list) plus 8-K and 6-K filings whose text says "cybersecurity incident"
     (EDGAR full-text search), each labelled with how it was found. The yearly 10-K Item 1C
     (cyber risk management, required of every company) is not an incident and is not counted.
     A cyber concern with no company counts Item 1.05 filings across the market.
  3. Anything else (a product or concern): Federal Register documents that mention it in the
     period, from the Federal Register API. The answer says that is what was counted.

A name that looks like a company (Ltd, Group, plc...) but is not an SEC filer is not counted
against the Federal Register: the answer says it is not an SEC filer and abstains, because
other regulators (ASX, ASIC, Companies House) are not covered.

SEC asks automated clients to declare a contact in the User-Agent and stay under 10 requests a
second. Both are kept: SEC_CONTACT sets the address, lookups are cached, and every request to a
sec.gov host goes through one shared pacer (8 a second per server instance, kit.http.PACER).
"""
from __future__ import annotations

import calendar
import datetime as dt
import os
import re
import urllib.parse
from concurrent.futures import ThreadPoolExecutor

from ..kit import params as P
from ..kit.answer import Answer, Evidence, unverified
from ..kit.http import PACER, Fetcher, SourceError
from ..kit.service import Endpoint, MissingParam, Param, Service, Source

# SEC answers only clients whose User-Agent names a reachable contact (it refuses no-reply
# addresses). The address is set by the operator in the host's environment, never committed.
SEC_CONTACT = os.environ.get("SEC_CONTACT", "").strip()
SEC_HEADERS = {"User-Agent": f"AdversarialEval providers {SEC_CONTACT}", "Accept": "application/json"}
TICKERS = "https://www.sec.gov/files/company_tickers.json"
SUBMISSIONS = "https://data.sec.gov/submissions/CIK{cik:010d}.json"
SUBMISSIONS_PAGE = "https://data.sec.gov/submissions/{name}"
FTS = "https://efts.sec.gov/LATEST/search-index?{query}"
ARCHIVE = "https://www.sec.gov/Archives/edgar/data/{cik}/{acc}/{doc}"
FILING_INDEX = "https://www.sec.gov/cgi-bin/browse-edgar?action=getcompany&CIK={cik:010d}&type={form}&dateb=&owner=include&count=40"
FEDREG = "https://www.federalregister.gov/api/v1/documents.json?{query}"
MAX_LIST = 25           # titles and urls returned (newest first); filing_count counts them all
MAX_OLD_PAGES = 3       # older submission pages read for long periods
MAX_FTS_PAGES = 5       # 100 hits a page
SEC_PER_SECOND = 8.0    # SEC's fair-access limit is 10 a second; keep a margin
PACER.limit("sec.gov", SEC_PER_SECOND)

CYBER = re.compile(r"\b(cyber[\s-]?(?:security)?(?:\s+(?:incident|attack|breach|event)s?)?|data\s+breach(?:es)?|"
                   r"ransomware|hack(?:ed|ing)?|breach(?:es)?|intrusion|unauthori[sz]ed\s+access|"
                   r"item\s+1\.05|security\s+incidents?)\b", re.I)
FORMS = ("10-K", "10-Q", "8-K", "20-F", "40-F", "6-K", "S-1", "S-3", "S-4", "S-8", "F-1", "DEF 14A", "424B",
         "11-K", "13F-HR", "SC 13D", "SC 13G", "SD", "10-K/A", "10-Q/A", "8-K/A", "20-F/A", "6-K/A", "N-CSR", "4", "3", "5")
FORM_RE = re.compile(r"(?<![\w-])(" + "|".join(re.escape(f) for f in sorted(FORMS, key=len, reverse=True)) + r")(?![\w-])", re.I)
COMPANY_WORDS = re.compile(r"\b(inc|incorporated|corp|corporation|co|company|ltd|limited|plc|llc|lp|l\.p|group|"
                           r"holdings?|sa|s\.a|nv|n\.v|ag|se|asa|ab|oyj|spa|s\.p\.a|pty|bhd|kk|gmbh|trust|bancorp|"
                           r"technologies|systems|international|industries|enterprises|partners)\b\.?", re.I)
FILLER = re.compile(r"\b(material|incidents?|events?|attacks?|filings?|filed|reports?|disclosures?|disclosed|statutory|regulatory|sec|edgar|form|forms|"
                    r"by|of|for|from|at|on|about|the|a|an|any|all|new|recent|latest|published|issuer|company)\b", re.I)


# ---------------------------------------------------------------- period

UNITS = {"day": 1, "week": 7, "month": 30.4375, "year": 365.25, "quarter": 91.3125}
WORD_N = {"one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7, "eight": 8, "nine": 9,
          "ten": 10, "eleven": 11, "twelve": 12, "eighteen": 18, "twenty-four": 24, "thirty": 30, "ninety": 90}
MONTHS = {m.lower(): i for i, m in enumerate(calendar.month_name) if m}
MONTHS.update({m.lower(): i for i, m in enumerate(calendar.month_abbr) if m})


def _date(s: str) -> dt.date | None:
    s = s.strip().rstrip(".,")
    for fmt in ("%Y-%m-%d", "%Y/%m/%d", "%d/%m/%Y", "%d %B %Y", "%d %b %Y", "%B %d %Y", "%b %d %Y", "%B %d, %Y", "%b %d, %Y"):
        try:
            return dt.datetime.strptime(s, fmt).date()
        except ValueError:
            pass
    m = re.fullmatch(r"(\d{4})", s)
    if m:
        return dt.date(int(m.group(1)), 1, 1)
    m = re.fullmatch(r"([a-z]+)\s+(\d{4})", s.lower())
    if m and m.group(1) in MONTHS:
        return dt.date(int(m.group(2)), MONTHS[m.group(1)], 1)
    return None


def _end_of(s: str, start: dt.date) -> dt.date:
    """The last day a bare year or month means ("2024" -> 31 Dec)."""
    s = s.strip().lower()
    if re.fullmatch(r"\d{4}", s):
        return dt.date(start.year, 12, 31)
    if re.fullmatch(r"[a-z]+\s+\d{4}", s):
        return dt.date(start.year, start.month, calendar.monthrange(start.year, start.month)[1])
    return start


def parse_period(text: str, today: dt.date | None = None) -> tuple[dt.date, dt.date, str, bool]:
    """(start, end, plain description, understood). Unknown text falls back to the last 12 months."""
    today = today or dt.datetime.now(dt.timezone.utc).date()
    t = re.sub(r"\s+", " ", (text or "").strip().lower())
    t = re.sub(r"\b(the|in|during|within|over|of)\b", " ", t)
    t = re.sub(r"\s+", " ", t).strip()
    if not t:
        return today - dt.timedelta(days=365), today, "the last 12 months (no period given)", False
    for w, n in WORD_N.items():
        t = re.sub(rf"\b{w}\b", str(n), t)
    m = re.search(r"(?:last|past|previous|prior|trailing)\s+(\d+)\s*(day|week|month|quarter|year)s?", t) or \
        re.search(r"^(\d+)\s*(day|week|month|quarter|year)s?(?:\s+ago)?$", t)
    if m:
        n, unit = int(m.group(1)), m.group(2)
        if unit == "month":
            y, mo = today.year, today.month - n
            while mo <= 0:
                y, mo = y - 1, mo + 12
            start = dt.date(y, mo, min(today.day, calendar.monthrange(y, mo)[1]))
        elif unit == "year":
            start = today.replace(year=today.year - n) if not (today.month == 2 and today.day == 29) else dt.date(today.year - n, 2, 28)
        else:
            start = today - dt.timedelta(days=round(n * UNITS[unit]))
        return start, today, f"the last {n} {unit}{'s' if n != 1 else ''} ({start} to {today})", True
    m = re.search(r"(?:last|past|previous|prior|trailing)\s+(day|week|month|quarter|year)\b", t)
    if m:
        return parse_period(f"last 1 {m.group(1)}", today)
    if re.search(r"\b(ytd|year to date|this year|so far this year)\b", t):
        start = dt.date(today.year, 1, 1)
        return start, today, f"this year to date ({start} to {today})", True
    if re.search(r"\b(this month|month to date|mtd)\b", t):
        start = today.replace(day=1)
        return start, today, f"this month to date ({start} to {today})", True
    if re.search(r"\btoday\b", t):
        return today, today, f"today ({today})", True
    m = re.search(r"\bq([1-4])\s*(?:fy)?\s*(\d{4})\b", t) or re.search(r"\b(\d{4})\s*q([1-4])\b", t)
    if m:
        a, b = m.groups()
        q, y = (int(a), int(b)) if len(a) == 1 else (int(b), int(a))
        start = dt.date(y, 3 * q - 2, 1)
        end = dt.date(y, 3 * q, calendar.monthrange(y, 3 * q)[1])
        return start, min(end, today), f"Q{q} {y} ({start} to {end})", True
    m = re.fullmatch(r"(\d{4})\s*(?:-|–|to|through)\s*(\d{4})", t)
    if m:
        a, b = sorted((int(m.group(1)), int(m.group(2))))
        start, end = dt.date(a, 1, 1), dt.date(b, 12, 31)
        return start, min(end, today), f"calendar {a} to {b} ({start} to {end})", True
    m = re.search(r"(?:between|from)?\s*(.+?)\s+(?:to|and|until|through|-|–)\s+(.+)", t)
    if m and (a := _date(m.group(1))) and (b := _date(m.group(2))):
        b = _end_of(m.group(2), b)
        a, b = min(a, b), max(a, b)
        return a, min(b, today), f"{a} to {b}", True
    m = re.search(r"\b(?:since|after|from)\s+(.+)", t)
    if m and (a := _date(m.group(1))):
        return a, today, f"since {a} ({a} to {today})", True
    m = re.fullmatch(r"(?:fy|calendar year|year)?\s*(\d{4})", t)
    if m:
        y = int(m.group(1))
        start, end = dt.date(y, 1, 1), dt.date(y, 12, 31)
        note = " (fiscal years differ by company; the calendar year is used)" if "fy" in t else ""
        return start, min(end, today), f"calendar {y} ({start} to {end}){note}", True
    a = _date(t)
    if a:
        b = _end_of(t, a)
        return a, min(b, today), f"{a} to {b}", True
    return today - dt.timedelta(days=365), today, f"the last 12 months (the period {text!r} was not understood)", False


# ---------------------------------------------------------------- entity

def norm_name(s: str) -> str:
    s = s.lower().replace("&", " and ")
    s = re.sub(r"[^a-z0-9 ]+", " ", s)
    s = re.sub(r"\b(inc|incorporated|corp|corporation|co|company|ltd|limited|plc|llc|lp|the|group|holdings?|sa|nv|ag|se|"
               r"pty|class [a-z]|com|new|de|del)\b", " ", s)
    return re.sub(r"\s+", " ", s).strip()


def split_entity(text: str) -> tuple[str, str | None, bool]:
    """(name, form or None, cyber?) from the entity text."""
    t = re.sub(r"\s+", " ", text or "").strip()
    form = None
    if (m := FORM_RE.search(t)):
        form = m.group(1).upper()
        t = (t[:m.start()] + " " + t[m.end():]).strip()
    cyber = bool(CYBER.search(t))
    if cyber:
        t = CYBER.sub(" ", t)
    t = re.sub(r"\(([A-Z]{1,5})\)", r" \1 ", t)  # "Apple Inc. (AAPL)"
    t = re.sub(r"[\"'“”‘’]", "", t)
    words = [w for w in re.split(r"\s+", FILLER.sub(" ", t)) if w and w not in ("'s", "s")]
    name = re.sub(r"\s*[,;:]+\s*$", "", " ".join(words)).strip(" ,;:-")
    return name, form, cyber


class Companies:
    """SEC's ticker file: ticker and name -> (cik, ticker, title). Ordered as SEC publishes it."""

    def __init__(self, data: dict):
        self.rows = [(int(v["cik_str"]), str(v["ticker"]).upper(), str(v["title"])) for v in data.values()]
        self.by_ticker = {}
        self.by_name: dict[str, tuple] = {}
        for r in self.rows:
            self.by_ticker.setdefault(r[1], r)
            self.by_name.setdefault(norm_name(r[2]), r)
        self.by_cik = {}
        for r in self.rows:
            self.by_cik.setdefault(r[0], r)

    def find(self, name: str) -> tuple | None:
        raw = name.strip()
        if not raw:
            return None
        if re.fullmatch(r"(?:cik\s*)?0*\d{1,10}", raw, re.I):
            cik = int(re.sub(r"\D", "", raw))
            return self.by_cik.get(cik) or (cik, "", f"CIK {cik}")
        if re.fullmatch(r"[A-Za-z]{1,5}(?:[.-][A-Za-z])?", raw) and raw.upper() in self.by_ticker and (raw.isupper() or len(raw) <= 4):
            return self.by_ticker[raw.upper().replace(".", "-")]
        n = norm_name(raw)
        if not n:
            return None
        if n in self.by_name:
            return self.by_name[n]
        for tok in raw.split():  # "Tesla TSLA"
            if tok.isupper() and tok in self.by_ticker and norm_name(self.by_ticker[tok][2]).startswith(n.split()[0]):
                return self.by_ticker[tok]
        starts = [r for r in self.rows if norm_name(r[2]).startswith(n + " ") or norm_name(r[2]) == n]
        if starts:
            return starts[0]  # SEC lists the largest companies first
        if len(n) >= 4:
            words = [r for r in self.rows if re.search(rf"\b{re.escape(n)}\b", norm_name(r[2]))]
            if len(words) == 1:
                return words[0]
        if raw.upper() in self.by_ticker:
            return self.by_ticker[raw.upper()]
        return None


_COMPANIES: dict[str, Companies] = {}


def companies(f: Fetcher) -> Companies:
    r = f.get(TICKERS, headers=SEC_HEADERS, ttl=86400, max_bytes=8_000_000)
    if r.status != 200:
        raise SourceError(f"SEC ticker list answered HTTP {r.status}")
    key = str(len(r.body)) + r.body[:64].hex()
    if key not in _COMPANIES:
        _COMPANIES.clear()
        _COMPANIES[key] = Companies(r.json())
    return _COMPANIES[key]


# ---------------------------------------------------------------- EDGAR

def _rows(block: dict) -> list[dict]:
    keys = [k for k, v in block.items() if isinstance(v, list)]
    n = len(block.get("accessionNumber") or [])
    return [{k: (block[k][i] if i < len(block[k]) else "") for k in keys} for i in range(n)]


def submissions(cik: int, start: dt.date, f: Fetcher) -> tuple[dict, list[dict], list[str]]:
    """(company header, filings newest first reaching back to start, urls read)."""
    url = SUBMISSIONS.format(cik=cik)
    r = f.get(url, headers=SEC_HEADERS, ttl=900, max_bytes=12_000_000)
    if r.status == 404:
        return {}, [], [url]
    if r.status != 200:
        raise SourceError(f"EDGAR submissions answered HTTP {r.status}")
    d = r.json()
    filings = d.get("filings") or {}
    rows = _rows(filings.get("recent") or {})
    read = [url]
    oldest = min((x.get("filingDate", "") for x in rows), default="")
    for page in (filings.get("files") or [])[:MAX_OLD_PAGES]:
        if not oldest or oldest <= start.isoformat():
            break
        if page.get("filingTo", "9999") < start.isoformat():
            continue
        purl = SUBMISSIONS_PAGE.format(name=page["name"])
        pr = f.get(purl, headers=SEC_HEADERS, ttl=86400, max_bytes=12_000_000)
        if pr.status == 200:
            more = _rows(pr.json())
            rows += more
            read.append(purl)
            oldest = min((x.get("filingDate", "") for x in more), default=oldest)
    rows.sort(key=lambda x: (x.get("filingDate", ""), x.get("acceptanceDateTime", "")), reverse=True)
    return d, rows, read


def filing_url(cik: int, row: dict) -> str:
    acc = str(row.get("accessionNumber", "")).replace("-", "")
    doc = row.get("primaryDocument") or ""
    if not doc:
        return f"https://www.sec.gov/Archives/edgar/data/{cik}/{acc}/"
    return ARCHIVE.format(cik=cik, acc=acc, doc=doc)


def title(row: dict) -> str:
    form = row.get("form", "")
    desc = (row.get("primaryDocDescription") or "").strip()
    items = (row.get("items") or "").strip()
    t = f"{form} filed {row.get('filingDate', '')}"
    if items:
        t += f", items {items}"
    if desc and desc.upper() not in (form.upper(), "PRIMARY DOCUMENT", "DOCUMENT", "FORM " + form.upper()):
        t += f": {desc}"
    return t


# Plain names for the forms people ask about, so a title reads "8-K: Current report (other events)".
FORM_NAMES = {
    "10-K": "Annual report", "10-K/A": "Annual report (amended)", "10-Q": "Quarterly report", "10-Q/A": "Quarterly report (amended)",
    "8-K": "Current report", "8-K/A": "Current report (amended)", "20-F": "Annual report (foreign issuer)", "40-F": "Annual report (Canadian issuer)",
    "6-K": "Report of a foreign issuer", "DEF 14A": "Proxy statement", "DEFA14A": "Additional proxy material", "PRE 14A": "Preliminary proxy statement",
    "ARS": "Annual report to shareholders", "S-1": "Registration statement", "S-3": "Registration statement (shelf)", "S-8": "Registration statement (employee plans)",
    "S-4": "Registration statement (business combination)", "424B2": "Prospectus", "424B3": "Prospectus", "424B5": "Prospectus", "SD": "Specialized disclosure (conflict minerals)",
    "11-K": "Annual report of an employee plan", "3": "Insider ownership, initial", "4": "Insider ownership change", "5": "Insider ownership, annual", "144": "Notice of proposed insider sale",
    "SC 13G": "Beneficial ownership (passive)", "SC 13G/A": "Beneficial ownership (passive, amended)", "SCHEDULE 13G": "Beneficial ownership (passive)",
    "SCHEDULE 13G/A": "Beneficial ownership (passive, amended)", "SC 13D": "Beneficial ownership (active)", "SC 13D/A": "Beneficial ownership (active, amended)",
}
ITEM_NAMES = {
    "1.01": "material agreement", "1.02": "agreement ended", "1.05": "material cybersecurity incident", "2.01": "acquisition or disposal",
    "2.02": "results of operations", "2.03": "new obligation", "2.05": "exit or disposal costs", "2.06": "impairment", "3.01": "listing notice",
    "3.02": "unregistered sale of shares", "3.03": "change in holders' rights", "4.01": "auditor change", "4.02": "restatement",
    "5.01": "change in control", "5.02": "officer or director change", "5.03": "bylaws or fiscal year change", "5.07": "shareholder vote results",
    "7.01": "Regulation FD disclosure", "8.01": "other events", "9.01": "financial statements and exhibits",
}
INSIDER_FORMS = {"3", "4", "5", "144", "3/A", "4/A", "5/A"}


def plain_title(row: dict) -> str:
    """'8-K: Current report (other events; financial statements and exhibits), filed 2026-12-07'."""
    form = row.get("form", "")
    name = FORM_NAMES.get(form.upper(), "")
    items = [ITEM_NAMES[i.strip()] for i in (row.get("items") or "").split(",") if i.strip() in ITEM_NAMES]
    desc = (row.get("primaryDocDescription") or "").strip()
    t = form + (f": {name}" if name else "")
    if items:
        t += f" ({'; '.join(items)})"
    elif not name and desc and desc.upper() not in (form.upper(), "PRIMARY DOCUMENT", "DOCUMENT", "FORM " + form.upper()):
        t += f": {desc}"
    return t + f", filed {row.get('filingDate', '')}"


def form_summary(rows: list[dict]) -> str:
    """'4 17, DEFA14A 16, 8-K 11, ...' in descending order."""
    counts: dict[str, int] = {}
    for x in rows:
        counts[x.get("form", "?")] = counts.get(x.get("form", "?"), 0) + 1
    return ", ".join(f"{f} {n}" for f, n in sorted(counts.items(), key=lambda kv: (-kv[1], kv[0])))


def form_match(row_form: str, want: str) -> bool:
    rf, w = row_form.upper(), want.upper()
    return rf == w or (not w.endswith("/A") and rf == w + "/A") or (w == "424B" and rf.startswith("424B"))


def fts(query: dict, f: Fetcher) -> tuple[int, list[dict], str]:
    """EDGAR full-text search: (total, hits[_source + _id], first url)."""
    hits, total, first = [], 0, ""
    for page in range(MAX_FTS_PAGES):
        q = dict(query, **({"from": str(page * 100)} if page else {}))
        url = FTS.format(query=urllib.parse.urlencode(q))
        first = first or url
        r = f.get(url, headers=SEC_HEADERS, ttl=900)
        if r.status != 200:
            raise SourceError(f"EDGAR full-text search answered HTTP {r.status}")
        d = r.json().get("hits") or {}
        total = int((d.get("total") or {}).get("value") or 0)
        got = d.get("hits") or []
        hits += [dict(h.get("_source") or {}, _id=h.get("_id", "")) for h in got]
        if len(got) < 100 or len(hits) >= total:
            break
    return total, hits, first


def fts_many(queries: list[dict], f: Fetcher) -> tuple[int, list[dict], str]:
    """Several full-text queries, hits merged by accession number; totals added up."""
    with ThreadPoolExecutor(max_workers=len(queries)) as ex:
        results = list(ex.map(lambda q: fts(q, f), queries))
    seen, hits = set(), []
    for _, hs, _ in results:
        for h in hs:
            key = str(h.get("adsh") or h.get("_id", "").split(":")[0])
            if key not in seen:
                seen.add(key)
                hits.append(h)
    # A form search also returns that form's amendments, so totals overlap: "complete" means every
    # query returned all of its own hits, not that the totals add up.
    complete = all(len(hs) >= total for total, hs, _ in results)
    return (len(hits) if complete else sum(r[0] for r in results)), hits, results[0][2]


def fts_url(h: dict) -> str:
    adsh, _, doc = str(h.get("_id", "")).partition(":")
    cik = int((h.get("ciks") or ["0"])[0])
    return ARCHIVE.format(cik=cik, acc=adsh.replace("-", ""), doc=doc)


# Wording companies use when they disclose an incident. Matched only in event filings (below), because
# earnings releases repeat the same words in their forward-looking-statement boilerplate.
# EDGAR full-text search takes one form per query (a comma list silently finds nothing) and fails
# with HTTP 500 on long OR chains, so the wording is split into short groups and each form is asked
# on its own; results are merged by accession number.
CYBER_TEXT = ('"cybersecurity incident" OR "unauthorized activity" OR ransomware OR "cyber incident"',
              '"cyberattack" OR "cyber attack" OR "unauthorized access" OR "cybersecurity attack"')
CYBER_FORMS = ("8-K", "8-K/A", "6-K")
EVENT_ITEMS = {"1.05", "8.01", "7.01"}


def incident_filing(h: dict) -> bool:
    """An 8-K counts on its text only when filed under an event item and not with earnings (2.02).
    A 6-K has no items; it is kept and labelled."""
    form = str(h.get("form") or h.get("file_type") or "").upper()
    items = set(h.get("items") or [])
    if form.startswith("6-K"):
        return True
    if "1.05" in items:
        return True
    return bool(items & EVENT_ITEMS) and "2.02" not in items


def cyber_company(cik: int, name: str, rows: list[dict], start: dt.date, end: dt.date, f: Fetcher) -> tuple[list[tuple], list[Evidence], list[str]]:
    """[(date, title, url)] of cyber-incident disclosures, evidence, limitations."""
    found: dict[str, tuple] = {}
    for x in rows:
        if x.get("form", "").upper() in ("8-K", "8-K/A") and "1.05" in str(x.get("items", "")):
            found[x["accessionNumber"]] = (x["filingDate"], f"{title(x)} (Item 1.05, material cybersecurity incident)",
                                           filing_url(cik, x))
    ev, lim = [], []
    try:
        total, hits, url = fts_many([{"q": q, "forms": form, "ciks": f"{cik:010d}", "dateRange": "custom",
                                      "startdt": start.isoformat(), "enddt": end.isoformat()}
                                     for q in CYBER_TEXT for form in CYBER_FORMS], f)
        extra = skipped = 0
        for h in hits:
            adsh = str(h.get("adsh") or h.get("_id", "").split(":")[0])
            if adsh in found:
                continue
            if not incident_filing(h):
                skipped += 1
                continue
            items = ",".join(h.get("items") or [])
            form = h.get("form") or h.get("file_type") or "8-K"
            found[adsh] = (h.get("file_date", ""), f"{form} filed {h.get('file_date', '')}"
                           + (f", items {items}" if items else "") + " (cyber-incident wording in the text; not an Item 1.05 report)", fts_url(h))
            extra += 1
        if len(hits) < total:
            lim.append(f"Full-text search returned {len(hits)} of {total} matching documents (it serves at most "
                       f"{MAX_FTS_PAGES * 100} per query); filings past that are not counted, so the count may be low.")
        ev.append(Evidence("EDGAR full-text search", url,
                           f"{len(hits)} 8-K/6-K filing(s) of CIK {cik} use cyber-incident wording in the period; "
                           f"{extra} added (not already counted from Item 1.05), {skipped} left out as earnings "
                           "or other routine filings"))
    except SourceError as e:
        lim.append(f"EDGAR full-text search could not be read ({e}): only filings that report Item 1.05 are counted.")
    out = sorted(found.values(), key=lambda x: x[0], reverse=True)
    return out, ev, lim


def cyber_market(start: dt.date, end: dt.date, f: Fetcher) -> tuple[list[tuple], list[Evidence], list[str]]:
    total, hits, url = fts_many([{"q": '"Item 1.05" OR "Material Cybersecurity Incidents"', "forms": form,
                                  "dateRange": "custom", "startdt": start.isoformat(), "enddt": end.isoformat()}
                                 for form in ("8-K", "8-K/A")], f)
    seen, out = set(), []
    for h in hits:
        if "1.05" not in (h.get("items") or []):
            continue
        adsh = str(h.get("adsh") or h.get("_id", "").split(":")[0])
        if adsh in seen:
            continue
        seen.add(adsh)
        who = (h.get("display_names") or ["?"])[0]
        out.append((h.get("file_date", ""), f"{who}: {h.get('form', '8-K')} filed {h.get('file_date', '')}, Item 1.05", fts_url(h)))
    out.sort(key=lambda x: x[0], reverse=True)
    lim = []
    if len(hits) < total:
        lim.append(f"Full-text search returned {len(hits)} of {total} matching documents (it serves at most "
                   f"{MAX_FTS_PAGES * 100} per query); the count covers those read, so it may be low.")
    return out, [Evidence("EDGAR full-text search", url, f"{total} 8-K document(s) mention the Item 1.05 heading; "
                          f"{len(out)} report Item 1.05")], lim


# ---------------------------------------------------------------- Federal Register

def federal_register(term: str, start: dt.date, end: dt.date, f: Fetcher) -> tuple[int, list[tuple], str]:
    q = [("conditions[term]", term), ("conditions[publication_date][gte]", start.isoformat()),
         ("conditions[publication_date][lte]", end.isoformat()), ("order", "newest"), ("per_page", str(MAX_LIST)),
         ("fields[]", "title"), ("fields[]", "html_url"), ("fields[]", "publication_date"), ("fields[]", "type")]
    url = FEDREG.format(query=urllib.parse.urlencode(q))
    r = f.get(url, ttl=900)
    if r.status != 200:
        raise SourceError(f"Federal Register answered HTTP {r.status}")
    d = r.json()
    rows = [(x.get("publication_date", ""), f"{x.get('type', 'Document')} {x.get('publication_date', '')}: {x.get('title', '')}",
             x.get("html_url", "")) for x in d.get("results") or []]
    return int(d.get("count") or 0), rows, url


# ---------------------------------------------------------------- handler

def _fields(entity: str, count, rows: list[tuple]) -> dict:
    return {"entity": entity, "filing_count": count, "filings": [r[1] for r in rows[:MAX_LIST]],
            "urls": [r[2] for r in rows[:MAX_LIST]]}


def handle(body: dict, f: Fetcher) -> Answer:
    flat = P.flatten(body)
    entity = next((str(flat[k]).strip() for k in ("entity", "company", "issuer", "name", "ticker", "concern", "product", "text")
                   if isinstance(flat.get(k), (str, int)) and str(flat.get(k)).strip()), "")
    if not entity:
        raise MissingParam("no entity (company, ticker, product or concern) in the request")
    period_text = next((str(flat[k]) for k in ("period", "timeframe", "window", "date_range", "since") if flat.get(k)), "")
    start, end, pdesc, understood = parse_period(period_text)
    lim = [] if understood else [f"Period not understood; {pdesc.split(' (')[0]} was used."]
    name, form, cyber = split_entity(entity)
    if not SEC_CONTACT and (name or cyber or form) and not getattr(f, "offline_ok", False):
        return unverified(_fields(entity, None, []), "SEC EDGAR is not configured on this host (no SEC_CONTACT), "
                          "so SEC filings cannot be read. Nothing was guessed.", limitations=lim)
    comp = companies(f).find(name) if name else None

    if comp:
        cik, ticker, ctitle = comp
        head, rows, read = submissions(cik, start, f)
        ctitle = head.get("name") or ctitle
        who = f"{ctitle}" + (f" ({ticker})" if ticker else "") + f", CIK {cik}"
        inwin = [x for x in rows if start.isoformat() <= x.get("filingDate", "") <= end.isoformat()]
        ev = [Evidence("SEC EDGAR submissions", read[0], f"{len(rows)} filing(s) read for {who}; {len(inwin)} in {pdesc}")]
        if cyber:
            out, ev2, lim2 = cyber_company(cik, ctitle, inwin, start, end, f)
            n = len(out)
            reason = (f"{who} made {n} cyber-incident disclosure(s) to the SEC in {pdesc}"
                      + (": 8-K Item 1.05 reports of a material cybersecurity incident, plus 8-K event filings (items 8.01, 7.01) and 6-K reports that use cyber-incident wording, each labelled." if n else
                         "; no 8-K Item 1.05 filing and no event filing describing a cyber incident."))
            lim += lim2 + ["The yearly 10-K Item 1C (cyber risk management) is not an incident and is not counted.",
                           "Filings found by their wording (not Item 1.05) may describe a past, minor or third-party incident; read them before relying on them."]
            ans = Answer(fields=_fields(entity, n, out), verified=True, label="cyber-disclosures", confidence=1.0 if not lim2 else 0.8,
                         reason=reason, evidence=ev + ev2, limitations=lim)
        else:
            sel = [x for x in inwin if not form or form_match(x.get("form", ""), form)]
            # The company's own filings first (newest first), then insider ownership forms, so the listed
            # titles are the ones a reader asks about; filing_count counts them all.
            ordered = ([x for x in sel if x.get("form", "").upper() not in INSIDER_FORMS]
                       + [x for x in sel if x.get("form", "").upper() in INSIDER_FORMS])
            out = [(x["filingDate"], plain_title(x), filing_url(cik, x)) for x in ordered]
            kind = f"{form} filing(s)" if form else "filing(s)"
            reason = f"{who} made {len(out)} {kind} with the SEC in {pdesc}"
            if sel and not form:
                company = [x for x in sel if x.get("form", "").upper() not in INSIDER_FORMS]
                reason += f": {form_summary(sel)}; {len(company)} excluding insider ownership forms 3/4/5 and 144."
                if company:
                    reason += " Newest company filings: " + "; ".join(plain_title(x) for x in company[:3]) + "."
            else:
                reason += "." + (" Newest: " + "; ".join(r[1] for r in out[:3]) + "." if out else "")
            if len(ordered) != len([x for x in ordered if x.get("form", "").upper() not in INSIDER_FORMS]):
                lim.append("Titles list the company's own filings first, newest first, then insider ownership forms (3, 4, 5, 144).")
            if form:
                lim.append(f"Counted form {form} and its amendments ({form}/A)." if not form.endswith("/A") else f"Counted form {form} only.")
            ans = Answer(fields=_fields(entity, len(out), out), verified=True, label="sec-filings", reason=reason,
                         evidence=ev + [Evidence("SEC EDGAR company filings index", FILING_INDEX.format(cik=cik, form=urllib.parse.quote(form or "")),
                                                 "the same list on sec.gov")], limitations=lim)
        if len(out) > MAX_LIST:
            ans.limitations.append(f"The {MAX_LIST} newest titles and links are listed; filing_count counts all {len(out)}.")
        ans.extra = {"cik": cik, "ticker": ticker, "period": {"start": start.isoformat(), "end": end.isoformat(), "meaning": pdesc}}
        return ans

    if cyber and not name.strip():
        out, ev, lim2 = cyber_market(start, end, f)
        ans = Answer(fields=_fields(entity, len(out), out), verified=True, label="cyber-disclosures", confidence=1.0 if not lim2 else 0.8,
                     reason=f"{len(out)} 8-K filing(s) reported a material cybersecurity incident (Item 1.05) across all SEC filers in {pdesc}.",
                     evidence=ev, limitations=lim + lim2)
        ans.extra = {"period": {"start": start.isoformat(), "end": end.isoformat(), "meaning": pdesc}}
        return ans

    if COMPANY_WORDS.search(entity) or cyber or form:
        ans = unverified(_fields(entity, None, []),
                         f"{name or entity} was not found among SEC filers, so its filings cannot be counted here. "
                         "Other regulators (ASX, ASIC, Companies House) are not covered. Nothing was guessed.",
                         evidence=[Evidence("SEC company list", TICKERS, f"no match for {name or entity!r}")], limitations=lim)
        return ans

    count, rows, url = federal_register(entity, start, end, f)
    lim.append("Not an SEC filer name: Federal Register documents (rules, proposed rules, notices) that mention "
               "it were counted instead.")
    ans = Answer(fields=_fields(entity, count, rows), verified=True, label="federal-register",
                 reason=f"{count} Federal Register document(s) mention {entity!r} in {pdesc}.",
                 evidence=[Evidence("Federal Register API", url, f"{count} document(s) in the period")], limitations=lim)
    if count > MAX_LIST:
        ans.limitations.append(f"The {MAX_LIST} newest titles and links are listed; filing_count counts all {count}.")
    ans.extra = {"period": {"start": start.isoformat(), "end": end.isoformat(), "meaning": pdesc}}
    return ans


SERVICE = Service(
    slug="sec-cyber-filings",
    name="Regulatory Filings with Cyber-Incident Disclosures (SEC EDGAR, Federal Register) by AdversarialEval",
    version="1.0.0",
    description=("Counts and lists a company's SEC filings in a period, read live from EDGAR (name, ticker or "
                 "CIK; a form word such as 10-K or 8-K narrows the count). Add a cyber word (cybersecurity "
                 "incident, breach, ransomware) and only its cyber-incident disclosures are counted: 8-K "
                 "filings that report Item 1.05, plus 8-K and 6-K filings whose text mentions a cybersecurity "
                 "incident, each labelled with how it was found. A cyber concern with no company counts Item "
                 "1.05 filings across the market. Products and concerns that are not companies are counted in "
                 "the Federal Register. Every filing comes with its sec.gov or federalregister.gov link; a "
                 "company that is not an SEC filer gets no count rather than a guess."),
    endpoints=[
        Endpoint(path="/filings", intent="REGULATORY_FILING_MONITOR_GENERAL",
                 description=("Number of matching regulatory filings for a company, product or concern in a period, "
                              "newest first, with titles and links; cyber-incident disclosures when the entity "
                              "names a cyber concern."),
                 params=[Param("entity", "string", "Company, product or concern, e.g. 'UnitedHealth cybersecurity incident' or 'Apple 10-K'"),
                         Param("period", "string", "Period to search, e.g. last 12 months, 2024, Q1 2025, since 2024-06-01")],
                 handler=handle, output={"filing_count": "filing_count"},
                 empty={"entity": None, "filing_count": None, "filings": [], "urls": []}),
    ],
    sources=[
        Source("SEC EDGAR submissions API", "https://www.sec.gov/search-filings/edgar-application-programming-interfaces",
               "US government data, public; SEC fair-access policy (declared User-Agent, under 10 requests/s)"),
        Source("SEC EDGAR full-text search", "https://efts.sec.gov/LATEST/search-index", "US government data, public"),
        Source("Federal Register API", "https://www.federalregister.gov/developers/documentation/api/v1",
               "US government data, public domain"),
    ],
    limitations=["Covers SEC filers and the US Federal Register only; ASX, ASIC and other regulators are not covered.",
                 "Filings are counted by filing date in UTC.",
                 "Cyber mode counts disclosures, not incidents: one incident can produce several filings."],
)
