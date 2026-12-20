"""Official Sanctions Screen: is a name on the OFAC or UN sanctions lists, read from the publishers?

Intent:
  /screen  SANCTIONS_SCREENING_MATCH_GENERAL  name, matched, matches, lists, match_score

Lists, downloaded from their publishers and re-read every hour:
  - OFAC Specially Designated Nationals (SDN) list, primary names and a.k.a. names
  - OFAC Consolidated (non-SDN) list: SSI, NS-MBS, CMIC, FSE, PLC and the other non-SDN programs
  - UN Security Council Consolidated List, names, aliases and original-script names
  - Canada's Consolidated Autonomous Sanctions List (SEMA and JVCFOA), names, aliases, vessels

How a name is compared:
  1. Both sides are folded the same way: accents removed, Cyrillic transliterated, punctuation and
     case dropped, and legal forms ("JSC", "Ltd", "Aktiengesellschaft") and name particles ("al",
     "bin", "van") left out of the comparison.
  2. Word order does not matter: "Vladimir Putin" is compared with "PUTIN, Vladimir Vladimirovich"
     word by word. A word matches exactly, by a close spelling (Jaro-Winkler 0.88 or more, words of
     four letters or more), by the same consonants in a long word ("Hezbollah" and "Hizballah"), or
     as an initial.
  3. A listed name is a match when every word of the query is found in it, the words found are
     close (average 0.92 or more), and they cover at least half of the listed name (two fifths
     when the spelling is exact). A one-word query matches only a listed name that is that one word,
     an entity whose first distinctive word it is (for example "Rosneft"), or a person whose listed
     surname it is (for example "Deripaska"), and only when that word is rare on the lists.
  4. IMO numbers and digital currency addresses are matched exactly against the identifiers the
     lists publish.
match_score is the best score from 0 to 1. Every match scores 0.9 or more, and a name below the rule
scores less than 0.9 and is returned under possible_matches, not as a match. A name match is a
screening hit, not proof that two people are the same.

An answer is verified when a list matched, or when every list was read and none matched. When a list
could not be read and nothing matched, matched is null: a clear answer needs every list.
"""
from __future__ import annotations

import csv
import io
import re
import threading
import time
import unicodedata
import xml.etree.ElementTree as ET
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field

from ..kit import params as P
from ..kit.answer import Answer, Evidence, unverified, utc_now
from ..kit.http import Fetcher, SourceError
from ..kit.service import Endpoint, MissingParam, Param, Service, Source

OFAC = "https://sanctionslistservice.ofac.treas.gov/api/PublicationPreview/exports"
UN_XML = "https://scsanctions.un.org/resources/xml/en/consolidated.xml"
SDN, CONS, UN = "OFAC SDN", "OFAC Consolidated (non-SDN)", "UN Security Council Consolidated List"
CA = "Canada Consolidated Autonomous Sanctions List"
CA_XML = ("https://www.international.gc.ca/world-monde/assets/office_docs/international_relations-"
          "relations_internationales/sanctions/sema-lmes.xml")
LIST_URLS = {
    SDN: (f"{OFAC}/SDN.CSV", f"{OFAC}/ALT.CSV"),
    CONS: (f"{OFAC}/CONS_PRIM.CSV", f"{OFAC}/CONS_ALT.CSV"),
    UN: (UN_XML,),
    CA: (CA_XML,),
}
LIST_PAGES = {
    SDN: "https://sanctionssearch.ofac.treas.gov/",
    CONS: "https://ofac.treasury.gov/consolidated-sanctions-list-non-sdn-lists",
    UN: "https://main.un.org/securitycouncil/en/content/un-sc-consolidated-list",
    CA: "https://www.international.gc.ca/world-monde/international_relations-relations_internationales/sanctions/consolidated-consolide.aspx?lang=eng",
}
REFRESH = 3600.0       # seconds between re-reads of a list
STALE_OK = 24 * 3600.0  # a list that cannot be re-read is still used for a day, and the answer says so
MAX_LIST_BYTES = 16_000_000

MATCH_AT = 0.9
POSSIBLE_AT = 0.75
TOKEN_SIM = 0.88

