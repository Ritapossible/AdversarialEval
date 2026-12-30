"""Company Register Check: is a company active in its register, read live from official registers?

Intent:
  /company  CORPORATE_REGISTRY_LOOKUP_GENERAL  legal_name, registration_id, active, jurisdiction,
                                               registered_address, incorporated

Where each answer comes from:
  - Norway  : Brønnøysund Register Centre (Enhetsregisteret). Bankrupt, under liquidation, under
              forced dissolution or deleted is inactive.
  - France  : the State's company directory (recherche-entreprises.api.gouv.fr, from INSEE Sirene).
              A unit marked ceased (état administratif C) is inactive.
  - Any other jurisdiction, and Norway or France when the national register has no match: the
    Global LEI Index (GLEIF), for every entity that holds an LEI, including US states and Canadian
    provinces. Entity status INACTIVE (dissolved, merged, no longer operating) is inactive. A lapsed
    LEI registration only means the LEI was not renewed, so it does not make a company inactive. An
    LEI lapsed two years or more means nobody has re-confirmed the record since: GLEIF's entity status
    is still answered, as the last status a register reported, with confidence 0.6 and the lapse
    stated. A short or common name not found as a legal name ("Petrobras") is looked for inside the
    registered legal names in the country asked, leaving out funds and pension plans that carry it.
  - United Kingdom: a company found in GLEIF with a Companies House number is checked on Companies
    House's public company page (Crown copyright, Open Government Licence), and its company status
    there decides: Active is active; Liquidation, Administration, Receivership, Dissolved, Insolvency
    proceedings, Removed, Closed and Converted/closed are inactive.

How the company is found:
  - An identifier is looked up directly: an LEI anywhere, a 9-digit organisation number in Norway,
    a SIREN or SIRET in France, or a register number GLEIF records ("HRB 6684", "00445790").
  - A name is compared with legal forms written one way ("Siemens AG" is "Siemens
    Aktiengesellschaft", "Tesco Public Limited Company" is "Tesco PLC"); "Siemens Energy AG" is a
    different company. An exact name beats a name that differs only in its legal form.
  - Namesakes in the same jurisdiction that disagree on status are not guessed between: the answer
    is unverified and lists them, unless exactly one of them has a current (ISSUED) LEI.
  - With no place given, namesakes registered in different countries are different companies, so
    none is chosen either: the answer is unverified and asks for a country or number.
A company the register does not hold is reported not found (active null), never inactive, and a
register that cannot be reached is an outage, never a status.
"""
from __future__ import annotations

import datetime as dt
import re
import urllib.parse
from dataclasses import dataclass, field

from ..kit import params as P
from ..kit.answer import Answer, Evidence, unverified
from ..kit.http import Fetcher, SourceError
from ..kit.names import fold
from ..kit.service import Endpoint, MissingParam, Param, Service, Source

GLEIF = "https://api.gleif.org/api/v1/lei-records"
BRREG = "https://data.brreg.no/enhetsregisteret/api/enheter"
SIRENE = "https://recherche-entreprises.api.gouv.fr/search"

# ---------------------------------------------------------------- jurisdictions

