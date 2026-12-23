"""Shared ASX data access for the ASX announcements and company facts Miners.

  - The ASX's own company directory (code, name, industry, market cap) to resolve a company from
    its code or its name, read from the ASX research service and cached for a day.
  - The ASX research service behind asx.com.au's company pages (header, key statistics).
  - The ECB's daily euro reference rates, to convert Australian dollars to US dollars.

Every function takes the kit's Fetcher, so tests run offline on saved responses.
"""
from __future__ import annotations

import csv
import io
import re
import urllib.parse
import xml.etree.ElementTree as ET
from dataclasses import dataclass

from ..kit.answer import Evidence
from ..kit.http import Fetcher, SourceError

API = "https://asx.api.markitdigital.com/asx-research/1.0"
DIRECTORY = API + "/companies/directory/file"
COMPANY = API + "/companies/{code}/{part}"
COMPANY_PAGE = "https://www.asx.com.au/markets/trade-our-cash-market/overview/equities/{code}"
ECB_DAILY = "https://www.ecb.europa.eu/stats/eurofxref/eurofxref-daily.xml"
ECB_PAGE = "https://www.ecb.europa.eu/stats/policy_and_exchange_rates/euro_reference_exchange_rates/html/index.en.html"
UA = {"User-Agent": "Mozilla/5.0 (compatible; adversarialeval-providers/0.1)"}

CODE = r"[A-Z0-9]{3,6}"
# Words that look like codes in a question but are not one; codes like these are still found by name.
NOT_CODES = {"ASX", "AUD", "USD", "THE", "AND", "FOR", "LTD", "PLC", "INC", "NEW", "ALL", "ANY", "HAS",
             "ITS", "NOT", "YES", "CEO", "CFO", "AGM", "EPS", "IPO", "ETF", "NAV", "ESG", "API", "PDF"}
SUFFIX = re.compile(r"\b(limited|ltd|group|holdings?|corporation|corp|company|co|plc|nl|inc|trust|fund|the)\b\.?")


def norm(name: str) -> str:
    """A company name in comparable form: lower case, no legal suffixes or punctuation."""
    s = SUFFIX.sub(" ", name.lower().replace("&", " and "))
    return " ".join(re.sub(r"[^a-z0-9 ]+", " ", s).split())


@dataclass(frozen=True)
class Company:
    code: str
    name: str
    industry: str
    market_cap: float | None


def directory(f: Fetcher) -> dict[str, Company]:
    """Every listed company by code, from the ASX's own directory file."""
    r = f.get(DIRECTORY, headers=UA, ttl=24 * 3600)
    if r.status != 200:
        raise SourceError(f"ASX company directory answered HTTP {r.status}")
    out: dict[str, Company] = {}
    for row in csv.DictReader(io.StringIO(r.body.decode("utf-8", "replace"))):
        code = (row.get("ASX code") or "").strip().upper()
        if not code:
            continue
        try:
            cap = float(row.get("Market Cap") or "")
        except ValueError:
            cap = None
        out[code] = Company(code, (row.get("Company name") or "").strip().rstrip("."),
                            (row.get("GICs industry group") or "").strip(), cap)
    if not out:
        raise SourceError("ASX company directory was empty")
    return out


# Short names people use for large companies whose listed names are longer ("Commonwealth Bank").
ALIASES = {
    "commonwealth bank": "CBA", "commbank": "CBA", "westpac": "WBC", "nab": "NAB", "anz": "ANZ",
    "national australia bank": "NAB", "macquarie": "MQG", "rio tinto": "RIO", "fortescue": "FMG",
    "woodside": "WDS", "wesfarmers": "WES", "woolworths": "WOW", "coles": "COL", "qantas": "QAN",
    "telstra": "TLS", "transurban": "TCL", "goodman": "GMG", "wisetech": "WTC", "xero": "XRO",
    "a2 milk": "A2M", "santos": "STO", "newmont": "NEM", "northern star": "NST", "suncorp": "SUN",
    "insurance australia": "IAG", "brambles": "BXB", "cochlear": "COH", "resmed": "RMD",
    "aristocrat": "ALL", "computershare": "CPU", "pilbara minerals": "PLS", "south32": "S32",
    "origin energy": "ORG", "medibank": "MPL", "james hardie": "JHX", "sonic healthcare": "SHL",
    "asx limited": "ASX", "asx ltd": "ASX",
}
TAIL = re.compile(r" (?:of )?australia$| aust$")
# Single-word names that are ordinary words in a question: matched only when written in capitals
# (as a code or brand is), so "any news" or "how far" does not pick a company.
WORDY = {"asx", "news", "far", "car", "seek", "edu", "omg", "dusk", "humm", "resources", "life", "data", "pure",
         "nova", "mineral", "power", "smart", "terra", "vital", "clean", "spark", "magnetic", "orbit"}


def _names(c: Company) -> list[str]:
    n = norm(c.name)
    out = [n]
    short = TAIL.sub("", n)
    if short != n and (" " in short or len(short) >= 5):
        out.append(short)
    return out