# Name particles and legal forms: kept for display, left out of the comparison.
PARTICLES = {"al", "el", "ul", "ad", "as", "an", "bin", "ibn", "bint", "ben", "de", "da", "del", "der",
             "di", "du", "la", "le", "van", "von", "y", "the", "of", "and"}
LEGAL = {"ltd", "limited", "llc", "inc", "incorporated", "co", "company", "corp", "corporation", "plc",
         "jsc", "pjsc", "ojsc", "cjsc", "ooo", "oao", "zao", "ao", "pao", "tov", "gmbh", "ag", "sa", "sas",
         "sarl", "srl", "spa", "bv", "nv", "asa", "ab", "oy", "oyj", "kft", "sro", "fze", "fzco", "fzc",
         "fzllc", "llp", "lp", "pte", "pvt", "private", "public", "joint", "stock", "open", "closed",
         "aktiengesellschaft", "societe", "anonyme", "sociedad", "anonima", "limitada", "ltda", "cia",
         "jv", "est", "establishment", "ojs", "unitary", "enterprise", "federal", "state"}
TITLES = {"mr", "mrs", "ms", "dr", "sir", "sheikh", "shaykh", "sheik", "ayatollah", "imam", "mullah", "haji",
          "hajji", "president", "general", "gen", "colonel", "col", "major", "captain", "prince", "king",
          "emir", "amir", "maulana", "mawlawi", "mufti", "ustadh", "professor", "prof", "eng", "engineer"}
STOP = PARTICLES | LEGAL | TITLES
# Words too common to identify an entity on their own ("Bank", "Group").
GENERIC = {"bank", "group", "holding", "holdings", "international", "trading", "trade", "industries",
           "industry", "industrial", "oil", "gas", "energy", "shipping", "airlines", "air", "investment",
           "investments", "services", "service", "national", "general", "global", "import", "export",
           "management", "development", "construction", "technology", "technologies", "petroleum",
           "commercial", "foundation", "organization", "organisation", "association", "ministry",
           "university", "institute", "research", "scientific", "center", "centre", "logistics",
           "marine", "maritime", "finance", "financial", "capital", "partners", "agency", "office"}
RARE_DF = 25       # a one-word entity query must name a word that heads at most this many entries
RARE_SURNAME = 4   # a one-word person query must be a surname listed on at most this many people
# Surnames shared by millions: on their own they identify nobody, so they never match alone.
COMMON_SURNAMES = {"smith", "johnson", "williams", "brown", "jones", "garcia", "miller", "davis", "rodriguez",
                   "martinez", "hernandez", "lopez", "gonzalez", "wilson", "anderson", "thomas", "taylor",
                   "moore", "jackson", "martin", "white", "harris", "clark", "lewis", "walker", "young",
                   "perez", "sanchez", "ramirez", "torres", "flores", "rivera", "gomez", "diaz", "morales",
                   "reyes", "cruz", "ortiz", "gutierrez", "chavez", "ivanov", "smirnov", "kuznetsov", "popov",
                   "petrov", "sokolov", "volkov", "kozlov", "novikov", "morozov", "wang", "zhang", "chen",
                   "yang", "huang", "zhao", "zhou", "kumar", "singh", "sharma", "patel", "khan", "ahmed",
                   "hassan", "hussein", "hussain", "mohammed", "muhammad", "mohamed", "ali", "ibrahim",
                   "abdullah", "rahman", "kim", "park", "choi", "nguyen", "tran", "pham", "muller", "schmidt",
                   "schneider", "fischer", "weber", "meyer", "wagner", "becker", "rossi", "russo", "silva",
                   "santos", "oliveira", "souza", "pereira", "costa", "ferreira", "dubois", "bernard", "moreau"}

