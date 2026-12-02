#!/usr/bin/env python3
"""Part 3 of bench/RULE-staking.md: competing Telegraph specialists asked for validators' effective balance.

    ANJOMAN_API_KEY=... python bench/staking_specialists.py --out bench/out/staking/specialists1

Truth is the finalized effective balance from two beacon nodes, read just before and just after each ask.
Every answer is written to answers.ndjson as it arrives (with receipt and signal hash); a rerun skips
asks already made, so nothing is bought twice.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from integrations.staking.beacon import NODES, Beacon  # noqa: E402
from integrations.staking.specialists import answered_gwei, score  # noqa: E402

INTENT = "VALIDATOR_PERFORMANCE_VERIFY_GENERAL"
VALIDATORS = {237298: "P2P.org active", 2373555: "P2P.org fully withdrawn",
              12330: "compounding, about 289 ETH", 1729639: "compounding, about 1,891 ETH"}
MINERS = [None, "6057", "6056", "6033", "6307", "6270", "5470", "6204"]  # None: the ranked route


def truth(nodes: dict, idx: int) -> dict:
    out = {}
    for name, b in nodes.items():
        try:
            out[name] = int(b.validators([idx])[0]["validator"]["effective_balance"])
        except (RuntimeError, IndexError, KeyError) as e:
            out[name] = f"error: {str(e)[:80]}"
    return out


def main() -> None:
    from integrations.telegraph_guard.tools import anjoman_ask
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", type=Path, required=True)
    a = ap.parse_args()
    a.out.mkdir(parents=True, exist_ok=True)
    log = a.out / "answers.ndjson"
    seen = {(r["validator"], r["asked_miner"]) for r in map(json.loads, log.read_text().splitlines())} if log.exists() else set()
    nodes = {k: Beacon(v) for k, v in NODES.items()}
    for idx, label in VALIDATORS.items():
        for m in MINERS:
            if (idx, m) in seen:
                continue
            before = truth(nodes, idx)
            ans = anjoman_ask(INTENT, {"validator_index": idx}, miner=m)
            after = truth(nodes, idx)
            truths = [v for v in (*before.values(), *after.values()) if isinstance(v, int)]
            agree = len(set(before.values())) == 1 and all(isinstance(v, int) for v in before.values())
            got = answered_gwei(ans.get("result")) if ans.get("ok") else None
            rec = {"validator": idx, "label": label, "asked_miner": m, "route": "ranked" if m is None else "named",
                   "answer_gwei": got, "raw": ans.get("result"), "truth_before": before, "truth_after": after,
                   "nodes_agree": agree, "verdict": score(got, truths), "miner_id": ans.get("miner_id"),
                   "cost_usd": ans.get("cost_usd"), "receipt": ans.get("receipt"), "signal_hash": ans.get("signal_hash"),
                   "error": ans.get("error")}
            with open(log, "a") as f:
                f.write(json.dumps(rec) + "\n")
            print(idx, m or "ranked", rec["miner_id"], got, rec["verdict"], rec["cost_usd"], flush=True)


if __name__ == "__main__":
    main()
