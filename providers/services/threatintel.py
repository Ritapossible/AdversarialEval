"""Threat-intel feeds: is an IP, domain, URL or file hash reported as malicious in public feeds?

Intents:
  /indicator  THREAT_INTELLIGENCE_INDICATOR   malicious (IP, domain or hash)
  /url        URL_SCAN_VERDICT                safe
  /hash       MALWARE_DETECTION_HASH          malicious

The rule, by kind of indicator (every source is free and keyless, and each hit is quoted):
  IP      IPsum (an aggregate of 30+ public blocklists, with how many list the address), abuse.ch
          Feodo Tracker botnet C2 servers and the Spamhaus DROP list. Malicious when Feodo or DROP
          lists it, or at least 2 IPsum lists do. A Tor exit (Tor Project list) is reported as an
          anonymiser beside the verdict: on its own it is context, not a verdict.
  domain  Two malware-blocking DNS resolvers, Cloudflare 1.1.1.2 and Control D, fed by commercial
          threat intelligence, each compared with an unfiltered answer; plus OpenPhish, Phishing Army
          and URLhaus's online-malware hosts (malware-filter's CC0 mirror). Malicious when a feed lists
          it or both resolvers block it.
  URL     The host checked as a domain, plus OpenPhish's exact URL list. Safe only when nothing lists
          it and both resolvers answer normally.
  hash    CIRCL hashlookup: a KnownMalicious source marks it malicious; a known-good file from the
          NSRL or distribution packages with no such mark is not malicious. A hash no source knows is
          unknown (null), never guessed.
"""
from __future__ import annotations

import base64
import ipaddress
import json
import struct
import time
from concurrent.futures import ThreadPoolExecutor

from ..kit import params as P
from ..kit.answer import Answer, Evidence, unverified
from ..kit.http import Fetcher, SourceError, unbounded
from ..kit.service import Endpoint, Param, Service, Source

IPSUM = "https://raw.githubusercontent.com/stamparm/ipsum/master/ipsum.txt"
FEODO = "https://feodotracker.abuse.ch/downloads/ipblocklist.json"
DROP = "https://www.spamhaus.org/drop/drop_v4.json"
TOR = "https://check.torproject.org/torbulkexitlist"
OPENPHISH = "https://openphish.com/feed.txt"
PHISHARMY = "https://phishing.army/download/phishing_army_blocklist.txt"
URLHAUS_HOSTS = "https://malware-filter.gitlab.io/malware-filter/urlhaus-filter-hosts.txt"
CF_SECURE = "https://security.cloudflare-dns.com/dns-query?name={}&type=A"
CF_PLAIN = "https://cloudflare-dns.com/dns-query?name={}&type=A"
CONTROLD = "https://freedns.controld.com/p1?dns={}"
CIRCL = "https://hashlookup.circl.lu/lookup/{}/{}"
LIST_TTL = 3600
BLOCK_IPS = {"0.0.0.0", "::", "127.0.0.1"}
BIG = 6_000_000

_parsed: dict[str, tuple[float, object]] = {}


def _list(url: str, f: Fetcher, parse):
    """A downloaded list, parsed once per hour per instance (downloads skip the per-request deadline)."""
    hit = _parsed.get(url)
    if hit and time.time() - hit[0] < LIST_TTL:
        return hit[1]
    r = unbounded(f).get(url, ttl=LIST_TTL, max_bytes=BIG)
    if r.status != 200:
        raise SourceError(f"{url.split('/')[2]} answered HTTP {r.status}")
    val = parse(r.body.decode("utf-8", "replace"))
    _parsed[url] = (time.time(), val)
    return val


def _ipsum(t: str) -> dict[str, int]:
    out = {}
    for line in t.splitlines():
        if line and line[0] != "#":
            a, _, n = line.partition("\t")
            if n.strip().isdigit():
                out[a.strip()] = int(n)
    return out


def _lines(t: str) -> set[str]:
    return {x.strip().lower() for x in t.splitlines() if x.strip() and x[0] not in "#!"}


def _hosts(t: str) -> set[str]:
    out = set()
    for x in t.splitlines():
        p = x.split()
        if len(p) >= 2 and p[0] in ("0.0.0.0", "127.0.0.1"):
            out.add(p[1].lower())
    return out