CYRILLIC = {"а": "a", "б": "b", "в": "v", "г": "g", "д": "d", "е": "e", "ё": "e", "ж": "zh", "з": "z",
            "и": "i", "й": "y", "к": "k", "л": "l", "м": "m", "н": "n", "о": "o", "п": "p", "р": "r",
            "с": "s", "т": "t", "у": "u", "ф": "f", "х": "kh", "ц": "ts", "ч": "ch", "ш": "sh",
            "щ": "shch", "ъ": "", "ы": "y", "ь": "", "э": "e", "ю": "yu", "я": "ya", "і": "i", "ї": "yi",
            "є": "ye", "ґ": "g", "ў": "u"}
CYR_TABLE = str.maketrans(CYRILLIC)

IMO_RE = re.compile(r"\bIMO\s*(?:number\s*)?(\d{7})\b", re.I)
WALLET_RE = re.compile(r"Digital Currency Address - ([A-Z0-9]+) ([A-Za-z0-9]{20,})")
WALLET_TOKEN = re.compile(r"\b(?:0x[0-9a-fA-F]{40}|[13][1-9A-HJ-NP-Za-km-z]{25,34}|bc1[0-9a-z]{25,62}"
                          r"|T[1-9A-HJ-NP-Za-km-z]{33}|[A-Za-z0-9]{40,100})\b")


# ---------------------------------------------------------------- folding and similarity

def fold(text: str) -> str:
    """Lowercase ASCII words: accents removed, Cyrillic transliterated, punctuation dropped."""
    t = (text or "").lower().translate(CYR_TABLE)
    t = unicodedata.normalize("NFKD", t)
    t = "".join(c for c in t if not unicodedata.combining(c))
    t = re.sub(r"['’`´ʼ]", "", t)          # O'Brien -> obrien
    t = re.sub(r"[^a-z0-9]+", " ", t)
    return t.strip()


def content_tokens(text: str) -> tuple[str, ...]:
    words = fold(text).split()
    kept = tuple(w for w in words if w not in STOP)
    return kept or tuple(words)


def jaro_winkler(a: str, b: str) -> float:
    if a == b:
        return 1.0
    la, lb = len(a), len(b)
    if not la or not lb:
        return 0.0
    window = max(la, lb) // 2 - 1
    am, bm = [False] * la, [False] * lb
    m = 0
    for i, c in enumerate(a):
        for j in range(max(0, i - window), min(lb, i + window + 1)):
            if not bm[j] and b[j] == c:
                am[i] = bm[j] = True
                m += 1
                break
    if not m:
        return 0.0
    t, k = 0, 0
    for i in range(la):
        if am[i]:
            while not bm[k]:
                k += 1
            if a[i] != b[k]:
                t += 1
            k += 1
    jaro = (m / la + m / lb + (m - t / 2) / m) / 3
    prefix = 0
    for x, y in zip(a[:4], b[:4]):
        if x != y:
            break
        prefix += 1
    return jaro + prefix * 0.1 * (1 - jaro)


def skeleton(t: str) -> str:
    """First letter, then the consonants with doubles collapsed: hezbollah and hizballah -> hzbl h."""
    rest = re.sub(r"[aeiouyhw]", "", t[1:])
    return t[0] + re.sub(r"(.)\1+", r"\1", rest)


def token_sim(q: str, l: str) -> float:
    if q == l:
        return 1.0
    if q.isdigit() or l.isdigit():
        return 0.0                         # numbers ("Long Xing 627") must be exact
    if len(q) == 1:                        # the query gives an initial: "V. Putin"
        return 0.9 if q[0] == l[0] else 0.0
    if len(l) == 1:                        # a listed initial never stands for a whole query word
        return 0.0
    if min(len(q), len(l)) < 4 or abs(len(q) - len(l)) >= 3:
        return 0.0                         # "Ivanov" is not "Ivanovich": a patronymic is not a surname
    s = jaro_winkler(q, l)
    if s >= TOKEN_SIM:
        return s
    if min(len(q), len(l)) >= 6 and abs(len(q) - len(l)) <= 2 and len(skeleton(q)) >= 4 and skeleton(q) == skeleton(l):
        return TOKEN_SIM + 0.02
    return 0.0


