"""Where listed Australian companies operate: their sites in Australia, from OpenStreetMap.

For each ASX company (the largest by market value, plus every company the Cascade watcher follows):

  1. Wikidata names the company (the item listed on the Australian Securities Exchange under its
     code) and the brands it owns (owner of, owned by, parent organisation, subsidiary).
  2. OpenStreetMap is asked for every mapped place in Australia tagged with the company or one of
     those brands as its brand or operator (brand:wikidata / operator:wikidata).
  3. site/data/sites/<CODE>.json keeps each site as [lat, lon, brand], with counts by brand, and
     site/data/sites/index.json lists the companies and their totals.

The Cascade map loads these files to shade the states where an affected company operates and to
draw its sites. A mapped site is where exposure is, not a measured impact; OpenStreetMap is
volunteer-mapped, so coverage varies by brand and region, and the file says when it was read.

Data: (c) OpenStreetMap contributors, ODbL 1.0 (the files in site/data/sites/ are under ODbL).
Wikidata: CC0.

  python3 tools/build_sites.py [--top 120] [--codes WOW,MPL] [--only-missing]
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import sys
import time
import urllib.parse
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from providers.kit.http import HttpFetcher, SourceError  # noqa: E402
from providers.services import asxdata as A  # noqa: E402

OUT = ROOT / "site" / "data" / "sites"
SPARQL = "https://query.wikidata.org/sparql?format=json&query="
OVERPASS = ("https://overpass.private.coffee/api/interpreter", "https://overpass-api.de/api/interpreter",
            "https://overpass.kumi.systems/api/interpreter")
UA = {"User-Agent": "adversarialeval-cascade/1.0 (https://adversarialeval.vercel.app/cascade)",
      "Accept": "application/sparql-results+json"}
BBOX = "-44.5,112,-9,154.5"   # Australia, with Tasmania and the Torres Strait
MAX_SITES = 6000
EXTRA = ("MPL", "WOW", "TPG", "LFS", "QAN", "NHF", "PPS", "ING", "MTS", "TWE", "EDV", "AMC", "ALD", "COL", "MYR",
         "JBH", "HVN", "SUL", "PMV", "WES", "TLS", "OPT")


_LAST = -1e9


def sparql(f, q: str) -> list[dict]:
    """One query to the Wikidata query service, spaced and retried as its usage policy asks
    (Retry-After on 429). Asked with urllib directly so a 429 is not retried at once."""
    import urllib.error
    import urllib.request
    global _LAST
    for attempt in range(5):
        # One request a minute: the query service's current limit for scripted clients.
        time.sleep(max(0.0, _LAST + 62 - time.monotonic()))
        _LAST = time.monotonic()
        req = urllib.request.Request(SPARQL + urllib.parse.quote(q), headers=UA)
        try:
            with urllib.request.urlopen(req, timeout=70) as r:
                return json.loads(r.read())["results"]["bindings"]
        except urllib.error.HTTPError as e:
            wait = int(e.headers.get("Retry-After") or 0) or 15 * (attempt + 1)
            print(f"Wikidata HTTP {e.code}, waiting {wait} s", file=sys.stderr, flush=True)
            if e.code not in (429, 500, 502, 503, 504):
                break
            time.sleep(min(wait, 1500))  # honour Retry-After in full: retrying early restarts the penalty
        except OSError as e:
            print(f"Wikidata {e}, retrying", file=sys.stderr, flush=True)
            time.sleep(10)
    raise RuntimeError("Wikidata query service unavailable")


def qid(b: dict, k: str) -> str:
    return b[k]["value"].rsplit("/", 1)[-1]


def items(f, codes: list[str]) -> dict[str, tuple[str, str]]:
    """ASX code -> (Wikidata item, label), for items listed on the ASX (Q732670) under that code."""
    vals = " ".join(f'"{c}"' for c in codes)
    q = (f"SELECT ?t ?i ?l WHERE {{ VALUES ?t {{{vals}}} ?i p:P414 ?s. ?s pq:P249 ?t; ps:P414 wd:Q732670. "
         f'OPTIONAL {{ ?i rdfs:label ?l FILTER(lang(?l)="en") }} }}')
    out = {}
    for b in sparql(f, q):
        out.setdefault(b["t"]["value"], (qid(b, "i"), b.get("l", {}).get("value", "")))
    return out


def all_brands(f, qs: list[str]) -> dict[str, dict[str, str]]:
    """For each company item: itself and the brands and subsidiaries it owns, one level down (one query).
    No labels are asked for: they make the query slow, and OpenStreetMap's tags name each brand."""
    vals = " ".join(f"wd:{q}" for q in qs)
    s = (f"SELECT DISTINCT ?o ?b WHERE {{ VALUES ?o {{{vals}}} "
         f"{{ ?o p:P1830|p:P355|p:P1716 ?st. ?st ?ps ?b. FILTER NOT EXISTS {{ ?st pq:P582 [] }} ?st wikibase:rank ?rk. FILTER(?rk != wikibase:DeprecatedRank) FILTER(STRSTARTS(STR(?ps), STR(ps:))) }} UNION {{ ?b p:P749|p:P127 ?st2. ?st2 ?ps2 ?o. FILTER NOT EXISTS {{ ?st2 pq:P582 [] }} FILTER(STRSTARTS(STR(?ps2), STR(ps:))) }} }}")
    out = {q: {q: ""} for q in qs}
    for b in sparql(f, s):
        o = out[qid(b, "o")]
        if len(o) < 60:
            o[qid(b, "b")] = ""
    return out


