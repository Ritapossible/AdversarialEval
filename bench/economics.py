#!/usr/bin/env python3
"""Provider economics over time: cost per correctly fulfilled task, reliability and latency.

    python bench/economics.py bench/out/round-2 bench/out/round-3 bench/out/round-4 bench/out/round-5 \
        --rank 9002=1,20260828=2,29112026=10 --json bench/out/economics.json

Scores every round with the unchanged v2 grader (score_v2.score_rounds), then prints one table per
provider across rounds. Re-run it after each new round to reassess continuously as providers change.
--rank gives the node's current ranks, so the latest round can be compared with the ranking.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from score_v2 import score_rounds  # noqa: E402

NAMES = {"20260828": "a1-preflight", "9002": "txlens", "29112026": "Nemotron Security Reviewer (NVIDIA, ours)",
         "auto": "auto-routed", "auto-routed": "auto-routed", "osv-baseline": "free OSV lookup"}


def kendall_tau_b(xs: list[float], ys: list[float]) -> float | None:
    n, conc, disc, tx, ty = len(xs), 0, 0, 0, 0
    for i in range(n):
        for j in range(i + 1, n):
            dx, dy = xs[i] - xs[j], ys[i] - ys[j]
            if dx == 0 and dy == 0:
                continue
            if dx == 0:
                tx += 1
            elif dy == 0:
                ty += 1
            elif dx * dy > 0:
                conc += 1
            else:
                disc += 1
    denom = ((conc + disc + tx) * (conc + disc + ty)) ** 0.5
    return (conc - disc) / denom if denom else None


def row(t: dict) -> dict:
    calls = t.get("calls") or 0
    return {"correct": t.get("correct"), "answerable": t.get("answerable_called"),
            "accuracy": t.get("accuracy"), "ci95": t.get("wilson95"),
            "reliability": round(t["valid_verdict"] / calls, 3) if calls else None,
            "charged_usd": t.get("charged_onchain_usdc"), "usd_per_correct": t.get("cost_per_correct_onchain"),
            "median_ms": t.get("median_ms")}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("rounds", nargs="+", type=Path)
    ap.add_argument("--rank", default="")
    ap.add_argument("--json", type=Path)
    a = ap.parse_args()
    scored = score_rounds(a.rounds, HERE / "cases-v2.json")
    table: dict[str, dict] = {}
    for rnd, data in scored["rounds"].items():
        for mid, t in data["targets"].items():
            table.setdefault(mid, {})[rnd] = row(t)
    latest = a.rounds[-1].name
    out = {"rounds": [r.name for r in a.rounds], "providers": table}
    if a.rank:
        ranks = dict(kv.split("=") for kv in a.rank.split(","))
        pts = [(int(r), table[m][latest]["accuracy"]) for m, r in ranks.items()
               if m in table and latest in table[m] and table[m][latest]["accuracy"] is not None]
        out["rank_vs_accuracy"] = {"round": latest, "pairs": pts,
                                   "kendall_tau_b": kendall_tau_b([-p[0] for p in pts], [p[1] for p in pts])}
    if a.json:
        a.json.write_text(json.dumps(out, indent=1, default=str) + "\n")
    for mid, rounds in sorted(table.items(), key=lambda kv: -(kv[1].get(latest, {}).get("accuracy") or -1)):
        if latest not in rounds:
            continue
        print(f"\n{NAMES.get(mid, mid)} ({mid})")
        for rnd in out["rounds"]:
            r = rounds.get(rnd)
            if r:
                acc = f"{r['correct']}/{r['answerable']}" if r["answerable"] else "-"
                print(f"  {rnd:9} correct {acc:7} reliability {r['reliability']}  charged ${r['charged_usd']}  "
                      f"per correct ${r['usd_per_correct']}  median {r['median_ms']} ms")
    if "rank_vs_accuracy" in out:
        print("\nrank vs accuracy:", out["rank_vs_accuracy"])


if __name__ == "__main__":
    main()