def align(q: tuple[str, ...], l: tuple[str, ...]) -> list[float]:
    """Best one-to-one word pairing, greedily from the closest pair; one similarity per query word."""
    pairs = sorted(((token_sim(a, b), i, j) for i, a in enumerate(q) for j, b in enumerate(l)), reverse=True)
    used_q, used_l, sims = set(), set(), [0.0] * len(q)
    for s, i, j in pairs:
        if s <= 0:
            break
        if i in used_q or j in used_l:
            continue
        used_q.add(i)
        used_l.add(j)
        sims[i] = s
    return sims


# ---------------------------------------------------------------- the lists

@dataclass
class Entry:
    list: str
    uid: str
    name: str
    kind: str
    programs: str
    ids: set[str] = field(default_factory=set)


@dataclass
class NameRec:
    entry: int
    display: str
    tokens: tuple[str, ...]
    weak: bool = False


def _ofac_rows(raw: bytes) -> list[list[str]]:
    text = raw.decode("utf-8", "replace").replace("\x1a", "")
    out = []
    for row in csv.reader(io.StringIO(text)):
        if row and row[0].strip().isdigit():
            out.append([("" if c.strip() == "-0-" else c.strip()) for c in row])
    return out


def parse_ofac(list_name: str, prim: bytes, alt: bytes) -> tuple[list[Entry], list[tuple[str, str, bool]]]:
    """Entries and (uid, alias, weak) rows from OFAC's SDN.CSV/ALT.CSV (or CONS_PRIM/CONS_ALT)."""
    entries, aliases = [], []
    for r in _ofac_rows(prim):
        if len(r) < 4 or not r[1]:
            continue
        remarks = r[11] if len(r) > 11 else ""
        ids = {m.lower() for m in IMO_RE.findall(remarks)}
        ids |= {w.lower() for _, w in WALLET_RE.findall(remarks)}
        kind = r[2] or "entity"
        entries.append(Entry(list_name, r[0], r[1], kind, r[3].replace("] [", ", "), ids))
    for r in _ofac_rows(alt):
        if len(r) >= 4 and r[3]:
            aliases.append((r[0], r[3], False))   # ALT.CSV holds OFAC's strong a.k.a. names
    if not entries:
        raise SourceError(f"{list_name}: the list file had no entries")
    return entries, aliases


def parse_canada(raw: bytes) -> tuple[list[Entry], list[tuple[str, str, bool]]]:
    root = ET.fromstring(raw)
    entries, aliases = [], []
    for rec in root.iter("record"):
        get = {ch.tag.split("-")[0]: (ch.text or "").strip() for ch in rec}
        person = " ".join(x for x in (get.get("GivenName", ""), get.get("LastName", "")) if x)
        listed = f"{get.get('LastName', '')}, {get.get('GivenName', '')}".strip(", ") if person else get.get("EntityOrShip", "")
        if not listed:
            continue
        country = get.get("Country", "").split(" / ")[0]
        uid = f"{country} schedule {get.get('Schedule', '-')} item {get.get('Item', '-')}"
        imo = get.get("ShipIMONumber", "")
        kind = "individual" if person else ("vessel" if imo else "entity")
        entries.append(Entry(CA, uid, listed, kind, f"SEMA {country}".strip(), {imo} if re.fullmatch(r"\d{7}", imo) else set()))
        for a in re.split(r"\s*;\s*", get.get("Aliases", "")):
            if a:
                aliases.append((uid, a, False))
    if not entries:
        raise SourceError("Canada list: the XML had no records")
    return entries, aliases


def _text(el: ET.Element | None, tag: str) -> str:
    x = el.find(tag) if el is not None else None
    return (x.text or "").strip() if x is not None and x.text else ""


