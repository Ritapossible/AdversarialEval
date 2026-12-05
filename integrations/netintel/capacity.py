"""Network capacity and capital allocation (Statseeker use case #43), on real RIPE Atlas latency.

RIPE Atlas doesn't measure bandwidth, but a link that runs out of capacity shows it: its round-trip time
rises at the local busy hours, as queues fill, and falls back at night. That evening inflation is the
signal capacity planners look for. High latency on its own usually just means distance.

Per site and day, in local time (UTC offset from longitude):
  quiet RTT  = median RTT between 03:00 and 06:00;
  busy RTT   = median RTT between 19:00 and 23:00;
  inflation  = busy - quiet.
A site is congested in a period when the median daily inflation, over at least 7 days with both windows
measured, is 10 ms or more (bench/RULE-reliability-capacity.md).
"""
from __future__ import annotations

import statistics
from collections import defaultdict

QUIET = range(3, 6)
BUSY = range(19, 23)
CONGESTED_MS = 10.0
MIN_DAYS = 7


def site_stats(rows: list[list], lon: float) -> dict:
    """rows: [timestamp, avg_ms, rcvd]. Returns median RTT, median daily inflation and days measured."""
    off = round(lon / 15) * 3600
    day = defaultdict(lambda: {"q": [], "b": [], "all": []})
    for ts, avg, rcvd in rows:
        if not rcvd or avg is None or avg <= 0:
            continue
        t = ts + off
        h, d = (t % 86400) // 3600, t // 86400
        day[d]["all"].append(avg)
        if h in QUIET:
            day[d]["q"].append(avg)
        elif h in BUSY:
            day[d]["b"].append(avg)
    infl = [statistics.median(v["b"]) - statistics.median(v["q"]) for v in day.values() if v["q"] and v["b"]]
    allv = [x for v in day.values() for x in v["all"]]
    return {"median_rtt_ms": round(statistics.median(allv), 2) if allv else None,
            "inflation_ms": round(statistics.median(infl), 2) if len(infl) >= MIN_DAYS else None,
            "days": len(infl)}


def congested(s: dict) -> bool | None:
    return None if s["inflation_ms"] is None else s["inflation_ms"] >= CONGESTED_MS


def pick(stats: dict, k: int, by: str) -> list[int]:
    """The k sites to upgrade, ranked by `median_rtt_ms` (conventional) or `inflation_ms` (busy-hour signal)."""
    ok = [p for p, s in stats.items() if s[by] is not None]
    return sorted(ok, key=lambda p: (-stats[p][by], p))[:k]
