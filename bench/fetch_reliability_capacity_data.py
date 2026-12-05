#!/usr/bin/env python3
"""Fetch the real RIPE Atlas data behind bench/RULE-reliability-capacity.md (Statseeker #42, #43).

    python bench/fetch_reliability_capacity_data.py --data integrations/netintel/data/reliability

- probes.json: US probes connected from before 1 Jun 2025 to after 31 Dec 2025 (committed).
- cache/: measurement 7000 connection events, June to December 2025, per month (committed).
- rtt-probes.json: the 400 sites drawn with random.Random(43) (committed).
- rtt/: measurement 1001 pings, 1 to 14 Oct and 1 to 14 Nov 2025 (about 30 MB; fetched, not committed).
"""
from __future__ import annotations

import argparse
import calendar
import gzip
import json
import random
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from integrations.netintel.atlas_events import _get, fetch_month  # noqa: E402


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", type=Path, required=True)
    a = ap.parse_args()
    d = a.data
    if not (d / "probes.json").exists():
        url, P = "https://atlas.ripe.net/api/v2/probes/?country_code=US&page_size=500&fields=id,geometry,asn_v4,first_connected,last_connected,is_public", []
        while url:
            r = _get(url)
            P += r["results"]
            url = r["next"]
        lo, hi = calendar.timegm((2025, 6, 1, 0, 0, 0)), calendar.timegm((2026, 1, 1, 0, 0, 0))
        alive = [p for p in P if p.get("first_connected") and p["first_connected"] < lo
                 and (p.get("last_connected") or 0) > hi and p.get("geometry")]
        (d / "probes.json").write_text(json.dumps(alive))
    probes = json.loads((d / "probes.json").read_text())
    ids = sorted(p["id"] for p in probes)
    with ThreadPoolExecutor(4) as ex:
        list(ex.map(lambda m: fetch_month(ids, 2025, m, d / "cache"), range(6, 13)))
    if not (d / "rtt-probes.json").exists():
        (d / "rtt-probes.json").write_text(json.dumps(sorted(random.Random(43).sample(ids, 400))))
    rtt_ids = json.loads((d / "rtt-probes.json").read_text())
    periods = {"oct": (calendar.timegm((2025, 10, 1, 0, 0, 0)), calendar.timegm((2025, 10, 15, 0, 0, 0))),
               "nov": (calendar.timegm((2025, 11, 1, 0, 0, 0)), calendar.timegm((2025, 11, 15, 0, 0, 0)))}

    def run(job):
        n, s, e, chunk = job
        fn = d / "rtt" / f"{n}-{chunk[0]}.json.gz"
        if fn.exists():
            return
        r = _get(f"https://atlas.ripe.net/api/v2/measurements/1001/results/?probe_ids={','.join(map(str, chunk))}"
                 f"&start={s}&stop={e}&format=json&fields=prb_id,timestamp,avg,rcvd")
        fn.parent.mkdir(parents=True, exist_ok=True)
        fn.write_bytes(gzip.compress(json.dumps([[x["prb_id"], x["timestamp"], x.get("avg"), x.get("rcvd")] for x in r],
                                                separators=(",", ":")).encode(), mtime=0))
    jobs = [(n, s, e, rtt_ids[i:i + 40]) for n, (s, e) in periods.items() for i in range(0, len(rtt_ids), 40)]
    with ThreadPoolExecutor(3) as ex:
        list(ex.map(run, jobs))


if __name__ == "__main__":
    main()