def parse_un(raw: bytes) -> tuple[list[Entry], list[tuple[str, str, bool]]]:
    root = ET.fromstring(raw)
    entries, aliases = [], []
    for tag, kind in (("INDIVIDUAL", "individual"), ("ENTITY", "entity")):
        for el in root.iter(tag):
            ref = _text(el, "REFERENCE_NUMBER") or _text(el, "DATAID")
            name = " ".join(x for x in (_text(el, t) for t in ("FIRST_NAME", "SECOND_NAME", "THIRD_NAME", "FOURTH_NAME")) if x)
            if not name:
                continue
            entries.append(Entry(UN, ref, name, kind, _text(el, "UN_LIST_TYPE")))
            orig = _text(el, "NAME_ORIGINAL_SCRIPT")
            if orig:
                aliases.append((ref, orig, False))
            for a in el.iter(f"{tag}_ALIAS"):
                an = _text(a, "ALIAS_NAME")
                if an:
                    aliases.append((ref, an, _text(a, "QUALITY").lower() == "low"))
    if not entries:
        raise SourceError("UN list: the XML had no entries")
    return entries, aliases


@dataclass
class Snapshot:
    entries: list[Entry]
    aliases: list[tuple[str, str, bool]]
    fetched_at: str
    loaded: float  # time.monotonic()


def fetch_list(name: str, f: Fetcher) -> Snapshot:
    bodies = []
    for url in LIST_URLS[name]:
        r = f.get(url, headers={"Accept": "*/*"}, ttl=0, max_bytes=MAX_LIST_BYTES)
        if r.status != 200:
            raise SourceError(f"{name}: {url} answered HTTP {r.status}")
        bodies.append(r.body)
    if name == UN:
        entries, aliases = parse_un(bodies[0])
    elif name == CA:
        entries, aliases = parse_canada(bodies[0])
    else:
        entries, aliases = parse_ofac(name, *bodies)
    return Snapshot(entries, aliases, utc_now(), time.monotonic())


class Index:
    def __init__(self, snaps: dict[str, Snapshot]):
        self.snaps = snaps
        self.entries: list[Entry] = []
        self.names: list[NameRec] = []
        self.by_token: dict[str, list[int]] = {}
        self.by_id: dict[str, list[int]] = {}
        self.head_df: dict[str, int] = {}
        self.surname_df: dict[str, int] = {}
        for snap in snaps.values():
            base = len(self.entries)
            self.entries.extend(snap.entries)
            pos = {e.uid: base + i for i, e in enumerate(snap.entries)}
            for i, e in enumerate(snap.entries):
                self._add(base + i, e.name, False)
                for x in e.ids:
                    self.by_id.setdefault(x, []).append(base + i)
            for uid, alias, weak in snap.aliases:
                if uid in pos:
                    self._add(pos[uid], alias, weak)
        people: dict[str, set[int]] = {}
        for rec in self.names:
            if self.entries[rec.entry].kind == "individual" and "," in rec.display:
                sur = content_tokens(rec.display.split(",")[0])
                if len(sur) == 1:
                    people.setdefault(sur[0], set()).add(rec.entry)
        self.surname_df = {k: len(v) for k, v in people.items()}
        for rec in self.names:
            if self.entries[rec.entry].kind != "individual":
                head = next((t for t in rec.tokens if t not in GENERIC), None)
                if head:
                    self.head_df[head] = self.head_df.get(head, 0) + 1
        self.vocab: dict[str, list[str]] = {}
        self.skeletons: dict[str, list[str]] = {}
        for tok in self.by_token:
            self.vocab.setdefault(tok[:1], []).append(tok)
            if len(tok) >= 6:
                self.skeletons.setdefault(skeleton(tok), []).append(tok)

    def _add(self, entry: int, display: str, weak: bool) -> None:
        toks = content_tokens(display)
        if not toks:
            return
        idx = len(self.names)
        self.names.append(NameRec(entry, display, toks, weak))
        for t in set(toks):
            self.by_token.setdefault(t, []).append(idx)

    def similar_tokens(self, q: str) -> list[str]:
        if len(q) < 4 or q.isdigit():
            return [q] if q in self.by_token else []
        near = {t for t in self.vocab.get(q[:1], ()) if token_sim(q, t) > 0}
        if len(q) >= 6:
            near |= {t for t in self.skeletons.get(skeleton(q), ()) if token_sim(q, t) > 0}
        return sorted(near)


_LOCK = threading.Lock()
_SNAPS: dict[str, Snapshot] = {}
_INDEX: Index | None = None
_ERRORS: dict[str, str] = {}