COUNTRIES = {
    "afghanistan": "AF", "albania": "AL", "algeria": "DZ", "argentina": "AR", "armenia": "AM", "australia": "AU",
    "austria": "AT", "azerbaijan": "AZ", "bahamas": "BS", "bahrain": "BH", "bangladesh": "BD", "belarus": "BY",
    "belgium": "BE", "bermuda": "BM", "bolivia": "BO", "bosnia and herzegovina": "BA", "brazil": "BR",
    "british virgin islands": "VG", "bulgaria": "BG", "canada": "CA", "cayman islands": "KY", "chile": "CL",
    "china": "CN", "colombia": "CO", "costa rica": "CR", "croatia": "HR", "cyprus": "CY", "czechia": "CZ",
    "czech republic": "CZ", "denmark": "DK", "ecuador": "EC", "egypt": "EG", "estonia": "EE", "finland": "FI",
    "france": "FR", "georgia": "GE", "germany": "DE", "deutschland": "DE", "ghana": "GH", "gibraltar": "GI",
    "greece": "GR", "guernsey": "GG", "hong kong": "HK", "hungary": "HU", "iceland": "IS", "india": "IN",
    "indonesia": "ID", "ireland": "IE", "isle of man": "IM", "israel": "IL", "italy": "IT", "japan": "JP",
    "jersey": "JE", "jordan": "JO", "kazakhstan": "KZ", "kenya": "KE", "korea": "KR", "south korea": "KR",
    "kuwait": "KW", "latvia": "LV", "lebanon": "LB", "liechtenstein": "LI", "lithuania": "LT", "luxembourg": "LU",
    "malaysia": "MY", "malta": "MT", "mauritius": "MU", "mexico": "MX", "moldova": "MD", "monaco": "MC",
    "montenegro": "ME", "morocco": "MA", "netherlands": "NL", "the netherlands": "NL", "holland": "NL",
    "new zealand": "NZ", "nigeria": "NG", "north macedonia": "MK", "norway": "NO", "norge": "NO", "oman": "OM",
    "pakistan": "PK", "panama": "PA", "peru": "PE", "philippines": "PH", "poland": "PL", "portugal": "PT",
    "qatar": "QA", "romania": "RO", "russia": "RU", "russian federation": "RU", "saudi arabia": "SA",
    "serbia": "RS", "singapore": "SG", "slovakia": "SK", "slovenia": "SI", "south africa": "ZA", "spain": "ES",
    "sri lanka": "LK", "sweden": "SE", "switzerland": "CH", "taiwan": "TW", "thailand": "TH", "tunisia": "TN",
    "turkey": "TR", "turkiye": "TR", "ukraine": "UA", "united arab emirates": "AE", "uae": "AE",
    "united kingdom": "GB", "uk": "GB", "great britain": "GB", "britain": "GB", "england": "GB",
    "england and wales": "GB", "wales": "GB", "scotland": "GB", "northern ireland": "GB", "united states": "US",
    "united states of america": "US", "usa": "US", "us": "US", "america": "US", "uruguay": "UY",
    "uzbekistan": "UZ", "venezuela": "VE", "vietnam": "VN", "viet nam": "VN",
    "andorra": "AD", "angola": "AO", "anguilla": "AI", "antigua and barbuda": "AG", "antigua": "AG", "aruba": "AW",
    "barbados": "BB", "belize": "BZ", "benin": "BJ", "bhutan": "BT", "botswana": "BW", "brunei": "BN",
    "burkina faso": "BF", "burundi": "BI", "cambodia": "KH", "cameroon": "CM", "cape verde": "CV", "cabo verde": "CV",
    "chad": "TD", "comoros": "KM", "congo": "CG", "democratic republic of the congo": "CD", "dr congo": "CD",
    "cote d'ivoire": "CI", "ivory coast": "CI", "cuba": "CU", "curacao": "CW", "djibouti": "DJ", "dominica": "DM",
    "dominican republic": "DO", "el salvador": "SV", "equatorial guinea": "GQ", "eritrea": "ER", "eswatini": "SZ",
    "ethiopia": "ET", "faroe islands": "FO", "fiji": "FJ", "gabon": "GA", "gambia": "GM", "greenland": "GL",
    "grenada": "GD", "guatemala": "GT", "guinea": "GN", "guyana": "GY", "haiti": "HT", "honduras": "HN",
    "iran": "IR", "iraq": "IQ", "jamaica": "JM", "kosovo": "XK", "kyrgyzstan": "KG", "laos": "LA", "lesotho": "LS",
    "liberia": "LR", "libya": "LY", "macao": "MO", "macau": "MO", "madagascar": "MG", "malawi": "MW",
    "maldives": "MV", "mali": "ML", "marshall islands": "MH", "mauritania": "MR", "mongolia": "MN",
    "mozambique": "MZ", "myanmar": "MM", "namibia": "NA", "nepal": "NP", "nicaragua": "NI", "niger": "NE",
    "north korea": "KP", "papua new guinea": "PG", "paraguay": "PY", "puerto rico": "PR", "rwanda": "RW",
    "saint kitts and nevis": "KN", "saint lucia": "LC", "saint vincent and the grenadines": "VC", "samoa": "WS",
    "san marino": "SM", "senegal": "SN", "seychelles": "SC", "sierra leone": "SL", "solomon islands": "SB",
    "somalia": "SO", "south sudan": "SS", "sudan": "SD", "suriname": "SR", "syria": "SY", "tajikistan": "TJ",
    "tanzania": "TZ", "timor-leste": "TL", "togo": "TG", "tonga": "TO", "trinidad and tobago": "TT",
    "turkmenistan": "TM", "turks and caicos islands": "TC", "uganda": "UG", "vanuatu": "VU", "yemen": "YE",
    "zambia": "ZM", "zimbabwe": "ZW", "us virgin islands": "VI", "cook islands": "CK",
    "republic of korea": "KR", "people's republic of china": "CN", "prc": "CN", "hongkong": "HK",
}
US_STATES = {
    "alabama": "AL", "alaska": "AK", "arizona": "AZ", "arkansas": "AR", "california": "CA", "colorado": "CO",
    "connecticut": "CT", "delaware": "DE", "district of columbia": "DC", "florida": "FL", "hawaii": "HI",
    "idaho": "ID", "illinois": "IL", "indiana": "IN", "iowa": "IA", "kansas": "KS", "kentucky": "KY",
    "louisiana": "LA", "maine": "ME", "maryland": "MD", "massachusetts": "MA", "michigan": "MI",
    "minnesota": "MN", "mississippi": "MS", "missouri": "MO", "montana": "MT", "nebraska": "NE", "nevada": "NV",
    "new hampshire": "NH", "new jersey": "NJ", "new mexico": "NM", "new york": "NY", "north carolina": "NC",
    "north dakota": "ND", "ohio": "OH", "oklahoma": "OK", "oregon": "OR", "pennsylvania": "PA",
    "rhode island": "RI", "south carolina": "SC", "south dakota": "SD", "tennessee": "TN", "texas": "TX",
    "utah": "UT", "vermont": "VT", "virginia": "VA", "washington": "WA", "west virginia": "WV",
    "wisconsin": "WI", "wyoming": "WY",
}
CA_PROVINCES = {"alberta": "AB", "british columbia": "BC", "manitoba": "MB", "new brunswick": "NB",
                "newfoundland and labrador": "NL", "nova scotia": "NS", "ontario": "ON",
                "prince edward island": "PE", "quebec": "QC", "saskatchewan": "SK"}
ISO2 = set(COUNTRIES.values()) | set(  # every ISO 3166-1 alpha-2 code, so "AG" or "KY" is never refused
    "AD AE AF AG AI AL AM AO AQ AR AS AT AU AW AX AZ BA BB BD BE BF BG BH BI BJ BL BM BN BO BQ BR BS BT BV BW BY BZ "
    "CA CC CD CF CG CH CI CK CL CM CN CO CR CU CV CW CX CY CZ DE DJ DK DM DO DZ EC EE EG EH ER ES ET FI FJ FK FM FO "
    "FR GA GB GD GE GF GG GH GI GL GM GN GP GQ GR GS GT GU GW GY HK HM HN HR HT HU ID IE IL IM IN IO IQ IR IS IT JE "
    "JM JO JP KE KG KH KI KM KN KP KR KW KY KZ LA LB LC LI LK LR LS LT LU LV LY MA MC MD ME MF MG MH MK ML MM MN MO "
    "MP MQ MR MS MT MU MV MW MX MY MZ NA NC NE NF NG NI NL NO NP NR NU NZ OM PA PE PF PG PH PK PL PM PN PR PS PT PW "
    "PY QA RE RO RS RU RW SA SB SC SD SE SG SH SI SJ SK SL SM SN SO SR SS ST SV SX SY SZ TC TD TF TG TH TJ TK TL TM "
    "TN TO TR TT TV TW TZ UA UG UM US UY UZ VA VC VE VG VI VN VU WF WS XK YE YT ZA ZM ZW".split())