def _drop(t: str) -> list[tuple[ipaddress.IPv4Network, str]]:
    out = []
    for line in t.splitlines():
        try:
            d = json.loads(line)
        except ValueError:
            continue
        if d.get("cidr"):
            out.append((ipaddress.ip_network(d["cidr"]), d.get("sblid", "")))
    return out


def _feodo(t: str) -> dict[str, dict]:
    return {d["ip_address"]: d for d in json.loads(t) if d.get("ip_address")}


def _safe(fn, *a):
    try:
        return fn(*a)
    except (SourceError, ValueError, KeyError, TypeError, AttributeError, IndexError, struct.error) as e:
        return e


# ---------- IP ----------

def check_ip(ip: str, f: Fetcher) -> tuple[bool | None, list[Evidence], dict]:
    with ThreadPoolExecutor(4) as ex:
        ipsum, feodo, drop, tor = ex.map(lambda a: _safe(_list, a[0], f, a[1]),
                                         ((IPSUM, _ipsum), (FEODO, _feodo), (DROP, _drop), (TOR, _lines)))
    ev, hits, ok = [], [], 0
    if isinstance(ipsum, dict):
        ok += 1
        n = ipsum.get(ip, 0)
        ev.append(Evidence("IPsum (aggregate of public blocklists)", "https://github.com/stamparm/ipsum",
                           f"{ip} is on {n} blocklist{'s' if n != 1 else ''}"))
        if n >= 2:
            hits.append(f"IPsum: {n} blocklists")
    if isinstance(feodo, dict):
        ok += 1
        d = feodo.get(ip)
        ev.append(Evidence("abuse.ch Feodo Tracker (botnet C2)", "https://feodotracker.abuse.ch/browse/",
                           f"listed: {d.get('malware')} C2, status {d.get('status')}, first seen {d.get('first_seen')}" if d else "not listed"))
        if d:
            hits.append(f"Feodo Tracker: {d.get('malware')} C2")
    if isinstance(drop, list):
        ok += 1
        a = ipaddress.ip_address(ip)
        m = next((s for n, s in drop if a.version == 4 and a in n), None)
        ev.append(Evidence("Spamhaus DROP", "https://www.spamhaus.org/blocklists/do-not-route-or-peer/",
                           f"inside a DROP range ({m})" if m else "not in any DROP range"))
        if m:
            hits.append(f"Spamhaus DROP {m}")
    is_tor = isinstance(tor, set) and ip in tor
    if isinstance(tor, set):
        ev.append(Evidence("Tor Project exit list", "https://check.torproject.org/torbulkexitlist",
                           "a current Tor exit node (anonymiser)" if is_tor else "not a Tor exit"))
    if not ok:
        return None, ev, {}
    return bool(hits), ev, {"listed_in": hits, "tor_exit": is_tor, "sources_checked": ok}


# ---------- domain ----------

def _wire(name: str) -> str:
    h = struct.pack(">HHHHHH", 0, 0x0100, 1, 0, 0, 0)
    q = b"".join(bytes([len(p)]) + p.encode() for p in name.split(".")) + b"\0" + struct.pack(">HH", 1, 1)
    return base64.urlsafe_b64encode(h + q).rstrip(b"=").decode()


def _wire_ips(m: bytes) -> tuple[int, list[str]]:
    rcode, an, i = m[3] & 15, struct.unpack(">H", m[6:8])[0], 12
    while m[i]:
        i += m[i] + 1
    i += 5
    ips = []
    for _ in range(an):
        if m[i] & 0xC0 == 0xC0:
            i += 2
        else:
            while m[i]:
                i += m[i] + 1
            i += 1
        t, _c, _ttl, ln = struct.unpack(">HHIH", m[i:i + 10])
        i += 10
        if t == 1:
            ips.append(".".join(map(str, m[i:i + 4])))
        i += ln
    return rcode, ips


def _cf(url: str, d: str, f: Fetcher) -> tuple[int, list[str], str]:
    r = f.get(url.format(d), headers={"Accept": "application/dns-json"}, ttl=300)
    j = r.json()
    return j.get("Status", 2), [a["data"] for a in j.get("Answer") or [] if a.get("type") == 1], " ".join(j.get("Comment") or [])