def reset_cache() -> None:
    global _INDEX
    with _LOCK:
        _SNAPS.clear()
        _ERRORS.clear()
        _INDEX = None


def load(f: Fetcher) -> tuple[Index | None, dict[str, str], list[str]]:
    """The current index, {list: problem} for lists that are not loaded, and the lists answered
    from an older copy because the latest re-read failed."""
    global _INDEX
    with _LOCK:
        now = time.monotonic()
        due = [n for n in LIST_URLS if n not in _SNAPS or now - _SNAPS[n].loaded > REFRESH]
        if due:
            with ThreadPoolExecutor(max_workers=len(due)) as pool:
                futs = {n: pool.submit(fetch_list, n, f) for n in due}
            changed = False
            for n, fut in futs.items():
                try:
                    _SNAPS[n] = fut.result()
                    _ERRORS.pop(n, None)
                    changed = True
                except (SourceError, ET.ParseError, ValueError, OSError) as e:
                    _ERRORS[n] = str(e)[:200]
                    if n in _SNAPS and now - _SNAPS[n].loaded > STALE_OK:
                        del _SNAPS[n]
                        changed = True
            if changed or _INDEX is None:
                _INDEX = Index(dict(_SNAPS)) if _SNAPS else None
        missing = {n: _ERRORS.get(n, "not loaded") for n in LIST_URLS if n not in _SNAPS}
        stale = sorted(n for n in _ERRORS if n in _SNAPS)
        return _INDEX, missing, stale


# ---------------------------------------------------------------- screening

LEAD = re.compile(r"^(?:please\s+)?(?:(?:can|could)\s+you\s+)?(?:screen|check|search(?:\s+for)?|look\s*up|find|"
                  r"verify|is|are|was|were|does|do)\s+", re.I)
TAIL = re.compile(r"\s+(?:(?:is\s+|are\s+)?(?:currently\s+)?(?:sanctioned|under\s+sanctions|a\s+sanctioned\s+\w+)"
                  r"|(?:on|in|against|for)\s+(?:any\s+|the\s+)?(?:ofac|un|sdn|sanctions?|watch).*"
                  r"|(?:listed|designated).*)\s*$", re.I)


def clean_query(text: str) -> str:
    t = re.sub(r"\s+", " ", text).strip().strip("?!.").strip()
    t = LEAD.sub("", t)
    t = TAIL.sub("", t).strip()
    t = t.strip("\"'“”‘’ ").strip()
    t = re.sub(r"^(?:M/[TVY]|M\.[TV]\.|MV|MT|SS)\s+", "", t, flags=re.I)  # vessel prefixes: "M/T Long Xing 627"
    return t[:256]


def extract_name(body: dict) -> str | None:
    texts = P.candidates(body, ("name", "entity", "entity_name", "person", "subject", "full_name", "company"))
    for t in texts:
        c = clean_query(t)
        if c and re.search(r"[^\W\d_]|\d{7}|[A-Za-z0-9]{25,}", c):
            return c
    return None


@dataclass
class Hit:
    rec: NameRec
    score: float
    matched: bool
    why: str


def score_name(q: tuple[str, ...], rec: NameRec, idx: Index) -> Hit:
    l = rec.tokens
    sims = align(q, l)
    found = [s for s in sims if s > 0]
    q_cov = sum(sims) / len(q)
    l_cov = len(found) / len(l)
    score = q_cov * (0.8 + 0.2 * l_cov)
    entry = idx.entries[rec.entry]
    full = len(found) == len(q)
    if len(q) >= 2:
        avg = sum(found) / len(found) if found else 0.0
        ok = full and avg >= 0.92 and (l_cov >= 0.5 or (avg >= 0.97 and l_cov >= 0.4))
        why = "every word of the name is in the listed name"
    else:
        ok, why = False, ""
        if full and len(l) == 1 and sims[0] >= TOKEN_SIM + 0.02:
            ok, why = True, "the listed name is this one word"
        elif (full and sims[0] == 1.0 and entry.kind != "individual" and len(q[0]) >= 5
              and q[0] not in GENERIC and next((t for t in l if t not in GENERIC), None) == q[0]
              and idx.head_df.get(q[0], 0) <= RARE_DF):
            ok, why = True, "the entity's name starts with this distinctive word"
        elif (full and sims[0] == 1.0 and entry.kind == "individual" and len(q[0]) >= 5 and "," in rec.display
              and q[0] not in COMMON_SURNAMES
              and content_tokens(rec.display.split(",")[0]) == q and idx.surname_df.get(q[0], 99) <= RARE_SURNAME):
            ok, why = True, "this rare surname is the listed person's surname"
    if rec.weak and ok:
        ok, why = False, "weak alias only"
    score = max(score, MATCH_AT) if ok else min(score, MATCH_AT - 0.01)
    return Hit(rec, round(score, 6), ok, why)