@dataclass(frozen=True)
class Where:
    country: str            # ISO 3166-1 alpha-2
    sub: str | None = None  # ISO 3166-2 subdivision such as US-DE, when one was named

    def label(self) -> str:
        return self.sub or self.country


def parse_jurisdiction(text: str | None) -> Where | None:
    if not text:
        return None
    raw = text.strip()
    m = re.fullmatch(r"\s*([A-Za-z]{2})\s*[-_ ]\s*([A-Za-z]{2})\s*", raw)  # "US-DE", "CA ON"
    if m and m.group(1).upper() in ("US", "CA"):
        return Where(m.group(1).upper(), f"{m.group(1).upper()}-{m.group(2).upper()}")
    if re.fullmatch(r"[A-Za-z]{2}", raw):
        code = raw.upper().replace("UK", "GB")
        return Where(code) if code in ISO2 or code == "GB" else None
    t = fold(raw)
    t = re.sub(r"^(?:the\s+)?(?:state|province|republic|kingdom|commonwealth)\s+of\s+", "", t)
    for name, code in sorted(US_STATES.items(), key=lambda kv: -len(kv[0])):
        if re.search(rf"\b{name}\b", t) and not (name == "georgia" and "country" in t):
            return Where("US", f"US-{code}")
    for name, code in sorted(CA_PROVINCES.items(), key=lambda kv: -len(kv[0])):
        if re.search(rf"\b{name}\b", t):
            return Where("CA", f"CA-{code}")
    for name, code in sorted(COUNTRIES.items(), key=lambda kv: -len(kv[0])):
        if re.search(rf"\b{name}\b", t):
            return Where(code)
    return None


def in_jurisdiction(where: Where, jurisdiction: str | None, address_country: str | None) -> bool:
    j = (jurisdiction or "").upper()
    if where.sub:
        return j == where.sub
    return j == where.country or j.startswith(where.country + "-") or (address_country or "").upper() == where.country


# ---------------------------------------------------------------- company names

LONG_FORMS = [  # folded long form -> short form, longest first
    ("gesellschaft mit beschrankter haftung", "gmbh"), ("societe par actions simplifiee", "sas"),
    ("public limited company", "plc"), ("limited liability company", "llc"), ("limited liability partnership", "llp"),
    ("limited partnership", "lp"), ("naamloze vennootschap", "nv"), ("besloten vennootschap", "bv"),
    ("societa per azioni", "spa"), ("societa a responsabilita limitata", "srl"), ("sociedad anonima", "sa"),
    ("societe anonyme", "sa"), ("societas europaea", "se"), ("aktiengesellschaft", "ag"),
    ("kommanditgesellschaft", "kg"), ("allmennaksjeselskap", "asa"), ("aksjeselskap", "as"), ("aktiebolag", "ab"),
    ("aktieselskab", "as"), ("osakeyhtio", "oy"), ("incorporated", "inc"), ("corporation", "corp"),
    ("company", "co"), ("limited", "ltd"), ("proprietary", "pty"), ("public company", "plc"),
]
FORMS = {"gmbh", "sas", "plc", "llc", "llp", "lp", "nv", "bv", "spa", "srl", "sa", "se", "ag", "kg", "asa", "as",
         "ab", "oy", "oyj", "inc", "corp", "co", "ltd", "pty", "pte", "sarl", "sl", "kk", "aps", "ug", "eg",
         "ev", "lda", "ltda", "bhd", "sdn", "pvt", "jsc", "pjsc", "ooo"}
FORM_LONG = {short: long for long, short in LONG_FORMS}


def canon(name: str) -> str:
    """Folded company name with legal forms written one way: "Siemens Aktiengesellschaft" -> "siemens ag"."""
    t = " " + fold(name.replace("&", " and ")) + " "
    for long, short in LONG_FORMS:
        t = t.replace(f" {long} ", f" {short} ")
    t = re.sub(r"\s+", " ", t).strip()
    t = re.sub(r"^the ", "", t)
    return re.sub(r"^(?:aktiebolaget|ab) (.+)$", r"\1 ab", t)  # "Aktiebolaget Volvo", "AB Volvo" -> "volvo ab"


def base(name: str) -> str:
    """canon() without the legal forms at the end: "siemens ag" -> "siemens"."""
    words = canon(name).split()
    while len(words) > 1 and words[-1] in FORMS:
        words.pop()
    return " ".join(words)


def has_form(name: str) -> bool:
    return canon(name) != base(name)


def expand(name: str) -> str | None:
    """The long legal form for a search: "Siemens AG" -> "Siemens Aktiengesellschaft"."""
    words = name.strip().rstrip(".").split()
    if len(words) > 1:
        short = fold(words[-1])
        if short in FORM_LONG and short not in ("co",):
            return " ".join(words[:-1] + [FORM_LONG[short].title()])
    return None


# ---------------------------------------------------------------- records

@dataclass
class Record:
    source: str
    legal_name: str
    registration_id: str | None
    active: bool | None
    status: str
    jurisdiction: str | None
    address: str | None
    incorporated: str | None
    url: str
    country: str | None = None
    lei: str | None = None
    lei_status: str | None = None
    extra: dict = field(default_factory=dict)


def gleif_date(value: str | None) -> str | None:
    """GLEIF stores a local date as UTC midnight of the issuer's zone: 1996-08-27T22:00:00Z is 28 Aug."""
    if not value:
        return None
    try:
        t = dt.datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        return value[:10]
    if t.hour >= 12:
        t += dt.timedelta(days=1)
    return t.date().isoformat()


