#!/usr/bin/env python3
"""Run one benchmark round through Anjoman and write records the v2 scorer reads unchanged.

    python bench/anjoman_round.py --out bench/out/round-5 --targets 9002,20260828,29112026,auto \
        [--cases bench/cases-v2.json] [--kinds package,code,unknown] [--max-usd 2.00]
    python bench/score_v2.py bench/out/round-5

Each target runs its cases one at a time; targets run in parallel. One attempt per (case, target):
a re-run skips recorded pairs, so a restart never pays twice. Each call is appended to calls.ndjson
as it returns, with Anjoman's escrow receipt as the charge (rail "escrow", as in rule v2 amendment 4).
"""
from __future__ import annotations

import argparse
import json
import sys
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from integrations.telegraph_guard.tools import anjoman_ask  # noqa: E402

INTENT = "SECURITY_REVIEW_GENERAL"
NAMES = {"9002": "txlens", "20260828": "a1-preflight", "29112026": "nemotron-security-reviewer (ours)",
         "auto": "auto-routed"}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--targets", required=True)
    ap.add_argument("--cases", type=Path, default=ROOT / "bench" / "cases-v2.json")
    ap.add_argument("--kinds", default="package,code,unknown")
    ap.add_argument("--max-usd", type=float, default=2.00)
    a = ap.parse_args()
    cases = json.loads(a.cases.read_text())
    cases = cases if isinstance(cases, list) else cases["cases"]
    kinds = set(a.kinds.split(","))
    cases = [c for c in cases if c["kind"] in kinds]
    a.out.mkdir(parents=True, exist_ok=True)
    path = a.out / "calls.ndjson"
    done = set()
    if path.exists():
        for l in path.read_text().splitlines():
            r = json.loads(l)
            done.add((r["case"], r["miner_id"]))
    lock, spent = threading.Lock(), [0.0]
    targets = a.targets.split(",")
    max_calls = len(cases) * len(targets)
    print(f"{len(cases)} cases x {len(targets)} targets = {max_calls} calls at most; cap ${a.max_usd}", flush=True)

    def run_target(t: str) -> None:
        for c in cases:
            if (c["id"], t) in done:
                continue
            with lock:
                if spent[0] + 0.02 > a.max_usd + 1e-9:
                    print(f"{t}: cap reached", flush=True)
                    return
                spent[0] += 0.02  # reserve the worst case; corrected below
            r = anjoman_ask(INTENT, {"target": c["target"]}, miner=None if t == "auto" else t, timeout=120)
            cost = r.get("cost_usd")
            with lock:
                spent[0] += (cost if cost is not None else 0.02) - 0.02
            rec = {"case": c["id"], "miner_id": t, "miner": NAMES.get(t, t), "target": c["target"],
                   "at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), "rail": "escrow",
                   "http": r.get("http") if r.get("ok") else (r.get("http") or 0),
                   "wall_ms": r.get("ms"), "duration_ms": r.get("ms"),
                   "routed_miner": r.get("miner_id"),
                   "result": r.get("result") if r.get("ok") and isinstance(r.get("result"), dict) else None,
                   "cost_usd": cost, "error": r.get("error"),
                   "escrow_receipt": ({"receipt_hash": r["receipt"], "amount_uusdc": int(round((cost or 0) * 1e6))}
                                      if r.get("receipt") else None)}
            with lock:
                with open(path, "a") as f:
                    f.write(json.dumps(rec) + "\n")
            print(f"{t} {c['id']}: http {rec['http']} {('$' + str(cost)) if cost is not None else ''} "
                  f"{(rec['result'] or {}).get('verdict')}", flush=True)

    with ThreadPoolExecutor(len(targets)) as ex:
        list(ex.map(run_target, targets))
    print(f"spent about ${spent[0]:.2f}", flush=True)


if __name__ == "__main__":
    main()
