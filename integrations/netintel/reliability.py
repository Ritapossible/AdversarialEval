"""Predictive network reliability (Statseeker use case #42), on real RIPE Atlas connection history.

On a cut-off day T, for every site that is connected at T, the question is: will it suffer an outage of
at least an hour in the next 30 days? A network team uses the answer to install backup links (cellular
or a second carrier) where they will be needed.

Features, from the 90 days before T only (bench/RULE-reliability-capacity.md):
- outages of an hour or more in the last 30 and 90 days;
- hours offline in the last 90 days;
- short drops (under 10 minutes) in the last 30 days: flapping, an early sign of a failing line;
- days since the last outage of an hour or more;
- the carrier's (ASN's) share of sites with an hour-long outage in the window: shared-fate risk.
"""
from __future__ import annotations

import math
from collections import defaultdict

DAY = 86400
LONG_S = 3600        # an outage that matters: an hour or more
FLAP_S = 600         # a short drop: under 10 minutes


def features(out: dict, T: int, asn: dict, sites: list[int]) -> dict[int, list[float]]:
    lo90, lo30 = T - 90 * DAY, T - 30 * DAY
    long_any = {p: any(b - a >= LONG_S for a, b in out.get(p, []) if a >= lo90) for p in sites}
    by_asn = defaultdict(list)
    for p in sites:
        by_asn[asn.get(p)].append(long_any[p])
    base = sum(long_any.values()) / max(1, len(sites))
    carrier = {a: (sum(v) + 20 * base) / (len(v) + 20) for a, v in by_asn.items()}  # smoothed toward the fleet rate
    X = {}
    for p in sites:
        iv = [(a, b) for a, b in out.get(p, []) if a >= lo90 and a < T]
        long90 = [x for x in iv if x[1] - x[0] >= LONG_S]
        long30 = [x for x in long90 if x[0] >= lo30]
        flaps30 = [x for x in iv if x[0] >= lo30 and x[1] - x[0] < FLAP_S]
        hours = sum(b - a for a, b in iv) / 3600
        since = min(90.0, (T - max(b for _, b in long90)) / DAY) if long90 else 90.0
        X[p] = [math.log1p(len(long30)), math.log1p(len(long90)), math.log1p(hours), math.log1p(len(flaps30)),
                since / 90, math.log(carrier.get(asn.get(p), base) + 1e-4)]
    return X


NAMES = ["log1p_long_30d", "log1p_long_90d", "log1p_hours_down_90d", "log1p_flaps_30d", "days_since_long_90",
         "log_carrier_long_share"]


def label(out: dict, T: int, sites: list[int], days: int = 30) -> dict[int, dict]:
    """Next-30-day outcome per site: any outage of an hour or more, and its offline hours from such outages."""
    hi = T + days * DAY
    res = {}
    for p in sites:
        long = [(a, b) for a, b in out.get(p, []) if a >= T and a < hi and b - a >= LONG_S]
        res[p] = {"long_outage": bool(long), "hours": sum(min(b, hi) - a for a, b in long) / 3600}
    return res


def recent_rule(out: dict, T: int, sites: list[int]) -> list[int]:
    """The conventional rule: sites that had an outage of an hour or more in the last 30 days, most outages first."""
    lo30 = T - 30 * DAY
    n = {p: sum(1 for a, b in out.get(p, []) if a >= lo30 and a < T and b - a >= LONG_S) for p in sites}
    return [p for p in sorted(sites, key=lambda p: (-n[p], p)) if n[p] > 0]


def score(chosen: list[int], outcome: dict) -> dict:
    hit = [p for p in chosen if outcome[p]["long_outage"]]
    total_hours = sum(v["hours"] for v in outcome.values())
    pos = sum(v["long_outage"] for v in outcome.values())
    return {"flagged": len(chosen), "had_outage": len(hit), "precision": round(len(hit) / max(1, len(chosen)), 3),
            "sites_with_outage_covered": round(len(hit) / max(1, pos), 3),
            "outage_hours_covered": round(sum(outcome[p]["hours"] for p in chosen) / max(1e-9, total_hours), 3)}