def from_gleif(r: dict) -> Record:
    a = r["attributes"]
    e, reg = a["entity"], a["registration"]
    addr = e.get("legalAddress") or {}
    status = (e.get("status") or "").upper()
    active = True if status == "ACTIVE" else False if status == "INACTIVE" else None
    exp = (e.get("expiration") or {}).get("reason")
    if exp and active:
        active = False
    line = ", ".join(x for x in [" ".join(addr.get("addressLines") or []), " ".join(
        x for x in (addr.get("postalCode"), addr.get("city")) if x), addr.get("country")] if x)
    words = [f"entity {status or 'unknown'}"] + ([f"expired: {exp}"] if exp else []) + [f"LEI {reg.get('status')}"]
    return Record("GLEIF", e["legalName"]["name"], e.get("registeredAs") or r["id"], active, ", ".join(words),
                  e.get("jurisdiction"), line or None, gleif_date(e.get("creationDate")),
                  f"https://search.gleif.org/#/record/{r['id']}", addr.get("country"), r["id"], reg.get("status"),
                  {"other_names": [n["name"] for n in (e.get("otherNames") or []) + (e.get("transliteratedOtherNames") or [])][:8],
                   "previous_names": [n["name"] for n in e.get("otherNames") or []
                                      if n.get("type") == "PREVIOUS_LEGAL_NAME"][:5],
                   "legal_form": (e.get("legalForm") or {}).get("id"),
                   "lei_renewal_due": (reg.get("nextRenewalDate") or "")[:10] or None})


STALE_LEI_DAYS = 730   # an LEI lapsed this long ago: GLEIF's ACTIVE is answered with low confidence
CH_PAGE = "https://find-and-update.company-information.service.gov.uk/company/"
CH_NUMBER = re.compile(r"(?:\d{8}|(?:SC|NI|OC|SO|NC|LP|SL|R0|IP|SP|RS|FC|SE)\d{6})")
CH_INACTIVE = ("liquidation", "administration", "receivership", "dissolved", "insolvency proceedings", "removed",
               "closed", "converted / closed", "converted/closed")


def stale_lei(rec: Record, today: dt.date | None = None) -> bool:
    """A lapsed LEI whose renewal fell due two years or more ago."""
    due = (rec.extra or {}).get("lei_renewal_due")
    if rec.lei_status != "LAPSED" or not due:
        return False
    try:
        d = dt.date.fromisoformat(due[:10])
    except ValueError:
        return False
    return ((today or dt.date.today()) - d).days >= STALE_LEI_DAYS


def companies_house(f: Fetcher, number: str) -> tuple[bool | None, str] | None:
    """(active, status as written) from Companies House's public page; None when it cannot be read."""
    r = f.get(CH_PAGE + number, ttl=600, headers={"Accept": "text/html"})
    if r.status != 200:
        return None
    m = re.search(rb'id="company-status"[^>]*>\s*([^<]+?)\s*<', r.body)
    if not m:
        return None
    text = m.group(1).decode("utf-8", "ignore").strip()
    low = text.lower()
    if low.startswith("active"):
        return True, text
    if any(low.startswith(x) for x in CH_INACTIVE):
        return False, text
    return None, text  # e.g. "Voluntary arrangement": still trading under an arrangement, not decided here


def check_uk(f: Fetcher, rec: Record) -> Record:
    """A GLEIF record of a UK company, re-read on Companies House, whose status wins when it is clear."""
    number = re.sub(r"\s", "", rec.registration_id or "").upper()
    if rec.source != "GLEIF" or (rec.country or "").upper() != "GB" or not CH_NUMBER.fullmatch(number):
        return rec
    try:
        got = companies_house(f, number)
    except SourceError:
        got = None
    if not got:
        return rec
    active, text = got
    rec.extra = {**(rec.extra or {}), "gleif_status": rec.status}
    rec.source, rec.url, rec.status = "Companies House", CH_PAGE + number, f"company status {text}"
    if active is not None:
        rec.active = active
    return rec


def from_brreg(e: dict, deleted: bool = False) -> Record:
    words = {"konkurs": "bankrupt", "underAvvikling": "under liquidation",
             "underTvangsavviklingEllerTvangsopplosning": "under forced dissolution"}
    flags = [k for k in words if e.get(k)]
    gone = deleted or bool(e.get("slettedato"))
    status = ", ".join([words[f] for f in flags] + ([f"deleted {e.get('slettedato') or ''}".strip()] if gone else [])) or "registered"
    addr = e.get("forretningsadresse") or e.get("postadresse") or {}
    line = ", ".join(x for x in [" ".join(addr.get("adresse") or []), " ".join(
        x for x in (addr.get("postnummer"), addr.get("poststed")) if x), addr.get("landkode")] if x)
    n = e.get("organisasjonsnummer")
    return Record("Brønnøysund Register Centre", e.get("navn") or "", n, not (flags or gone), status, "NO",
                  line or None, e.get("stiftelsesdato") or e.get("registreringsdatoEnhetsregisteret"),
                  f"https://virksomhet.brreg.no/nb/oppslag/enheter/{n}", "NO",
                  extra={"legal_form": (e.get("organisasjonsform") or {}).get("kode")})


def from_sirene(r: dict) -> Record:
    state = r.get("etat_administratif")
    siege = r.get("siege") or {}
    closed = r.get("date_fermeture")
    status = "active (A)" if state == "A" else f"ceased (C){' on ' + closed if closed else ''}" if state == "C" else f"state {state}"
    return Record("INSEE Sirene (recherche-entreprises.api.gouv.fr)", r.get("nom_raison_sociale") or r.get("nom_complet") or "",
                  r.get("siren"), True if state == "A" else False if state == "C" else None, status, "FR",
                  siege.get("adresse"), r.get("date_creation"),
                  f"https://annuaire-entreprises.data.gouv.fr/entreprise/{r.get('siren')}", "FR",
                  extra={"legal_form": r.get("nature_juridique"), "trade_name": r.get("nom_complet")})


# ---------------------------------------------------------------- sources

def _json(f: Fetcher, url: str, what: str, ok=(200,)) -> tuple[int, dict | None]:
    r = f.get(url, ttl=600)
    if r.status in ok:
        return r.status, r.json()
    if r.status in (404, 410):
        return r.status, (r.json() if r.body[:1] == b"{" else None)
    if r.status in (400, 422):
        return r.status, None
    raise SourceError(f"{what} answered HTTP {r.status}")


def gleif_search(f: Fetcher, params: dict[str, str]) -> list[Record]:
    q = urllib.parse.urlencode({**params, "page[size]": "50"})
    _, d = _json(f, f"{GLEIF}?{q}", "GLEIF")
    return [from_gleif(r) for r in (d or {}).get("data") or []]


