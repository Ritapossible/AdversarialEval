"""Cascade watch: find Australian cyber disclosures on the ASX, follow them, and say what changed.

Runs on a schedule (.github/workflows/cascade-watch.yml) with no key and no spend:

  1. Discovery. The ASX's list of every company's announcements (today and the previous business
     day) is read and each headline is checked against cyber-incident words (cyber, data breach,
     unauthorised access, ransomware...). A match becomes a watched incident: company, date,
     headline and the announcement's own link.
  2. Follow-up. For every watched incident: the company's later announcements with those words
     (its updates), and how its shares moved from the incident date against the S&P/ASX 200
     (asx-share-price /reaction, run in-process).
  3. Changes. The new state is compared with the last one. A new incident, a new update or a move
     that has grown by 2 points or more is a change. Changes go to site/data/cascade/feed.json
     (newest first) and feed.xml (Atom), and are POSTed to every URL in CASCADE_WEBHOOKS
     (comma-separated, signed with HMAC-SHA256 of the body in X-Cascade-Signature when
     CASCADE_WEBHOOK_SECRET is set).

A headline match is a disclosure, never a finding of cause. The state lives in
site/data/cascade/watch.json, so a run only reports what is new since the last one.

  python3 tools/cascade_watch.py [--dry-run] [--seed]
"""
from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import hmac
import html
import json
import os
import re
import sys
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from providers.kit.http import Fetcher, HttpFetcher, SourceError  # noqa: E402
from providers.services import REGISTRY  # noqa: E402
from providers.services import asxdata as A  # noqa: E402

OUT = ROOT / "site" / "data" / "cascade"
SITE = "https://adversarialeval.vercel.app"
LISTS = ("https://www.asx.com.au/asx/v2/statistics/todayAnns.do",
         "https://www.asx.com.au/asx/v2/statistics/prevBusDayAnns.do")
CYBER = re.compile(r"\bcyber|data breach|unauthori[sz]ed access|ransomware|security incident|"
                   r"data (?:security )?incident|privacy (?:incident|breach)|data theft|\bhack(?:ed|ing)?\b|"
                   r"cybercrime|malicious (?:activity|actor)|threat actor", re.I)
# Words that make a cyber headline routine rather than an incident (an investment, a product).
ROUTINE = re.compile(r"acquisition|investor presentation|contract award|partnership|product launch|"
                     r"capital raising|placement|appendix|quarterly|half[- ]year|annual report", re.I)
# Incidents disclosed before the watcher ran, from each company's own ASX announcement list.
SEED = [("MPL", "2022-10-13", "Medibank cyber incident"),
        ("WOW", "2022-10-14", "MyDeal data breach notification"),
        ("TPG", "2022-12-14", "Unauthorised access to Hosted Exchange service"),
        ("LFS", "2023-03-16", "Cyber Incident"),
        ("QAN", "2025-07-02", "Qantas Cyber Incident"),
        ("NHF", "2026-12-22", "Cyber Update")]
MAX_FEED = 200
MOVE_STEP = 2.0  # points: a reaction that grows this much is reported again

_ROW = re.compile(r"<tr[^>]*>\s*<td>\s*([A-Z0-9]{2,6})\s*</td>\s*<td>\s*(\d{2}/\d{2}/\d{4})<br>\s*"
                  r"<span class=\"dates-time\">([^<]*)</span>\s*</td>\s*<td[^>]*>(.*?)</td>\s*<td>\s*"
                  r"<a[^>]*href=\"([^\"]+)\"[^>]*>\s*([^<]+?)\s*<br>", re.S)


