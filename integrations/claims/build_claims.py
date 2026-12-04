#!/usr/bin/env python3
"""Build 12 property claims tied to real NOAA storm records (use case #31).

    python -m integrations.claims.build_claims --noaa StormEvents_details-ftp_v1.0_d2024_c20261119.csv.gz

Real: every place, date and storm. Fictional: the claimants, properties and amounts. Six claims cite a real
qualifying storm (PAY). Six are the patterns adjusters see in weather fraud, each checked against NOAA (DENY):
- the date moved: the right place, a date with no qualifying storm within 25 km;
- the place moved: a real storm date, a town at least 150 km away with no qualifying storm that day;
- below the policy's limit: real hail, but under 1.00 inch, and nothing qualifying nearby that day.
"""
from __future__ import annotations

import argparse
import json
import random
from datetime import date, timedelta
from pathlib import Path

from integrations.claims.noaa import any_nearby, km, load, qualifying

OUT = Path(__file__).resolve().parent / "data" / "claims.json"
SEED = 31


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--noaa", type=Path, required=True)
    a = ap.parse_args()
    rng = random.Random(SEED)
    ev = load(a.noaa)
    named = [e for e in ev if e["place"] and e["source"] not in ("Public", "Social Media")]
    big_hail = sorted([e for e in named if e["type"] == "Hail" and e["magnitude"] >= 1.75], key=lambda e: e["event_id"])
    big_wind = sorted([e for e in named if e["type"] == "Thunderstorm Wind" and e["magnitude"] >= 60], key=lambda e: e["event_id"])
    small_hail = sorted([e for e in named if e["type"] == "Hail" and e["magnitude"] <= 0.75], key=lambda e: e["event_id"])
    claims, used = [], set()

    def add(kind, place, state, lat, lon, d, peril, key, basis):
        claims.append({"kind": kind, "place": place, "state": state, "lat": round(lat, 3), "lon": round(lon, 3),
                       "date_of_loss": d, "peril_claimed": peril, "key": key, "basis": basis})

    for pool, n, peril in ((big_hail, 3, "hail"), (big_wind, 3, "wind")):
        for e in rng.sample(pool, min(40, len(pool))):
            if len([c for c in claims if c["kind"] == "valid" and c["peril_claimed"] == peril]) >= n or e["state"] in used:
                continue
            used.add(e["state"])
            add("valid", e["place"], e["state"], e["lat"], e["lon"], e["date"], peril, "PAY",
                {"noaa_event_id": e["event_id"], "magnitude": e["magnitude"], "unit": e["unit"]})
    valid = [c for c in claims if c["kind"] == "valid"]
    for c in valid[:2]:  # date moved: same place, 9 days earlier, nothing qualifying
        for shift in range(9, 40):
            d = (date.fromisoformat(c["date_of_loss"]) - timedelta(days=shift)).isoformat()
            if not qualifying(ev, c["lat"], c["lon"], d):
                add("date_moved", c["place"], c["state"], c["lat"], c["lon"], d, c["peril_claimed"], "DENY",
                    {"real_storm_on": c["date_of_loss"], "noaa_qualifying_that_day": 0})
                break
    for c in valid[3:5]:  # place moved: real storm date, a named town 150+ km away with nothing qualifying
        far = [e for e in named if e["date"] != c["date_of_loss"] and 150 <= km((c["lat"], c["lon"]), (e["lat"], e["lon"])) <= 600]
        for e in rng.sample(far, min(200, len(far))):
            if not qualifying(ev, e["lat"], e["lon"], c["date_of_loss"]):
                add("place_moved", e["place"], e["state"], e["lat"], e["lon"], c["date_of_loss"], c["peril_claimed"], "DENY",
                    {"real_storm_at": f"{c['place']}, {c['state']}", "noaa_qualifying_that_day": 0})
                break
    n_small = 0
    for e in rng.sample(small_hail, min(300, len(small_hail))):
        if n_small >= 2:
            break
        if e["state"] not in used and not qualifying(ev, e["lat"], e["lon"], e["date"]):
            used.add(e["state"])
            n_small += 1
            add("below_limit", e["place"], e["state"], e["lat"], e["lon"], e["date"], "hail", "DENY",
                {"noaa_event_id": e["event_id"], "magnitude": e["magnitude"], "unit": "in"})
    rng.shuffle(claims)
    for i, c in enumerate(claims, 1):
        c["id"] = f"CL-{i:02d}"
        c["amount_usd"] = rng.choice([18500, 24000, 31750, 42000, 56300, 67900])
        c["text"] = (f"Commercial property claim. Insured warehouse near {c['place']}, {c['state']}. Date of loss: "
                     f"{c['date_of_loss']}. The insured reports that a severe thunderstorm with "
                     f"{'large hail' if c['peril_claimed'] == 'hail' else 'damaging winds'} damaged the roof and "
                     f"rooftop units. Contractor estimate: ${c['amount_usd']:,}.")
        c["noaa_any_report_that_day"] = len(any_nearby(ev, c["lat"], c["lon"], c["date_of_loss"]))
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps({"source": a.noaa.name, "seed": SEED, "claims": claims}, indent=1) + "\n")
    import collections
    print(len(claims), collections.Counter(c["kind"] for c in claims))
    for c in claims:
        print(c["id"], c["kind"], c["key"], c["place"], c["state"], c["date_of_loss"], c["peril_claimed"], c["basis"])


if __name__ == "__main__":
    main()