def entity_brands(f, q: str) -> dict[str, str]:
    """The company and the brands and subsidiaries its own Wikidata item lists (owner of, subsidiary,
    business division), from the item's entity data: used when the query service is unavailable.
    Brands that point back to the company (owned by, parent organisation) are not found this way."""
    r = f.get(f"https://www.wikidata.org/wiki/Special:EntityData/{q}.json", headers={"User-Agent": UA["User-Agent"]},
              ttl=24 * 3600)
    if r.status != 200:
        raise RuntimeError(f"Wikidata entity data HTTP {r.status}")
    e = next(iter(r.json()["entities"].values()))
    out = {q: (e.get("labels", {}).get("en") or {}).get("value", "")}
    for p in ("P1830", "P355", "P1716"):
        for c in e.get("claims", {}).get(p, []):
            if c.get("rank") == "deprecated" or "P582" in (c.get("qualifiers") or {}):
                continue  # a former brand or subsidiary (an end time is recorded), e.g. Coles under Wesfarmers
            v = ((c.get("mainsnak") or {}).get("datavalue") or {}).get("value") or {}
            if v.get("id"):
                out[v["id"]] = ""
    return out


_OWNER: dict[str, set[str]] = {}


def owned_by(f, op: str, group: set[str]) -> bool:
    """Whether an operator's Wikidata item names one of the group as its current parent or owner."""
    if op not in _OWNER:
        try:
            r = f.get(f"https://www.wikidata.org/wiki/Special:EntityData/{op}.json",
                      headers={"User-Agent": UA["User-Agent"]}, ttl=24 * 3600)
            e = next(iter(r.json()["entities"].values())) if r.status == 200 else {}
        except Exception:  # noqa: BLE001 - unknown operator: kept, not dropped
            _OWNER[op] = {"?"}
            return True
        _OWNER[op] = {((c.get("mainsnak") or {}).get("datavalue") or {}).get("value", {}).get("id")
                      for p in ("P749", "P127", "P361") for c in e.get("claims", {}).get(p, [])
                      if "P582" not in (c.get("qualifiers") or {}) and c.get("rank") != "deprecated"}
    return "?" in _OWNER[op] or bool(_OWNER[op] & group)


def overpass(f, qids: list[str]) -> tuple[list[dict], str]:
    rx = "|".join(qids)
    q = (f'[out:json][timeout:60][bbox:{BBOX}];(nwr["brand:wikidata"~"^({rx})$"];'
         f'nwr["operator:wikidata"~"^({rx})$"];);out center tags qt;')
    last = ""
    for attempt in range(4):
        url = OVERPASS[attempt % len(OVERPASS)] + "?data=" + urllib.parse.quote(q)
        try:
            r = f.get(url, headers={"User-Agent": UA["User-Agent"]}, ttl=6 * 3600, max_bytes=40_000_000)
        except Exception as e:  # noqa: BLE001 - a busy mirror is retried on the next one
            last = str(e)
            r = None
        if r is not None and r.status == 200:
            d = r.json()
            return d.get("elements", []), (d.get("osm3s") or {}).get("timestamp_osm_base", "")
        last = f"HTTP {r.status}" if r is not None else last
        time.sleep(4 + 6 * attempt)
    raise RuntimeError(f"Overpass unavailable ({last})")