def screen(query: str, idx: Index) -> tuple[list[Hit], list[Hit]]:
    """(matches, possible matches), best first, one per listed entry."""
    hits: dict[int, Hit] = {}
    ident = [m.lower() for m in IMO_RE.findall(query)] + [w.lower() for w in WALLET_TOKEN.findall(query)]
    for x in ident:
        for e in idx.by_id.get(x, ()):
            rec = NameRec(e, idx.entries[e].name, content_tokens(idx.entries[e].name))
            hits[e] = Hit(rec, 1.0, True, f"identifier {x} is published on this entry")
    q = content_tokens(IMO_RE.sub(" ", query))
    q = tuple(t for t in q if not WALLET_TOKEN.fullmatch(t))
    if q:
        expanded = []
        for t in q:  # "Alassad" written as one word: split a particle the lists do not join
            if t not in idx.by_token and t[:2] in ("al", "el") and t[2:] in idx.by_token:
                expanded.append(t[2:])
            else:
                expanded.append(t)
        q = tuple(expanded)
        cand: set[int] = set()
        for t in q:
            for s in idx.similar_tokens(t):
                cand.update(idx.by_token.get(s, ()))
        for ni in cand:
            rec = idx.names[ni]
            h = score_name(q, rec, idx)
            old = hits.get(rec.entry)
            if old is None or (h.matched, h.score) > (old.matched, old.score):
                hits[rec.entry] = h
    ranked = sorted(hits.values(), key=lambda h: (h.matched, h.score), reverse=True)
    return [h for h in ranked if h.matched], [h for h in ranked if not h.matched and h.score >= POSSIBLE_AT]


def describe(h: Hit, idx: Index) -> str:
    e = idx.entries[h.rec.entry]
    via = "" if h.rec.display == e.name else f" (as {h.rec.display})"
    prog = f"; {e.programs}" if e.programs else ""
    return f"{e.list}: {e.name}{via} [{e.kind}{prog}; id {e.uid}] score {h.score:.2f}"