def now() -> str:
    return dt.datetime.now(dt.timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def todays(f: Fetcher) -> list[dict]:
    """Every company's announcements on the ASX's today and previous-business-day lists."""
    out = []
    for url in LISTS:
        r = f.get(url, headers=A.UA, ttl=300)
        if r.status != 200:
            raise SourceError(f"{url} answered HTTP {r.status}")
        for code, d, t, sens, href, head in _ROW.findall(r.body.decode("utf-8", "replace")):
            dd, mm, yy = d.split("/")
            out.append({"code": code, "date": f"{yy}-{mm}-{dd}", "time": " ".join(t.split()),
                        "headline": " ".join(html.unescape(head).split()),
                        "price_sensitive": "pricesens" in sens or "price sensitive" in sens.lower(),
                        "url": A.ANN_DOC.format(path=html.unescape(href))})
    return out


def is_incident(headline: str) -> bool:
    return bool(CYBER.search(headline)) and not ROUTINE.search(headline)


def updates(code: str, since: str, f: Fetcher) -> list[dict]:
    """The company's own announcements with cyber words, from the incident date on."""
    rows = []
    sy = int(since[:4])
    for y in range(sy, min(sy + 2, dt.date.today().year) + 1):  # the incident year and the two after
        try:
            got, _ = A.announcements(code, y, f)
        except (SourceError, ValueError):
            continue
        rows += [{"date": a.date, "headline": a.headline, "url": a.url, "price_sensitive": a.price_sensitive}
                 for a in got if a.date >= since and is_incident(a.headline)]
    return sorted({r["url"]: r for r in rows}.values(), key=lambda r: (r["date"], r["url"]))


def reaction(code: str, date: str, f: Fetcher) -> dict:
    status, body = REGISTRY["asx-share-price"].handle(
        "/reaction", json.dumps({"ticker": code, "date": date, "days": 10}).encode(), f)
    keep = ("company", "industry", "market_cap_aud", "base_date", "base_close", "end_date", "trading_days",
            "day_pct", "move_pct", "index_move_pct", "relative_pct", "answer")
    return {k: body.get(k) for k in keep if body.get(k) is not None} if status == 200 else {}


def nice(name: str) -> str:
    """'TPG TELECOM LIMITED' -> 'TPG Telecom Limited': short words stay in capitals (they are initials)."""
    small = {"AND": "and", "OF": "of", "THE": "the"}
    return " ".join(small[w] if w in small and k else w if len(w) <= 3 and w not in small else w.title()
                    for k, w in enumerate(name.split()))


def key(code: str, date: str) -> str:
    return f"{code}-{date}"


def run(state: dict, f: Fetcher, seed: bool) -> tuple[dict, list[dict]]:
    inc = {i["id"]: i for i in state.get("incidents", [])}
    changes, t = [], now()
    names = A.directory(f)
    found = [dict(code=c, date=d, headline=h, url=None, price_sensitive=None, how="seed") for c, d, h in SEED] if seed else []
    try:
        found += [dict(a, how="ASX announcement list") for a in todays(f) if is_incident(a["headline"])]
    except SourceError as e:
        print("discovery skipped:", e, file=sys.stderr)
    for a in found:
        # An update of an incident already watched is not a new incident.
        if any(i["code"] == a["code"] and i["date"] <= a["date"] for i in inc.values()):
            continue
        co = names.get(a["code"])
        i = {"id": key(a["code"], a["date"]), "code": a["code"], "company": nice(co.name) if co else a["code"],
             "date": a["date"], "headline": a["headline"], "url": a["url"], "found_by": a["how"],
             "first_seen": t, "updates": [], "reaction": {}}
        inc[i["id"]] = i
        changes.append({"type": "new_incident", "incident": i["id"], "at": t,
                        "text": f"{i['company']} ({i['code']}) disclosed on {i['date']}: {i['headline']}"})
    for i in inc.values():
        ups = updates(i["code"], i["date"], f)
        if ups and not i.get("url"):
            first = next((u for u in ups if u["date"] <= (dt.date.fromisoformat(i["date"]) + dt.timedelta(days=3)).isoformat()), None)
            if first:
                i["url"] = first["url"]
        old = {u["url"] for u in i.get("updates", [])}
        for u in ups:
            if old and u["url"] not in old:
                changes.append({"type": "update", "incident": i["id"], "at": t, "url": u["url"],
                                "text": f"{i['company']} ({i['code']}) update on {u['date']}: {u['headline']}"})
        i["updates"] = ups
        r = reaction(i["code"], i["date"], f)
        was = (i.get("reaction") or {}).get("relative_pct")
        if r.get("relative_pct") is not None and (was is None or abs(r["relative_pct"] - was) >= MOVE_STEP):
            if was is not None or i["first_seen"] != t:
                changes.append({"type": "market_move", "incident": i["id"], "at": t,
                                "text": f"{i['company']} ({i['code']}) shares {r['relative_pct']:+.2f} points against the "
                                        f"ASX 200 over {r.get('trading_days')} trading days from {i['date']}"
                                        + (f" (was {was:+.2f})" if was is not None else "")})
        if r:
            i["reaction"] = r
        i["investigate"] = f"{SITE}/cascade#tab=org&org={urllib_q(i['company'])}&cty=Australia&when={i['date']}"
        i["checked"] = t
    new = {"updated": t, "rule": "A headline is a disclosure, never a finding of cause.",
           "incidents": sorted(inc.values(), key=lambda i: i["date"], reverse=True)}
    return new, changes


def urllib_q(s: str) -> str:
    import urllib.parse
    return urllib.parse.quote(s)


def atom(feed: list[dict], updated: str) -> str:
    def e(s):
        return html.escape(str(s or ""), quote=True)
    items = "".join(
        f"<entry><id>urn:cascade:{e(c['incident'])}:{e(c['type'])}:{e(c['at'])}</id><title>{e(c['text'])}</title>"
        f"<updated>{e(c['at'])}</updated><link href=\"{e(c.get('url') or SITE + '/cascade')}\"/>"
        f"<category term=\"{e(c['type'])}\"/></entry>" for c in feed[:50])
    return (f'<?xml version="1.0" encoding="utf-8"?>\n<feed xmlns="http://www.w3.org/2005/Atom">'
            f"<id>{SITE}/data/cascade/feed.xml</id><title>Cascade watch: Australian cyber disclosures</title>"
            f"<updated>{e(updated)}</updated><link href=\"{SITE}/cascade\"/>{items}</feed>\n")


def notify(changes: list[dict]) -> list[str]:
    urls = [u.strip() for u in os.environ.get("CASCADE_WEBHOOKS", "").split(",") if u.strip().startswith("https://")]
    body = json.dumps({"source": SITE + "/cascade", "changes": changes}).encode()
    secret = os.environ.get("CASCADE_WEBHOOK_SECRET", "").encode()
    sent = []
    for u in urls:
        h = {"content-type": "application/json", "user-agent": "cascade-watch"}
        if secret:
            h["X-Cascade-Signature"] = "sha256=" + hmac.new(secret, body, hashlib.sha256).hexdigest()
        try:
            with urllib.request.urlopen(urllib.request.Request(u, body, h, method="POST"), timeout=20) as r:
                sent.append(f"{r.status}")
        except Exception as ex:  # a subscriber being down never fails the run
            sent.append(f"failed: {type(ex).__name__}")
    return sent


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--seed", action="store_true", help="also add the known past incidents")
    a = ap.parse_args()
    OUT.mkdir(parents=True, exist_ok=True)
    sp, fp = OUT / "watch.json", OUT / "feed.json"
    state = json.loads(sp.read_text()) if sp.exists() else {}
    feed = json.loads(fp.read_text()).get("changes", []) if fp.exists() else []
    new, changes = run(state, HttpFetcher(), a.seed or not state)
    for c in changes:
        print(f"{c['type']:12} {c['text']}")
    if a.dry_run:
        print(f"{len(new['incidents'])} incidents watched, {len(changes)} change(s)")
        return 0
    feed = (changes[::-1] + feed)[:MAX_FEED]
    sp.write_text(json.dumps(new, indent=1, ensure_ascii=False) + "\n")
    fp.write_text(json.dumps({"updated": new["updated"], "changes": feed}, indent=1, ensure_ascii=False) + "\n")
    (OUT / "feed.xml").write_text(atom(feed, new["updated"]))
    if changes:
        print("webhooks:", notify(changes) or "none configured")
    print(f"{len(new['incidents'])} incidents watched, {len(changes)} change(s)")  # last line: read by the workflow
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
