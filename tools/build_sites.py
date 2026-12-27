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


def sparql(f, q: str) -> list[dict]:
    """One query to the Wikidata query service, spaced and retried as its usage policy asks
    (Retry-After on 429). Asked with urllib directly so a 429 is not retried at once."""
    import urllib.error
    import urllib.request
    for attempt in range(5):
        time.sleep(4)
        req = urllib.request.Request(SPARQL + urllib.parse.quote(q), headers=UA)
        try:
            with urllib.request.urlopen(req, timeout=70) as r:
                return json.loads(r.read())["results"]["bindings"]
        except urllib.error.HTTPError as e:
            wait = int(e.headers.get("Retry-After") or 0) or 15 * (attempt + 1)
            print(f"Wikidata HTTP {e.code}, waiting {wait} s", file=sys.stderr, flush=True)
            if e.code not in (429, 500, 502, 503, 504):
                break
            time.sleep(min(wait, 1500))  # the service sets long waits after bursts; honour them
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
         f"{{ ?o wdt:P1830|wdt:P355|wdt:P1716 ?b }} UNION {{ ?b wdt:P749|wdt:P127 ?o }} }}")
    out = {q: {q: ""} for q in qs}
    for b in sparql(f, s):
        o = out[qid(b, "o")]
        if len(o) < 60:
            o[qid(b, "b")] = ""
    return out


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
    names, sites = [], []
    for e in els:
        t = e.get("tags") or {}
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
    known = {}
    for i in range(0, len(codes), 60):
        known.update(items(f, codes[i:i + 60]))
        time.sleep(3)
    bmap = {}
    qs = [known[c][0] for c in codes if c in known]
    for i in range(0, len(qs), 30):
        try:
            bmap.update(all_brands(f, qs[i:i + 30]))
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