def gleif_lei(f: Fetcher, lei: str) -> Record | None:
    st, d = _json(f, f"{GLEIF}/{lei}", "GLEIF")
    return from_gleif(d["data"]) if st == 200 and d else None


def brreg_number(f: Fetcher, orgnr: str) -> Record | None:
    st, d = _json(f, f"{BRREG}/{orgnr}", "Brønnøysund")
    if st == 200 and d:
        return from_brreg(d)
    if st == 410 and d:  # removed from the register: Brønnøysund still answers with the deletion date
        return from_brreg(d, deleted=True)
    return None


def brreg_search(f: Fetcher, name: str) -> list[Record]:
    _, d = _json(f, f"{BRREG}?{urllib.parse.urlencode({'navn': name, 'size': 50})}", "Brønnøysund")
    return [from_brreg(e) for e in ((d or {}).get("_embedded") or {}).get("enheter") or []]


def sirene_search(f: Fetcher, q: str) -> list[Record]:
    _, d = _json(f, f"{SIRENE}?{urllib.parse.urlencode({'q': q, 'per_page': 25})}", "recherche-entreprises")
    return [from_sirene(r) for r in (d or {}).get("results") or []]


# ---------------------------------------------------------------- identifiers and choice

LEI_RE = re.compile(r"\b([A-Z0-9]{18}[0-9]{2})\b")


def valid_lei(s: str) -> bool:
    digits = "".join(str(int(c, 36)) for c in s)
    return int(digits) % 97 == 1


def find_lei(text: str) -> str | None:
    for m in LEI_RE.finditer(text.upper()):
        if re.search(r"[A-Z]", m.group(1)) and valid_lei(m.group(1)):
            return m.group(1)
    return None


def looks_like_number(text: str) -> bool:
    """A register number rather than a name: mostly digits, e.g. "00445790", "HRB 6684", "923 609 016"."""
    t = text.strip()
    digits = sum(c.isdigit() for c in t)
    return digits >= 4 and digits >= len(re.sub(r"[\s.\-/]", "", t)) * 0.5


def pick(cands: list[Record], name: str) -> tuple[list[Record], str]:
    """The records whose name is this company, best kind of match first, and how they matched."""
    want, want_base = canon(name), base(name)
    exact = [c for c in cands if canon(c.legal_name) == want or any(canon(n) == want for n in c.extra.get("other_names", ()))]
    if exact:
        if all(canon(c.legal_name) != want and any(canon(n) == want for n in c.extra.get("previous_names", ()))
               for c in exact):
            return exact, "previous legal name (the entity has since been renamed)"
        return exact, "exact legal name"
    if has_form(name):  # "Siemens AG" must not become "Siemens GmbH"
        return [], ""
    same = [c for c in cands if base(c.legal_name) == want_base]
    return same, "same name with a legal form"


def home(c: Record) -> str:
    """The country a record belongs to: its address country, else the country part of its jurisdiction."""
    return (c.country or (c.jurisdiction or "").split("-")[0] or "?").upper()


def settle(found: list[Record], where: Where | None = None) -> tuple[Record | None, list[Record], str]:
    """(answer, namesakes, note). None when namesakes disagree and nothing breaks the tie, or when no
    place was given and the namesakes are in different countries (they are different companies)."""
    uniq = {(c.source, c.registration_id, c.lei): c for c in found}
    found = list(uniq.values())
    if len(found) == 1:
        return found[0], [], ""
    statuses = {c.active for c in found}
    ranked = sorted(found, key=lambda c: (c.lei_status == "ISSUED", c.active is True), reverse=True)
    if where is None and len({home(c) for c in found}) > 1:
        return None, ranked, "companies with this name are registered in different countries"
    if len(statuses) == 1:
        return ranked[0], ranked[1:], f"{len(found)} registered entities share this name and status"
    issued = [c for c in found if c.lei_status == "ISSUED"]
    if len(issued) == 1:
        return issued[0], [c for c in found if c is not issued[0]], \
            "namesakes disagree on status; the one with a current LEI registration is answered"
    return None, ranked, "namesakes in this jurisdiction disagree on status"


def lookup(company: str, where: Where | None, f: Fetcher) -> tuple[list[Record], list[str], str]:
    """(records found for the company, sources asked, how it matched)."""
    asked: list[str] = []
    lei = find_lei(company)
    if lei:
        asked.append("GLEIF")
        rec = gleif_lei(f, lei)
        return ([rec] if rec else []), asked, "LEI"
    digits = re.sub(r"[\s.\-]", "", company)
    if where and where.country == "NO" and re.fullmatch(r"\d{9}", digits):
        asked.append("Brønnøysund")
        rec = brreg_number(f, digits)
        return ([rec] if rec else []), asked, "organisation number"
    if where and where.country == "FR" and re.fullmatch(r"\d{9}|\d{14}", digits):
        asked.append("Sirene")
        recs = [r for r in sirene_search(f, digits[:9]) if r.registration_id == digits[:9]]
        return recs, asked, "SIREN"
    if where and looks_like_number(company):
        asked.append("GLEIF")
        recs = gleif_search(f, {"filter[entity.registeredAs]": company.strip()})
        norm = lambda s: re.sub(r"[\s.\-/]", "", s or "").lstrip("0").upper()
        recs = [r for r in recs if in_jurisdiction(where, r.jurisdiction, r.country)
                and norm(r.registration_id) == norm(company)]
        return recs, asked, "register number"
    if where and where.country in ("NO", "FR"):
        asked.append("Brønnøysund" if where.country == "NO" else "Sirene")
        recs = brreg_search(f, company) if where.country == "NO" else sirene_search(f, company)
        got, how = pick(recs, company)
        if got:
            return got, asked, how
    asked.append("GLEIF")
    country = {"filter[entity.legalAddress.country]": where.country} if where else {}
    seen: list[Record] = []
    queries = [{"filter[entity.legalName]": company, **country}]
    long = expand(company)
    if long:
        queries.append({"filter[entity.names]": long, **country})
    sv = re.fullmatch(r"(.+?)\s+AB(?:\s*\(publ\))?\.?", company.strip(), re.I)
    if sv:  # Swedish legal names put the form first: "Volvo AB" is registered as "Aktiebolaget Volvo"
        queries.append({"filter[entity.legalName]": f"Aktiebolaget {sv.group(1)}", **country})
    queries.append({"filter[entity.names]": company, **country})
    if where:
        queries.append({"filter[entity.legalName]": company})  # registered in one place, address in another
    for q in queries:
        seen += gleif_search(f, q)
        inside = [r for r in seen if where is None or in_jurisdiction(where, r.jurisdiction, r.country)]
        got, how = pick(inside, company)
        if got:
            return got, asked, how
    if where:  # a short or common name ("Petrobras", "Evergrande"): GLEIF's full-text search, in that country
        got = by_word(gleif_search(f, {"filter[fulltext]": company, **country}), company, where)
        if got:
            return [got], asked, "name found inside the registered legal name"
        # Not in the place asked: many groups are incorporated elsewhere (Tencent, asked as Hong Kong, is a
        # Cayman Islands company). An exact name match worldwide is answered, with its real jurisdiction stated.
        world: list[Record] = []
        for q in () if where.sub else ({"filter[entity.names]": company}, {"filter[entity.legalName]": company}):
            world += gleif_search(f, q)
            got, how = pick(world, company)
            if got and len({home(c) for c in got}) == 1 and home(got[0]) != where.country:
                return got, asked, f"{how}; registered in {home(got[0])}, not {where.label()} as asked"
    return [], asked, ""