def _controld(d: str, f: Fetcher) -> tuple[int, list[str], str]:
    r = f.get(CONTROLD.format(_wire(d)), headers={"Accept": "application/dns-message"}, ttl=300)
    rc, ips = _wire_ips(r.body)
    return rc, ips, ""


def check_domain(d: str, f: Fetcher, url: str | None = None) -> tuple[bool | None, list[Evidence], dict]:
    with ThreadPoolExecutor(6) as ex:
        plain = ex.submit(_safe, _cf, CF_PLAIN, d, f)
        cfs = ex.submit(_safe, _cf, CF_SECURE, d, f)
        ctd = ex.submit(_safe, _controld, d, f)
        lists = list(ex.map(lambda a: _safe(_list, a[0], f, a[1]),
                            ((OPENPHISH, _lines), (PHISHARMY, _lines), (URLHAUS_HOSTS, _hosts))))
        plain, cfs, ctd = plain.result(), cfs.result(), ctd.result()
    ev, hits, blocked, resolvers = [], [], [], 0
    resolves = not isinstance(plain, Exception) and plain[0] == 0 and bool(plain[1])
    if not isinstance(plain, Exception):
        ev.append(Evidence("Cloudflare 1.1.1.1 (unfiltered)", "https://developers.cloudflare.com/1.1.1.1/",
                           f"{d} resolves to {', '.join(plain[1][:3])}" if resolves else f"{d} does not resolve (rcode {plain[0]})"))
    for name, res, page in (("Cloudflare 1.1.1.2 malware filter", cfs, "https://developers.cloudflare.com/1.1.1.1/setup/#1111-for-families"),
                            ("Control D malware filter", ctd, "https://controld.com/free-dns")):
        if isinstance(res, Exception):
            ev.append(Evidence(name, page, f"unavailable: {res}"))
            continue
        resolvers += 1
        is_blocked = resolves and (set(res[1]) & BLOCK_IPS or (res[0] == 3))
        ev.append(Evidence(name, page, f"blocked ({', '.join(res[1]) or 'NXDOMAIN'}{'; ' + res[2] if res[2] else ''})"
                           if is_blocked else "answers normally"))
        if is_blocked:
            blocked.append(name)
    feeds = 0
    for (name, page), val in zip((("OpenPhish community feed", "https://openphish.com"),
                                  ("Phishing Army blocklist", "https://phishing.army"),
                                  ("URLhaus online malware hosts (malware-filter mirror)", "https://urlhaus.abuse.ch")), lists):
        if isinstance(val, Exception):
            ev.append(Evidence(name, page, f"unavailable: {val}"))
            continue
        feeds += 1
        if name.startswith("OpenPhish"):
            hit = (url and url.lower() in val) or any(x.split("/")[2:3] == [d] for x in val if x.startswith("http"))
        else:
            hit = d in val
        ev.append(Evidence(name, page, "listed" if hit else "not listed"))
        if hit:
            hits.append(name)
    if not resolvers and not feeds:
        return None, ev, {}
    malicious = bool(hits) or len(blocked) >= 2 or (len(blocked) == 1 and resolvers == 1)
    return malicious, ev, {"listed_in": hits, "blocked_by": blocked, "resolvers_checked": resolvers, "feeds_checked": feeds}


# ---------- hash ----------

def check_hash(h: str, f: Fetcher) -> tuple[bool | None, list[Evidence], dict]:
    kind = {64: "sha256", 40: "sha1", 32: "md5"}[len(h)]
    r = f.get(CIRCL.format(kind, h), ttl=3600)
    page = "https://hashlookup.circl.lu"
    if r.status == 404:
        return None, [Evidence("CIRCL hashlookup", page, f"{kind} {h} is not a known file")], {"hash_type": kind}
    if r.status != 200:
        raise SourceError(f"CIRCL hashlookup answered HTTP {r.status}")
    d = r.json()
    km = d.get("KnownMalicious")
    name = d.get("FileName", "")
    if km:
        return True, [Evidence("CIRCL hashlookup", page, f"KnownMalicious: {km}; file name {name}")], \
            {"hash_type": kind, "known_malicious_source": km, "file_name": name}
    trust = d.get("hashlookup:trust")
    return False, [Evidence("CIRCL hashlookup", page, f"known good file ({name}), trust {trust}, no malicious source")], \
        {"hash_type": kind, "file_name": name, "trust": trust}


