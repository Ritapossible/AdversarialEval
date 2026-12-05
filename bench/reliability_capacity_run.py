#!/usr/bin/env python3
"""Run bench/RULE-reliability-capacity.md: Statseeker #42 (predictive reliability) and #43 (capacity planning)
on real RIPE Atlas data.

    python bench/reliability_capacity_run.py --data <dir with probes.json, cache/, rtt/, rtt-probes.json> \
        --out bench/out/reliability-capacity/run1
"""
from __future__ import annotations

import argparse
import calendar
import gzip
import json
import statistics
import sys
from collections import defaultdict
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from integrations.maintenance.predict import fit, score as lr_score  # noqa: E402
from integrations.netintel.atlas_events import asn_of, connected_at, outages  # noqa: E402
from integrations.netintel.capacity import congested, pick, site_stats  # noqa: E402
from integrations.netintel.reliability import DAY, NAMES, features, label, recent_rule, score  # noqa: E402

BUDGET = 0.05
T_TRAIN = calendar.timegm((2025, 9, 1, 0, 0, 0))
T_TEST = calendar.timegm((2025, 12, 1, 0, 0, 0))
HIST_START = calendar.timegm((2025, 6, 1, 0, 0, 0))
END = calendar.timegm((2026, 1, 1, 0, 0, 0))


def reliability(data: Path) -> dict:
    probes = json.loads((data / "probes.json").read_text())
    ids = {p["id"] for p in probes}
    ev = []
    for f in sorted((data / "cache").glob("msm7000-2025-*.json.gz")):
        ev += json.loads(gzip.decompress(f.read_bytes()))
    ev.sort()
    out = outages(ev, HIST_START, END, ids)
    asn = asn_of(ev)

    def frame(T):
        up = connected_at(ev, T)
        sites = sorted(p for p in ids if up.get(p, True))
        X = features(out, T, asn, sites)
        return sites, np.array([X[p] for p in sites]), label(out, T, sites)

    s_tr, X_tr, y_tr = frame(T_TRAIN)
    model = fit(X_tr, np.array([1.0 if y_tr[p]["long_outage"] else 0.0 for p in s_tr]))
    s_te, X_te, y_te = frame(T_TEST)
    rank = [s_te[i] for i in np.argsort(-lr_score(model, X_te))]
    k = int(BUDGET * len(s_te))
    rule = recent_rule(out, T_TEST, s_te)
    base = sum(v["long_outage"] for v in y_te.values()) / len(s_te)
    hits = [p for p in rank[:k] if y_te[p]["long_outage"]]
    lead = [min(a for a, b in out[p] if a >= T_TEST and b - a >= 3600) - T_TEST for p in hits]
    return {"sites_train": len(s_tr), "sites_test": len(s_te), "budget_sites": k,
            "test_base_rate": round(base, 3),
            "test_outage_hours_total": round(sum(v["hours"] for v in y_te.values()), 1),
            "policies": {"recent-outage rule (all it flags)": score(rule, y_te),
                         "recent-outage rule, capped at 5%": score(rule[:k], y_te),
                         "learned risk, top 5%": score(rank[:k], y_te),
                         "random 5% (expected)": {"precision": round(base, 3), "outage_hours_covered": BUDGET}},
            "learned_lead_time_days_median": round(statistics.median(lead) / DAY, 1) if lead else None,
            "model": {**model, "names": NAMES}}


def capacity(data: Path) -> dict:
    probes = {p["id"]: p for p in json.loads((data / "probes.json").read_text())}
    ids = json.loads((data / "rtt-probes.json").read_text())
    rows = {"oct": defaultdict(list), "nov": defaultdict(list)}
    for f in sorted((data / "rtt").glob("*.json.gz")):
        period = f.name.split("-")[0]
        for p, ts, avg, rcvd in json.loads(gzip.decompress(f.read_bytes())):
            rows[period][p].append([ts, avg, rcvd])
    st = {per: {p: site_stats(rows[per][p], probes[p]["geometry"]["coordinates"][0]) for p in ids} for per in rows}
    k = int(BUDGET * len(ids))
    nov_cong = {p for p in ids if congested(st["nov"][p])}
    measured_nov = [p for p in ids if st["nov"][p]["inflation_ms"] is not None]

    def judge(chosen):
        c = [p for p in chosen if congested(st["nov"][p])]
        return {"upgraded": len(chosen), "congested_in_november": len(c),
                "precision": round(len(c) / max(1, len(chosen)), 3),
                "share_of_november_congestion_addressed": round(len(c) / max(1, len(nov_cong)), 3),
                "chosen_median_rtt_ms": round(statistics.median(st["oct"][p]["median_rtt_ms"] for p in chosen), 1)}
    oct_cong = {p for p in ids if congested(st["oct"][p])}
    return {"sites": len(ids), "measured_october": sum(st["oct"][p]["inflation_ms"] is not None for p in ids),
            "measured_november": len(measured_nov), "budget_upgrades": k,
            "congested_october": len(oct_cong), "congested_november": len(nov_cong),
            "persisted": len(oct_cong & nov_cong),
            "policies": {"highest average latency (conventional)": judge(pick(st["oct"], k, "median_rtt_ms")),
                         "highest busy-hour inflation": judge(pick(st["oct"], k, "inflation_ms"))},
            "per_site": {str(p): {"oct": st["oct"][p], "nov": st["nov"][p]} for p in ids}}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", type=Path, required=True)
    ap.add_argument("--out", type=Path, required=True)
    a = ap.parse_args()
    a.out.mkdir(parents=True, exist_ok=True)
    r = reliability(a.data)
    (a.out / "reliability.json").write_text(json.dumps(r, indent=1) + "\n")
    print(json.dumps({k: v for k, v in r.items() if k != "model"}, indent=1))
    c = capacity(a.data)
    (a.out / "capacity.json").write_text(json.dumps(c, indent=1) + "\n")
    print(json.dumps({k: v for k, v in c.items() if k != "per_site"}, indent=1))


if __name__ == "__main__":
    main()
