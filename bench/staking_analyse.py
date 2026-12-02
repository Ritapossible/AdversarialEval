#!/usr/bin/env python3
"""Parts 2 and 3 of bench/RULE-staking.md: analyse the live record and the specialist answers.

    python bench/staking_analyse.py --live bench/out/staking/live1 --specialists bench/out/staking/specialists1 \
        --out bench/out/staking/analysis.json

Only epochs where both beacon nodes returned rewards, and agreed, count.
"""
from __future__ import annotations

import argparse
import gzip
import json
import math
import statistics
import sys
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from integrations.staking.beacon import NODES, Beacon, missed, shortfall_gwei  # noqa: E402

GWEI = 1e9
EPOCHS_PER_DAY = 225


def z_two_prop(x1, n1, x2, n2):
    p = (x1 + x2) / (n1 + n2)
    se = math.sqrt(p * (1 - p) * (1 / n1 + 1 / n2)) if 0 < p < 1 else 0
    return ((x1 / n1) - (x2 / n2)) / se if se else 0.0


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--live", type=Path, required=True)
    ap.add_argument("--specialists", type=Path)
    ap.add_argument("--portfolio", type=Path, default=ROOT / "bench/out/staking/portfolio.json")
    ap.add_argument("--out", type=Path, required=True)
    a = ap.parse_args()
    p = json.loads(a.portfolio.read_text())
    groups = {"portfolio": set(p["portfolio"]), "baseline": set(p["baseline"])}
    # Each validator's effective balance, for its own ideal reward (compounding validators hold more than 32 ETH).
    eb_file = a.live / "effective_balances.json"
    if not eb_file.exists():
        ids = sorted(groups["portfolio"] | groups["baseline"])
        vals = Beacon(NODES["lodestar"]).validators(ids)
        eb_file.write_text(json.dumps({"read_from": "lodestar, finalized state, after collection",
                                       "effective_balance_gwei": {v["index"]: int(v["validator"]["effective_balance"]) for v in vals}}))
    eb = {int(k): v for k, v in json.loads(eb_file.read_text())["effective_balance_gwei"].items()}
    used, skipped, disagree, out_of_table = [], [], [], set()
    per = {g: defaultdict(list) for g in groups}          # validator -> [(epoch, missed dict, shortfall, ideal)]
    by_epoch = {g: {} for g in groups}
    for f in sorted(a.live.glob("*.json.gz")):
        rec = json.loads(gzip.decompress(f.read_bytes()))
        e, nodes = rec["epoch"], rec["nodes"]
        if not all("total" in v for v in nodes.values()):
            skipped.append({"epoch": e, "why": {k: v.get("error", "ok")[:120] for k, v in nodes.items()}})
            continue
        if nodes["lighthouse"]["total"] != nodes["lodestar"]["total"]:
            disagree.append(e)
            continue
        used.append(e)
        tot, ideal = nodes["lighthouse"]["total"], {int(k): v for k, v in nodes["lighthouse"]["ideal"].items()}
        for g, ids in groups.items():
            n = mt = 0
            for v in ids:
                r = tot.get(str(v))
                if r is None:
                    continue
                m = missed(tuple(r))
                own = ideal.get(eb.get(v, 32_000_000_000))
                if own is None:  # an effective balance the epoch's table doesn't list: leave it out, counted
                    out_of_table.add(v)
                    continue
                per[g][v].append((e, m, shortfall_gwei(tuple(r), own), sum(own[:3])))
                n += 1
                mt += m["target"]
            by_epoch[g][e] = {"validators": n, "missed_target": mt, "rate": mt / n if n else 0}
    out = {"epochs_used": used, "epochs_skipped": skipped, "epochs_nodes_disagree": disagree,
           "two_node_agreement": f"{len(used)} of {len(used) + len(disagree)} complete epochs identical",
           "validators_without_ideal_entry": sorted(out_of_table)}
    for g in groups:
        rows = [x for v in per[g].values() for x in v]
        n = len(rows)
        sf = sum(x[2] for x in rows)
        ide = sum(x[3] for x in rows)
        out[g] = {"validators": len(per[g]), "validator_epochs": n,
                  "attestation_effectiveness_pct": round(100 * (1 - sf / ide), 3) if ide else None,
                  "missed_source": sum(x[1]["source"] for x in rows), "missed_target": sum(x[1]["target"] for x in rows),
                  "missed_head": sum(x[1]["head"] for x in rows), "offline_validator_epochs": sum(x[1]["offline"] for x in rows),
                  "missed_target_rate_pct": round(100 * sum(x[1]["target"] for x in rows) / n, 3) if n else None,
                  "shortfall_eth": round(sf / GWEI, 6),
                  "shortfall_eth_per_validator_year": round(sf / GWEI / max(1, len(per[g])) / max(1, len(used)) * EPOCHS_PER_DAY * 365, 6)}
    P, Bs = out["portfolio"], out["baseline"]
    out["gap"] = {"missed_target_rate_pct": [P["missed_target_rate_pct"], Bs["missed_target_rate_pct"]],
                  "z": round(z_two_prop(P["missed_target"], P["validator_epochs"], Bs["missed_target"], Bs["validator_epochs"]), 2)}
    # incidents (#47)
    med = {g: statistics.median([x["rate"] for x in by_epoch[g].values()]) if by_epoch[g] else 0 for g in groups}
    inc = []
    for e in used:
        pr, br = by_epoch["portfolio"][e]["rate"], by_epoch["baseline"][e]["rate"]
        if pr >= 0.05 and br < 2 * med["baseline"]:
            inc.append({"epoch": e, "kind": "operator incident", "portfolio_rate": round(pr, 4), "baseline_rate": round(br, 4)})
        elif pr > 2 * med["portfolio"] and br > 2 * med["baseline"] and (pr > 0 and br > 0):
            inc.append({"epoch": e, "kind": "network-wide event", "portfolio_rate": round(pr, 4), "baseline_rate": round(br, 4)})
    offline = []
    for g in groups:
        for v, rows in per[g].items():
            rows = sorted(rows)
            run = best = 0
            for _, m, _, _ in rows:
                run = run + 1 if m["offline"] else 0
                best = max(best, run)
            if best >= 3:
                sf = sum(x[2] for x in rows if x[1]["offline"])
                per_day = (sum(x[3] for x in rows) / len(rows)) * EPOCHS_PER_DAY
                offline.append({"group": g, "validator": v, "longest_offline_epochs": best,
                                "offline_epochs": sum(x[1]["offline"] for x in rows), "of_epochs": len(rows),
                                "shortfall_so_far_eth": round(sf / GWEI, 6),
                                "exposure_eth_per_day_if_still_offline": round(2 * per_day / GWEI, 6)})
    out["incidents"] = {"median_missed_target_rate": {g: round(med[g], 4) for g in groups}, "epochs": inc,
                        "offline_validators": offline, "per_epoch": {g: by_epoch[g] for g in groups}}
    if a.specialists:
        rs = [json.loads(l) for l in (a.specialists / "answers.ndjson").read_text().splitlines()]
        sc = defaultdict(Counter)
        for r in rs:
            sc[r["asked_miner"] or "ranked"][r["verdict"]] += 1
        out["specialists"] = {"asks": len(rs), "cost_usd": round(sum(r["cost_usd"] or 0 for r in rs), 4),
                              "truth_nodes_agree": all(r["nodes_agree"] for r in rs),
                              "by_miner": {m: dict(c) for m, c in sc.items()},
                              "ranked_route_served_by": sorted({r["miner_id"] for r in rs if r["asked_miner"] is None})}
    a.out.write_text(json.dumps(out, indent=1) + "\n")
    print(json.dumps({k: v for k, v in out.items() if k not in ("incidents",)}, indent=1)[:3000])
    print("incidents:", json.dumps(out["incidents"]["epochs"]), "offline:", len(offline))


if __name__ == "__main__":
    main()