def build(f, code: str, item: tuple[str, str], co, bs: dict[str, str]) -> dict:
    q, label = item
    els, base = overpass(f, list(bs))
    first = (label or (co.name if co else "")).split(" ")[0].lower()  # "coles": an operator named "Coles Group" is the company
    names, sites = [], []
    for e in els:
        t = e.get("tags") or {}
        op = t.get("operator:wikidata")
        same_name = first and (t.get("operator") or "").lower().startswith(first)
        if op and op not in bs and not same_name and not owned_by(f, op, set(bs)):
            continue  # another company operates it (e.g. a former brand sold on: Coles Express, now Viva Energy)
        lat, lon = (e.get("lat"), e.get("lon")) if "lat" in e else ((e.get("center") or {}).get("lat"), (e.get("center") or {}).get("lon"))
        if lat is None:
            continue
        b = t.get("brand") or t.get("operator") or t.get("name") or label
        if b not in names:
            names.append(b)
        sites.append([round(lat, 4), round(lon, 4), names.index(b)])
    counts = {n: 0 for n in names}
    for s in sites:
        counts[names[s[2]]] += 1
    return {"code": code, "company": co.name if co else label, "wikidata": q, "label": label,
            "brands_searched": [{"wikidata": k, "label": v} for k, v in bs.items()],
            "brands": names, "counts": counts, "total": len(sites), "sites": sites[:MAX_SITES],
            "truncated": len(sites) > MAX_SITES, "osm_base": base,
            "read_at": dt.datetime.now(dt.timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z"),
            "licence": "Sites (c) OpenStreetMap contributors, ODbL 1.0. Company and brands: Wikidata, CC0.",
            "rule": "A mapped site is where exposure is, not a measured impact."}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--top", type=int, default=120)
    ap.add_argument("--codes", default="")
    ap.add_argument("--only-missing", action="store_true")
    ap.add_argument("--qids", default="", help="CODE=QID,... known items: skips the query service, "
                    "brands from each item's own entity data")
    a = ap.parse_args()
    f = HttpFetcher(timeout=75, deadline=90)
    d = A.directory(f)
    codes = [c.code for c in sorted(d.values(), key=lambda c: -(c.market_cap or 0))[:a.top]]
    watch = ROOT / "site" / "data" / "cascade" / "watch.json"
    if watch.exists():
        codes += [i["code"] for i in json.loads(watch.read_text())["incidents"]]
    codes += list(EXTRA) + [c.strip().upper() for c in a.codes.split(",") if c.strip()]
    codes = list(dict.fromkeys(c for c in codes if c in d))
    OUT.mkdir(parents=True, exist_ok=True)
    ip = OUT / "index.json"
    index = json.loads(ip.read_text()) if ip.exists() else {"companies": {}}
    if a.qids:  # the query service is not used at all
        pairs = dict(x.split("=", 1) for x in a.qids.split(",") if "=" in x)
        for c, q in pairs.items():
            try:
                bs = entity_brands(f, q)
                rec = build(f, c, (q, bs.get(q, "")), d.get(c), bs)
            except Exception as e:  # noqa: BLE001
                print(f"{c}: {e}", file=sys.stderr, flush=True)
                continue
            rec["brands_source"] = "Wikidata entity data: brands the company's own item lists (owner of, subsidiary)"
            (OUT / f"{c}.json").write_text(json.dumps(rec, separators=(",", ":"), ensure_ascii=False) + "\n")
            index["companies"][c] = {"company": rec["company"], "total": rec["total"], "read_at": rec["read_at"]}
            print(f"{c:5} {rec['total']:5} sites  {', '.join(f'{k} {v}' for k, v in list(rec['counts'].items())[:4])}", flush=True)
            time.sleep(3)
        codes = []
    known = {}
    for i in range(0, len(codes), 80):
        known.update(items(f, codes[i:i + 80]))
    bmap = {}
    qs = [known[c][0] for c in codes if c in known]
    for i in range(0, len(qs), 50):
        try:
            bmap.update(all_brands(f, qs[i:i + 50]))
        except RuntimeError as e:
            print(f"brands batch {i}: {e}", file=sys.stderr, flush=True)
        time.sleep(3)
    for c in codes:
        if a.only_missing and c in index["companies"]:
            continue
        if c not in known:
            index["companies"].pop(c, None)
            continue
        try:
            rec = build(f, c, known[c], d.get(c), bmap.get(known[c][0]) or {known[c][0]: ""})
        except Exception as e:  # noqa: BLE001 - one company failing does not stop the rest
            print(f"{c}: {e}", file=sys.stderr)
            continue
        (OUT / f"{c}.json").write_text(json.dumps(rec, separators=(",", ":"), ensure_ascii=False) + "\n")
        index["companies"][c] = {"company": rec["company"], "total": rec["total"], "read_at": rec["read_at"]}
        print(f"{c:5} {rec['total']:5} sites  {', '.join(f'{k} {v}' for k, v in list(rec['counts'].items())[:4])}", flush=True)
        time.sleep(2)
    index["updated"] = dt.datetime.now(dt.timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")
    index["licence"] = "Sites (c) OpenStreetMap contributors, ODbL 1.0. Company and brands: Wikidata, CC0."
    ip.write_text(json.dumps(index, indent=1, ensure_ascii=False) + "\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
