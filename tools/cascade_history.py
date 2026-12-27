"""Past ASX cyber disclosures and what followed: the record Cascade's forecasts are scored on.

For the largest ASX companies (by today's market value), every announcement from 2019 on is read
from the company's own ASX list. A headline with cyber-incident words (the watcher's rule, in
tools/cascade_watch.py) opens an incident; later ones within 90 days are its updates. For each
incident two questions are resolved from public data:

  Q1 underperform  Did the shares fall more than 2 points against the S&P/ASX 200 over the
                   5 trading days from the disclosure? (asx-share-price /reaction: Yahoo closes)
  Q2 follow_up     Did the company make another cyber announcement within 30 days?

The forecasts are a base rate that learns in time order: the forecast for an incident uses only
the incidents disclosed before it, p = (1 + yes) / (2 + n). Each is scored with the Brier score
against what happened, next to a coin flip (0.5, Brier 0.25). Output: site/data/cascade/history.json.

Limits, stated in the file: the company set is today's largest, so companies that later shrank or
delisted are missing (survivorship); a headline match is a disclosure, not a measured breach.

  python3 tools/cascade_history.py [--top 150] [--since 2019]
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tools"))

from providers.kit.http import HttpFetcher  # noqa: E402
from providers.services import asxdata as A  # noqa: E402
import cascade_watch as W  # noqa: E402

OUT = ROOT / "site" / "data" / "cascade" / "history.json"
QUESTIONS = {
    "underperform": {"text": "Will the shares fall more than 2 points against the S&P/ASX 200 over the 5 trading days from the disclosure?",
                     "horizon_trading_days": 5, "threshold_points": -2.0},
    "follow_up": {"text": "Will the company make another cyber announcement within 30 days?", "horizon_days": 30},
}
GAP = 90  # days: a cyber headline this long after the last one opens a new incident


def incidents_for(code: str, since: int, f) -> list[dict]:
    rows = []
    for y in range(since, dt.date.today().year + 1):
        try:
            got, _ = A.announcements(code, y, f)
        except Exception:  # noqa: BLE001 - a year that cannot be read is skipped
            continue
        rows += [a for a in got if W.is_incident(a.headline)]
        time.sleep(0.3)
    rows.sort(key=lambda a: (a.date, a.url))
    out = []
    for a in rows:
        if out and (dt.date.fromisoformat(a.date) - dt.date.fromisoformat(out[-1]["last"])).days <= GAP:
            out[-1]["announcements"].append({"date": a.date, "headline": a.headline, "url": a.url})
            out[-1]["last"] = a.date
            continue
        out.append({"code": code, "date": a.date, "headline": a.headline, "url": a.url, "last": a.date,
                    "announcements": [{"date": a.date, "headline": a.headline, "url": a.url}]})
    return out


def resolve(i: dict, f, today: dt.date) -> dict:
    """The two outcomes, or None while a question's horizon has not passed."""
    r = W.reaction(i["code"], i["date"], f) if i["date"] < today.isoformat() else {}
    # /reaction with days=10 also reports the 5-day move only through its own window, so ask for 5.
    from providers.services import REGISTRY
    st, b = REGISTRY["asx-share-price"].handle(
        "/reaction", json.dumps({"ticker": i["code"], "date": i["date"], "days": 5}).encode(), f)
    under = None
    if st == 200 and b.get("relative_pct") is not None and b.get("trading_days") == 5:
        under = b["relative_pct"] < QUESTIONS["underperform"]["threshold_points"]
    d0 = dt.date.fromisoformat(i["date"])
    follow = None
    if (today - d0).days > 30:
        follow = any(d0 < dt.date.fromisoformat(a["date"]) <= d0 + dt.timedelta(days=30) for a in i["announcements"])
    return {"underperform": under, "follow_up": follow,
            "relative_pct_5d": b.get("relative_pct") if st == 200 else None,
            "relative_pct_10d": r.get("relative_pct")}


def score(incs: list[dict]) -> dict:
    """Time-ordered base-rate forecasts and their Brier scores, per question."""
    out = {}
    for q in QUESTIONS:
        yes = n = 0
        rows = []
        for i in sorted(incs, key=lambda i: i["date"]):
            p = round((1 + yes) / (2 + n), 4)
            o = i["outcomes"].get(q)
            i.setdefault("forecasts", {})[q] = p
            if o is None:
                continue
            rows.append((p, 1 if o else 0))
            yes += 1 if o else 0
            n += 1
        brier = round(sum((p - o) ** 2 for p, o in rows) / len(rows), 4) if rows else None
        out[q] = {"question": QUESTIONS[q]["text"], "resolved": len(rows), "yes": sum(o for _, o in rows),
                  "brier": brier, "brier_coin_flip": 0.25,
                  "skill_vs_coin": round(1 - brier / 0.25, 3) if brier is not None else None,
                  "next_forecast": round((1 + yes) / (2 + n), 4)}
    return out


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--top", type=int, default=150)
    ap.add_argument("--since", type=int, default=2019)
    a = ap.parse_args()
    f = HttpFetcher(timeout=30, deadline=60)
    d = A.directory(f)
    codes = [c.code for c in sorted(d.values(), key=lambda c: -(c.market_cap or 0))[:a.top]]
    codes += [c for c in W.SEED_CODES if c in d and c not in codes] if hasattr(W, "SEED_CODES") else \
             [s[0] for s in W.SEED if s[0] in d and s[0] not in codes]
    today = dt.date.today()
    from concurrent.futures import ThreadPoolExecutor

    def one(c: str) -> list[dict]:
        got = []
        for i in incidents_for(c, a.since, f):
            i["company"] = W.nice(d[c].name)
            i["outcomes"] = resolve(i, f, today)
            got.append(i)
            print(f"{c:5} {i['date']} {i['outcomes']}  {i['headline'][:60]}", flush=True)
        return got

    incs = []
    with ThreadPoolExecutor(max_workers=8) as ex:  # eight companies at a time: about 1.5 s per ASX page
        for k, got in enumerate(ex.map(one, codes)):
            incs += got
            if k % 25 == 24:
                print(f"... {k + 1}/{len(codes)} companies read", flush=True)
    summary = score(incs)
    OUT.write_text(json.dumps({
        "updated": dt.datetime.now(dt.timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z"),
        "method": ("Backtest: each forecast is the base rate of the incidents disclosed before it, p = (1 + yes) / (2 + n), "
                   "scored with the Brier score against what happened. A coin flip scores 0.25; lower is better."),
        "companies_read": len(codes), "since": a.since, "questions": QUESTIONS, "scores": summary,
        "limits": ["Companies are today's largest by market value: those that shrank or delisted are missing (survivorship).",
                   "A headline with cyber words is a disclosure, not a measured breach.",
                   "Share moves are market facts, not evidence of cause."],
        "incidents": sorted(incs, key=lambda i: i["date"], reverse=True)}, indent=1, ensure_ascii=False) + "\n")
    print(json.dumps(summary, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