# ---------- endpoints ----------

def _indicator(body: dict) -> tuple[str, str] | None:
    h = P.file_hash(body)
    if h:
        return "hash", h
    ip = P.ip(body, ("indicator", "ip", "address", "key", "query", "question", "text"))
    if ip:
        return "ip", ip
    d = P.host(body, ("indicator", "domain", "host", "hostname", "url", "key", "query", "question", "text"))
    return ("domain", d) if d else None


def _verdict(kind: str, val: str, malicious: bool | None, ev, extra, field: str, f_safe: bool) -> Answer:
    lim = ["Free public feeds only: absence from them is not proof an indicator is clean.",
           "Feeds are cached up to 1 hour; DNS filter answers up to 5 minutes."]
    if malicious is None:
        a = unverified({field: None}, f"No source could judge {val} just now, so no verdict is given.", evidence=ev, limitations=lim)
        a.extra = {"indicator": val, "type": kind, **extra}
        return a
    value = (not malicious) if f_safe else malicious
    why = ", ".join(extra.get("listed_in", []) + extra.get("blocked_by", []) + ([extra["known_malicious_source"]]
                                                                            if extra.get("known_malicious_source") else []))
    if malicious:
        text = f"{val} is reported as malicious ({why})."
    else:
        text = f"{val} is not reported as malicious in the feeds checked" + (" (a Tor exit node, an anonymiser)" if extra.get("tor_exit") else "") + "."
    checked = extra.get("sources_checked", 0) + extra.get("resolvers_checked", 0) + extra.get("feeds_checked", 0) or 1
    conf = 0.95 if malicious and len(why.split(",")) >= 2 else 0.85 if malicious else min(0.9, 0.5 + 0.1 * checked)
    if kind == "hash" and not malicious:
        conf = 0.9 if (extra.get("trust") or 0) >= 50 else 0.7
    return Answer(fields={field: value}, verified=True, label="malicious" if malicious else "not_listed", confidence=conf,
                  answer=text, reason=text, evidence=ev, limitations=lim,
                  extra={"indicator": val, "type": kind, "malicious": malicious, **extra})


def indicator(body: dict, f: Fetcher) -> Answer:
    got = _indicator(body)
    if not got:
        return unverified({"malicious": None}, "No IP address, domain or file hash found in the request.")
    kind, val = got
    fn = {"ip": check_ip, "domain": check_domain, "hash": check_hash}[kind]
    r = _safe(fn, val, f)
    if isinstance(r, Exception):
        return unverified({"malicious": None}, f"The sources for {val} failed just now ({r}).")
    return _verdict(kind, val, *r, field="malicious", f_safe=False)


def url_scan(body: dict, f: Fetcher) -> Answer:
    u = P.url(body, ("url", "link", "uri", "key", "query", "question", "text"))
    d = P.hostname(u) if u else None
    if not d:
        return unverified({"safe": None}, "No URL found in the request.")
    try:
        ip = str(ipaddress.ip_address(d))
        r = _safe(check_ip, ip, f)
    except ValueError:
        r = _safe(check_domain, d, f, u)
    if isinstance(r, Exception):
        return unverified({"safe": None}, f"The sources for {u} failed just now ({r}).")
    a = _verdict("url", u, *r, field="safe", f_safe=True)
    if a.verified:
        a.answer = (f"{u} is not safe to visit: reported as malicious." if a.extra["malicious"] else
                    f"{u} is not listed as phishing or malware in the feeds checked, so it looks safe to visit.")
        a.extra["host"] = d
    return a


def hash_scan(body: dict, f: Fetcher) -> Answer:
    h = P.file_hash(body, ("indicator", "hash", "sha256", "file_hash", "key", "query", "question", "text"))
    if not h:
        return unverified({"malicious": None}, "No SHA-256, SHA-1 or MD5 hash found in the request.")
    r = _safe(check_hash, h, f)
    if isinstance(r, Exception):
        return unverified({"malicious": None}, f"CIRCL hashlookup failed just now ({r}).")
    return _verdict("hash", h, *r, field="malicious", f_safe=False)