NOT_A_COMPANY = re.compile(r"\b(?:fund|fundo|fonds|fondo|pension|trust|ssas|plan|benevolent|portfolio|etf|"
                           r"investimento|investment fund|sicav|ucits)\b", re.I)


def by_word(cands: list[Record], name: str, where: Where) -> Record | None:
    """One company whose legal name holds every word asked, in this country. Funds and pension plans that
    carry a company's name are not that company. Several left: they must agree on status, and the one
    whose name ends with the words asked (PETROLEO BRASILEIRO S A PETROBRAS), else the shortest, is taken."""
    words = canon(name).split()
    if not words:
        return None
    pat = re.compile(r"\b" + r"\s+".join(map(re.escape, words)) + r"\b")
    ok = [c for c in cands if c.active is not None and in_jurisdiction(where, c.jurisdiction, c.country)
          and pat.search(canon(c.legal_name)) and not NOT_A_COMPANY.search(c.legal_name)]
    if not ok or len({c.active for c in ok}) > 1:
        return None
    ok.sort(key=lambda c: (not canon(c.legal_name).endswith(" ".join(words)), c.lei_status != "ISSUED",
                           len(c.legal_name)))
    return ok[0]


# ---------------------------------------------------------------- the endpoint

EMPTY = {"legal_name": None, "registration_id": None, "active": None, "jurisdiction": None,
         "registered_address": None, "incorporated": None}


def split_request(body: dict) -> tuple[str | None, str | None]:
    flat = P.flatten(body)
    company = next((flat[k].strip() for k in ("company", "company_name", "name", "entity", "lei", "registration_id",
                                               "organisation_number", "organization_number", "id")
                    if isinstance(flat.get(k), str) and flat[k].strip()), None)
    juris = next((flat[k].strip() for k in ("jurisdiction", "country", "state", "registry", "region")
                  if isinstance(flat.get(k), str) and flat[k].strip()), None)
    if company is None:  # free text: "Is Equinor ASA (Norway) still active?"
        for t in P.candidates(body, ()):
            if juris and t == juris:  # the jurisdiction alone is not a company
                continue
            m = re.search(r"(?:is|check|look\s*up)?\s*\"?(.+?)\"?\s*(?:\(([^)]+)\)|,\s*([A-Za-z .]+)$|\s+in\s+([A-Za-z .]+?))?"
                          r"\s*(?:still\s+)?(?:active|registered|in good standing|dissolved)?\s*\??$", t, re.I)
            if m and m.group(1).strip():
                company = m.group(1).strip()
                juris = juris or next((g for g in m.groups()[1:] if g), None)
                break
    if company:
        m = re.fullmatch(r"(.+?)\s*\(([^)]+)\)\s*", company)   # "Equinor ASA (Norway)" or "Tesco PLC (00445790)"
        if m:
            inner = m.group(2)
            if parse_jurisdiction(inner) and not juris:
                company, juris = m.group(1), inner
            elif find_lei(inner) or looks_like_number(inner):
                company = inner
    return (company[:256] if company else None), (juris[:256] if juris else None)