def handle(body: dict, f: Fetcher) -> Answer:
    name = extract_name(body)
    if not name:
        raise MissingParam("no person or entity name in `name`")
    empty = {"name": name, "matched": None, "matches": [], "lists": [], "match_score": None}
    idx, missing, stale = load(f)
    if idx is None:
        return unverified(empty, "No sanctions list could be read just now, so nothing was screened. "
                          "Nothing was guessed; ask again shortly.",
                          limitations=[f"{n}: {why}" for n, why in missing.items()])
    checked = [n for n in LIST_URLS if n in idx.snaps]
    matches, possible = screen(name, idx)
    best = max([h.score for h in matches + possible], default=0.0)
    ev = [Evidence(n, LIST_PAGES[n], f"{len(idx.snaps[n].entries)} entries, list read at {idx.snaps[n].fetched_at}")
          for n in checked]
    extra = {"possible_matches": [describe(h, idx) for h in possible[:5]],
             "lists_unavailable": sorted(missing), "entries_screened": len(idx.entries)}
    if matches:
        top = matches[0]
        e = idx.entries[top.rec.entry]
        on = sorted({idx.entries[h.rec.entry].list for h in matches})
        reason = (f"{name} matches {len(matches)} sanctions entr{'y' if len(matches) == 1 else 'ies'}, best "
                  f"{e.list} {e.name}" + (f" ({e.programs})" if e.programs else "") +
                  f", score {top.score:.2f}: {top.why}. A name match is a screening hit, not proof of identity.")
        ans = Answer(fields={"name": name, "matched": True, "matches": [describe(h, idx) for h in matches[:10]],
                             "lists": on, "match_score": round(top.score, 6)},
                     verified=True, label="match", confidence=round(min(1.0, top.score), 3), reason=reason,
                     evidence=ev, extra=extra)
    elif missing:
        ans = unverified({**empty, "lists": checked, "match_score": round(best, 6)},
                         f"No match for {name} on {', '.join(checked)}, but {', '.join(sorted(missing))} could not be "
                         "read, so the name is not cleared. Nothing was guessed.", evidence=ev)
        ans.extra = extra
    else:
        near = f"; {len(possible)} look-alike name(s) below the match rule are listed as possible matches" if possible else ""
        ans = Answer(fields={"name": name, "matched": False, "matches": [], "lists": checked,
                             "match_score": round(best, 6)},
                     verified=True, label="clear", confidence=0.9 if possible else 0.97,
                     reason=(f"No entry on the {', '.join(checked)} matches {name} (best score {best:.2f}{near})."),
                     evidence=ev, extra=extra)
    if stale:
        ans.limitations.append(f"Using the last copy read of {', '.join(stale)} "
                           f"({', '.join(idx.snaps[n].fetched_at for n in stale)}); the publisher could not be reached just now.")
    ans.limitations.append("Name screening only; a match needs a person to confirm identity (date of birth, nationality, IDs).")
    return ans


SERVICE = Service(
    slug="official-sanctions-screen",
    name="Official Sanctions Screen (OFAC, UN, Canada) by AdversarialEval",
    version="1.0.0",
    description=("Screens a person, company, vessel or wallet against sanctions lists read from their "
                 "publishers every hour: the US Treasury OFAC SDN list with its a.k.a. names, OFAC's "
                 "Consolidated non-SDN lists, the UN Security Council Consolidated List and Canada's "
                 "Consolidated Autonomous Sanctions List, with aliases and original-script names. Names are compared word by word in any order after removing "
                 "accents, punctuation, legal forms and name particles, with Cyrillic transliterated, so "
                 "\"Vladimir Putin\" matches \"PUTIN, Vladimir Vladimirovich\" and \"Владимир Путин\" matches "
                 "too. Close spellings match; look-alike names below the rule come back as possible matches, "
                 "never as matches. IMO numbers and digital currency addresses are matched exactly. matched "
                 "is null, not false, when a list could not be read. A name match is not identity confirmation."),
    endpoints=[
        Endpoint(path="/screen", intent="SANCTIONS_SCREENING_MATCH_GENERAL",
                 description=("Screen one person or entity name (or an IMO number or wallet address) against "
                              "the OFAC SDN, OFAC non-SDN, UN and Canada consolidated lists. Returns matched, the "
                              "matching entries with list, type, programs and id, the lists checked and the "
                              "best match score."),
                 params=[Param("name", "string", "Person, company, vessel name, IMO number or wallet address to screen")],
                 handler=handle,
                 output={"name": "name", "matched": "matched", "matches": "matches", "lists": "lists",
                         "match_score": "match_score"},
                 units={"match_score": "fraction (0-1)"},
                 empty={"name": None, "matched": None, "matches": [], "lists": [], "match_score": None}),
    ],
    sources=[Source("OFAC SDN and Consolidated lists (US Treasury)", "https://ofac.treasury.gov/sanctions-list-service",
                    "US government work, public domain"),
             Source("UN Security Council Consolidated List", UN_XML, "public, published by the United Nations"),
             Source("Canada Consolidated Autonomous Sanctions List (Global Affairs Canada)", CA_XML,
                    "Open Government Licence - Canada")],
    limitations=["Lists covered: OFAC SDN, OFAC non-SDN consolidated, UN and Canada. EU, UK and other national lists are not covered.",
                 "Name matching is not identity confirmation.",
                 "Lists are re-read every hour; a designation published minutes ago may not be included yet."],
)