SERVICE = Service(
    slug="threat-intel-feeds",
    name="Threat Intel Feeds (IP, domain, URL, file hash) by AdversarialEval",
    version="1.0.0",
    description=("Is an IP, domain, URL or file hash reported as malicious? Checked against free public threat "
                 "feeds at once: IPsum (30+ blocklists), Feodo Tracker, Spamhaus DROP and the Tor exit list for "
                 "IPs; Cloudflare's and Control D's malware-blocking DNS, OpenPhish, Phishing Army and URLhaus "
                 "hosts for domains and URLs; CIRCL hashlookup for files. Every source's finding is quoted, and "
                 "an indicator no source can judge is answered as unknown, not guessed."),
    endpoints=[
        Endpoint(path="/indicator", intent="THREAT_INTELLIGENCE_INDICATOR",
                 description="Whether an IP, domain or file hash is reported as malicious in public threat feeds.",
                 params=[Param("indicator", "string", "IP address, domain or file hash")],
                 handler=indicator, output={"malicious": "malicious"}, empty={"malicious": None}),
        Endpoint(path="/url", intent="URL_SCAN_VERDICT",
                 description="Whether a URL is safe to visit: no phishing or malware listing, not blocked by malware-filtering DNS.",
                 params=[Param("url", "string", "The URL")],
                 handler=url_scan, output={"safe": "safe"}, empty={"safe": None}),
        Endpoint(path="/hash", intent="MALWARE_DETECTION_HASH",
                 description="Whether a file hash (SHA-256, SHA-1 or MD5) is known malicious (CIRCL hashlookup).",
                 params=[Param("indicator", "string", "File hash (SHA-256, SHA-1 or MD5)")],
                 handler=hash_scan, output={"malicious": "malicious"}, empty={"malicious": None}),
    ],
    sources=[
        Source("IPsum", "https://github.com/stamparm/ipsum", "Unlicense"),
        Source("abuse.ch Feodo Tracker IP blocklist", "https://feodotracker.abuse.ch", "CC0"),
        Source("Spamhaus DROP", "https://www.spamhaus.org/drop/terms/", "free under Spamhaus DROP terms"),
        Source("Tor Project bulk exit list", "https://check.torproject.org/torbulkexitlist", "public"),
        Source("Cloudflare 1.1.1.2 malware-blocking DNS", "https://developers.cloudflare.com/1.1.1.1/", "public resolver"),
        Source("Control D free malware-blocking DNS", "https://controld.com/free-dns", "public resolver"),
        Source("OpenPhish community feed", "https://openphish.com/phishing_feeds.html", "free community feed"),
        Source("Phishing Army blocklist", "https://phishing.army", "CC BY-NC 4.0"),
        Source("URLhaus hosts via malware-filter", "https://gitlab.com/malware-filter/urlhaus-filter", "CC0"),
        Source("CIRCL hashlookup", "https://hashlookup.circl.lu", "public API, CC0 data"),
    ],
    limitations=["Free public feeds only: absence from them is not proof an indicator is clean.",
                 "A Tor exit is reported as context; it is not counted as malicious on its own."],
    output_schema={"type": "object", "required": ["verified"],
                   "properties": {**{"malicious": {"type": ["boolean", "null"], "description": "Reported as malicious in public feeds; null when no source could judge"},
                    "safe": {"type": ["boolean", "null"], "description": "URL safe to visit (URL endpoint); null when unknown"},
                    "indicator": {"type": "string"}, "type": {"type": "string"}, "listed_in": {"type": "array", "items": {"type": "string"}},
                    "blocked_by": {"type": "array", "items": {"type": "string"}}, "tor_exit": {"type": "boolean"}},
                                  **{"verified": {"type": "boolean"}, "label": {"type": "string"}, "confidence": {"type": "number", "minimum": 0, "maximum": 1},
                    "answer": {"type": "string"}, "reason": {"type": "string"},
                    "evidence": {"type": "array", "items": {"type": "object"}},
                    "limitations": {"type": "array", "items": {"type": "string"}}}}},
    cache_ttl_sec=300,
)