def handle(body: dict, f: Fetcher) -> Answer:
    company, juris_text = split_request(body)
    if not company:
        raise MissingParam("no company name or identifier in `company`")
    where = parse_jurisdiction(juris_text)
    if juris_text and where is None and not find_lei(company):
        return unverified(dict(EMPTY), f"The jurisdiction {juris_text!r} is not one this service recognises "
                          "(give a country, a US state or a Canadian province). Nothing was guessed.")
    found, asked, how = lookup(company, where, f)
    if not found:
        place = f" in {where.label()}" if where else ""
        return unverified(dict(EMPTY), f"{company} was not found{place} in {', '.join(asked)}. Not found is not "
                          "the same as inactive, so active is left empty.",
                          limitations=["GLEIF holds only entities with an LEI; many small companies have none."
                                       if "GLEIF" in asked else "Only the national register was searched."])
    rec, namesakes, note = settle(found, where)
    if rec is not None:
        rec = check_uk(f, rec)
        stale = rec.source == "GLEIF" and rec.active is True and stale_lei(rec)
        if stale:
            # GLEIF's entity status is still the only register status we hold, so it is answered, with lower
            # confidence and the lapse stated. (UK companies were already read on Companies House above.)
            rec.status += f" since {rec.extra['lei_renewal_due']}"
            note = (note + "; " if note else "") + ("the LEI lapsed two or more years ago, so this is GLEIF's last "
                                                   "reported entity status, not a fresh check")
    others = [f"{c.legal_name} ({c.registration_id}, {c.jurisdiction}): {c.status}" for c in namesakes[:5]]
    if rec is None:
        why = (f"{len(found)} entities named {company} are registered in different countries "
               f"({', '.join(sorted({home(c) for c in found}))}), so none is chosen. Give a country or the "
               "registration number to decide." if where is None and len({home(c) for c in found}) > 1 else
               f"{len(found)} entities named {company} in {where.label() if where else 'the register'} "
               "disagree on status, so none is chosen. Give the registration number to decide.")
        ans = unverified(dict(EMPTY), why,
                         evidence=[Evidence(c.source, c.url, c.status) for c in found[:5]])
        ans.extra = {"namesakes": others}
        return ans
    fields = {"legal_name": rec.legal_name, "registration_id": rec.registration_id, "active": rec.active,
              "jurisdiction": rec.jurisdiction, "registered_address": rec.address, "incorporated": rec.incorporated}
    state = {True: "active", False: "inactive", None: "of unknown status"}[rec.active]
    reason = (f"{rec.legal_name} ({rec.registration_id}, {rec.jurisdiction}) is {state} in {rec.source}: {rec.status}"
              + (f"; matched by {how}" if how else "") + (f"; {note}" if note else "") + ".")
    extra = {"lei": rec.lei, "register_status": rec.status, "matched_by": how, **{k: v for k, v in rec.extra.items() if v}}
    if canon(rec.legal_name) != canon(company):  # e.g. a Japanese legal name found by its Latin name
        alias = next((n for n in rec.extra.get("other_names", ()) if canon(n) == canon(company)), None)
        if alias:
            extra["name_as_asked"] = alias
    if others:
        extra["namesakes"] = others
    ans = Answer(fields=fields, verified=rec.active is not None, label=state if rec.active is not None else "unknown",
                 confidence=(0.6 if stale else 0.8 if rec.lei_status not in (None, "ISSUED") else 0.9 if note else 0.97)
                 if rec.active is not None else 0.0, reason=reason,
                 evidence=[Evidence(rec.source, rec.url, rec.status)], extra=extra)
    if rec.source == "Companies House":
        ans.evidence.append(Evidence("GLEIF", f"https://search.gleif.org/#/record/{rec.lei}", rec.extra["gleif_status"]))
    if rec.source == "GLEIF":
        ans.limitations.append("Status is the GLEIF entity status reported by the LEI issuer, not a national "
                               "register's own good-standing certificate.")
        lei_note = {"LAPSED": "the LEI was not renewed, so the issuer has not re-checked this record recently",
                    "RETIRED": "the LEI was retired, which usually follows the entity ceasing or merging",
                    "MERGED": "the entity merged into another",
                    "ANNULLED": "the LEI was issued in error and annulled"}.get(rec.lei_status or "")
        if rec.lei_status and rec.lei_status != "ISSUED":
            ans.limitations.append(f"The LEI registration is {rec.lei_status}: {lei_note or 'not current'}.")
    return ans


# ---------------------------------------------------------------- ownership (GLEIF Level 2)

OWNERSHIP_EMPTY = {"lei": None, "legal_name": None, "direct_parent": None, "ultimate_parent": None,
                   "children": [], "children_total": 0}
EXCEPTIONS = {"NATURAL_PERSONS": "it is controlled by natural persons",
              "NON_CONSOLIDATING": "its parent does not prepare consolidated accounts",
              "NO_KNOWN_PERSON": "there is no known controlling person",
              "NON_PUBLIC": "the parent's identity is not public",
              "BINDING_LEGAL_COMMITMENTS": "legal commitments prevent disclosure",
              "LEGAL_OBSTACLES": "legal obstacles prevent disclosure",
              "DISCLOSURE_DETRIMENTAL": "disclosure would be detrimental",
              "DETRIMENT_NOT_EXCLUDED": "detriment is not excluded",
              "CONSENT_NOT_OBTAINED": "consent was not obtained"}


def _entity(r: dict) -> dict:
    e = r["attributes"]["entity"]
    return {"lei": r["id"], "name": e["legalName"]["name"], "jurisdiction": e.get("jurisdiction"),
            "status": e.get("status"), "url": f"https://search.gleif.org/#/record/{r['id']}"}


def _related(f: Fetcher, lei: str, rel: str) -> tuple[list[dict], int, str | None]:
    """Related records, their total, and the reporting-exception reason when no parent is reported."""
    st, d = _json(f, f"{GLEIF}/{lei}/{rel}?page%5Bsize%5D=25", "GLEIF", ok=(200, 404))
    data = (d or {}).get("data") if st == 200 else None
    rows = data if isinstance(data, list) else [data] if data else []
    total = ((d or {}).get("meta") or {}).get("pagination", {}).get("total", len(rows)) if st == 200 else 0
    why = None
    if not rows and rel.endswith("parent"):
        st2, x = _json(f, f"{GLEIF}/{lei}/{rel}-reporting-exception", "GLEIF", ok=(200, 404))
        if st2 == 200 and x and x.get("data"):
            why = (x["data"].get("attributes") or {}).get("reason")
    return [_entity(r) for r in rows], total, why