def resolve(text: str, f: Fetcher) -> tuple[Company | None, str]:
    """The listed company a request names, and how it was found.

    Order: an explicit code form (ASX:BHP, BHP.AX); a well-known short name (Commonwealth Bank);
    the longest listed name in the text (ties go to the larger market cap); then a bare capitalised
    token that is a listed code. A one-word name that is also an ordinary word ("news") counts only
    when written in capitals, and the exchange's own name (ASX) only as "ASX Limited" or its code.
    """
    d = directory(f)
    m = re.search(rf"\bASX\s*:\s*({CODE})\b|\b({CODE})\.AX\b", text, re.I)
    if m:
        code = (m.group(1) or m.group(2)).upper()
        return d.get(code), f"code {code} as written"
    t = f" {norm(text)} "
    raw = f" {text.lower()} "
    for alias, code in sorted(ALIASES.items(), key=lambda kv: -len(kv[0])):
        if re.search(rf"(?<![a-z0-9]){re.escape(alias)}(?![a-z0-9])", raw) and code in d:
            return d[code], f"name {alias}"
    caps = set(re.findall(r"\b[A-Z0-9]{2,}\b", text))
    best, best_len = None, 0
    for c in d.values():
        for n in _names(c):
            if len(n) < 2 or f" {n} " not in t:
                continue
            if " " not in n and (n in WORDY or len(n) <= 4) and n.upper() not in caps:
                continue
            if n == "asx":
                continue
            if len(n) > best_len or (len(n) == best_len and (c.market_cap or 0) > (best.market_cap or 0)):
                best, best_len = c, len(n)
    if best:
        return best, f"name {best.name}"
    for tok in re.findall(rf"\b({CODE})\b", text):
        if tok.isupper() and tok not in NOT_CODES and tok in d:
            return d[tok], f"code {tok}"
    return None, "no listed company named"


def company(code: str, part: str, f: Fetcher) -> dict:
    """One part of the ASX research record for a code: header, key-statistics or about."""
    r = f.get(COMPANY.format(code=urllib.parse.quote(code), part=part), headers=UA, ttl=300)
    if r.status in (400, 404):
        return {}
    if r.status != 200:
        raise SourceError(f"ASX {part} answered HTTP {r.status}")
    return (r.json() or {}).get("data") or {}


def aud_usd(f: Fetcher) -> tuple[float, str, Evidence]:
    """US dollars per Australian dollar from the ECB's daily reference rates (USD/EUR over AUD/EUR)."""
    r = f.get(ECB_DAILY, ttl=6 * 3600)
    if r.status != 200:
        raise SourceError(f"ECB reference rates answered HTTP {r.status}")
    root = ET.fromstring(r.body)
    rates, day = {}, ""
    for el in root.iter():
        if el.get("time"):
            day = el.get("time")
        if el.get("currency") and el.get("rate"):
            rates[el.get("currency")] = float(el.get("rate"))
    if "USD" not in rates or "AUD" not in rates:
        raise SourceError("ECB reference rates lack USD or AUD")
    rate = rates["USD"] / rates["AUD"]
    return rate, day, Evidence("ECB euro reference rates", ECB_PAGE,
                               f"{day}: 1 EUR = {rates['USD']} USD = {rates['AUD']} AUD, so 1 AUD = {rate:.6f} USD")


# ---------------------------------------------------------------- announcements

ANN_PAGE = ("https://www.asx.com.au/asx/v2/statistics/announcements.do?by=asxCode&asxCode={code}"
            "&timeframe=Y&year={year}")
ANN_DOC = "https://www.asx.com.au{path}"
_ROW = re.compile(r"<tr>\s*<td>\s*(\d{2}/\d{2}/\d{4})<br>\s*<span class=\"dates-time\">([^<]*)</span>\s*</td>"
                  r"\s*<td class=\"pricesens\"[^>]*>(.*?)</td>\s*<td>\s*<a[^>]*href=\"([^\"]+)\"[^>]*>\s*([^<]+?)\s*<br>",
                  re.S)


@dataclass(frozen=True)
class Announcement:
    date: str           # YYYY-MM-DD, Sydney time as the ASX lists it
    time: str           # e.g. "1:27 pm"
    headline: str
    price_sensitive: bool
    url: str


def announcements(code: str, year: int, f: Fetcher) -> tuple[list[Announcement], str]:
    """All of a company's announcements in one calendar year, newest first, from the ASX's own list."""
    import html as _html
    url = ANN_PAGE.format(code=urllib.parse.quote(code), year=year)
    r = f.get(url, headers=UA, ttl=600)
    if r.status != 200:
        raise SourceError(f"ASX announcements page answered HTTP {r.status}")
    page = r.body.decode("utf-8", "replace")
    if "<table" not in page and "announcement" not in page.lower():
        raise SourceError("ASX announcements page had no announcement table")
    out = []
    for d, t, sens, href, head in _ROW.findall(page):
        dd, mm, yy = d.split("/")
        out.append(Announcement(f"{yy}-{mm}-{dd}", " ".join(t.split()), " ".join(_html.unescape(head).split()),
                                "price-sensitive" in sens, ANN_DOC.format(path=_html.unescape(href))))
    return out, url