def handle_ownership(body: dict, f: Fetcher) -> Answer:
    """Who owns an entity and whom it owns, as reported to GLEIF (accounting consolidation)."""
    lei = find_lei(str(body.get("lei") or "")) or find_lei(str(body.get("company") or body.get("name") or ""))
    if not lei:
        company, juris_text = split_request(body)
        if not company:
            raise MissingParam("no LEI or company name in `lei` or `company`")
        found, _, _ = lookup(company, parse_jurisdiction(juris_text), f)
        rec = settle(found, parse_jurisdiction(juris_text))[0] if found else None
        lei = rec.lei if rec else None
        if not lei:
            return unverified(dict(OWNERSHIP_EMPTY), f"No single LEI holder named {company} was found, so its "
                              "ownership cannot be read from GLEIF. Give the LEI to decide.")
    self_rec = gleif_lei(f, lei)
    if self_rec is None:
        return unverified(dict(OWNERSHIP_EMPTY), f"GLEIF holds no record for LEI {lei}.")
    direct, _, why_d = _related(f, lei, "direct-parent")
    ultimate, _, why_u = _related(f, lei, "ultimate-parent")
    kids, total, _ = _related(f, lei, "direct-children")
    fields = {"lei": lei, "legal_name": self_rec.legal_name, "direct_parent": direct[0] if direct else None,
              "ultimate_parent": ultimate[0] if ultimate else None, "children": kids, "children_total": total}
    parts = [f"{self_rec.legal_name} (LEI {lei})"]
    parts.append(f"direct parent {direct[0]['name']}" if direct else
                 f"no direct parent reported ({EXCEPTIONS.get(why_d or '', why_d or 'no reason given')})")
    if ultimate and (not direct or ultimate[0]["lei"] != direct[0]["lei"]):
        parts.append(f"ultimate parent {ultimate[0]['name']}")
    parts.append(f"{total} direct subsidiar{'y' if total == 1 else 'ies'} reported")
    lim = ["Only relationships reported to GLEIF are listed: accounting consolidation, not every shareholding.",
           "Subsidiaries without an LEI do not appear."]
    if total > len(kids):
        lim.append(f"The first {len(kids)} of {total} direct subsidiaries are listed.")
    ev = [Evidence("GLEIF Global LEI Index (Level 2 relationships)", self_rec.url, "relationship records")]
    ev += [Evidence("GLEIF", x["url"], f"{k}: {x['name']}") for k, x in (("direct parent", fields["direct_parent"]),
                                                                       ("ultimate parent", fields["ultimate_parent"])) if x]
    ans = Answer(fields=fields, verified=True, label="reported", confidence=0.95,
                 reason="; ".join(parts) + ".", evidence=ev, limitations=lim)
    ans.extra = {"parent_exception": why_d} if why_d else {}
    return ans


def _hq(body: dict, f: Fetcher) -> Answer:
    from .wikihq import handle_hq
    return handle_hq(body, f)


SERVICE = Service(
    slug="company-register-check",
    name="Company Register Check (Brønnøysund, Sirene, GLEIF) by AdversarialEval",
    version="1.0.0",
    description=("Whether a company is active in its register, read live from official sources: Norway's "
                 "Brønnøysund Register Centre, France's INSEE Sirene directory and the Global LEI Index "
                 "(GLEIF) for every other jurisdiction, including US states and Canadian provinces. A name or "
                 "an identifier (LEI, Norwegian organisation number, SIREN/SIRET or a register number such as "
                 "HRB 6684) returns the registered legal name, the identifier, active, the jurisdiction, the "
                 "registered address and the incorporation date. Legal forms are compared written one way "
                 "(\"Siemens AG\" is \"Siemens Aktiengesellschaft\"; \"Siemens Energy AG\" is another company). "
                 "Bankrupt, liquidating, ceased, dissolved or deleted is inactive; a lapsed LEI alone is not. "
                 "A company the register does not hold is not found, never inactive, and namesakes that "
                 "disagree on status are listed instead of guessed between."),
    endpoints=[
        Endpoint(path="/company", intent="CORPORATE_REGISTRY_LOOKUP_GENERAL",
                 description=("Look up one company by name or identifier in the register of its jurisdiction. "
                              "Returns legal_name, registration_id, active, jurisdiction, registered_address and "
                              "incorporated, with the register's own status words."),
                 params=[Param("company", "string", "Company name or registry identifier (LEI, organisation number, SIREN, register number)"),
                         Param("jurisdiction", "string", "Country or jurisdiction of registration, e.g. Norway, FR, Delaware, US-CA")],
                 handler=handle,
                 output={"legal_name": "legal_name", "registration_id": "registration_id", "active": "active",
                         "jurisdiction": "jurisdiction", "registered_address": "registered_address",
                         "incorporated": "incorporated"},
                 empty=dict(EMPTY)),
        Endpoint(path="/ownership", intent="CORPORATE_OWNERSHIP",
                 description=("Who owns a company and whom it owns, as reported to GLEIF (accounting consolidation): "
                              "direct parent, ultimate parent and direct subsidiaries with their LEIs, or the "
                              "reported reason when no parent is disclosed. Not part of the registered Miner."),
                 params=[Param("lei", "string", "LEI of the company", required=False),
                         Param("company", "string", "Company name, when the LEI is not known", required=False)],
                 handler=handle_ownership,
                 output={"direct_parent": "direct_parent", "ultimate_parent": "ultimate_parent", "children": "children"},
                 empty=dict(OWNERSHIP_EMPTY)),
        Endpoint(path="/headquarters", intent="ORGANISATION_HEADQUARTERS",
                 description=("Where an organisation is headquartered, from Wikidata (P159) with coordinates, for "
                              "placing it on a map when no register address is known. Not part of the registered Miner."),
                 params=[Param("company", "string", "Organisation name"),
                         Param("jurisdiction", "string", "Country to prefer among namesakes, e.g. Australia", required=False)],
                 handler=_hq,
                 output={"headquarters": "headquarters", "lat": "lat", "lon": "lon", "country_code": "country_code"},
                 empty={"headquarters": None, "lat": None, "lon": None, "country_code": None}),
    ],
    register=("CORPORATE_REGISTRY_LOOKUP_GENERAL",),
    sources=[Source("Brønnøysund Register Centre, Enhetsregisteret API", "https://data.brreg.no/enhetsregisteret/api/docs/index.html",
                    "Norwegian Licence for Open Government Data (NLOD)"),
             Source("Recherche d'entreprises API (INSEE Sirene)", "https://recherche-entreprises.api.gouv.fr/docs/",
                    "Licence Ouverte / Etalab 2.0"),
             Source("GLEIF Global LEI Index API", "https://api.gleif.org/api/v1", "CC0 1.0")],
    limitations=["Outside Norway and France, only entities that hold an LEI can be found.",
                 "Status comes from the register or the LEI issuer; it is not a legal certificate of good standing."],
)
