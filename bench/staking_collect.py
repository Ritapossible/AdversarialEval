#!/usr/bin/env python3
"""Collect attestation rewards every epoch from two independent beacon nodes (P2P.org use cases 45, 47).

    python bench/staking_collect.py --portfolio bench/out/staking/portfolio.json --out bench/out/staking/live1 --epochs 24

For every new epoch (two behind the head, the oldest the public nodes still serve) it records, for each
validator in the portfolio and the network baseline, the actual and ideal rewards from both nodes,
one gzip file per epoch. The two nodes must agree; a disagreement is recorded, never resolved silently.
"""
from __future__ import annotations

import argparse
import gzip
import json
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from integrations.staking.beacon import NODES, Beacon  # noqa: E402


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--portfolio", type=Path, required=True)
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--epochs", type=int, default=24)
    a = ap.parse_args()
    a.out.mkdir(parents=True, exist_ok=True)
    p = json.loads(a.portfolio.read_text())
    ids = sorted(set(p["portfolio"]) | set(p["baseline"]))
    nodes = {k: Beacon(v) for k, v in NODES.items()}
    def complete(f: Path) -> bool:
        rec = json.loads(gzip.decompress(f.read_bytes()))
        return all("total" in v for v in rec["nodes"].values())

    done = {int(f.name.split(".")[0]) for f in a.out.glob("*.json.gz")}
    retry = {int(f.name.split(".")[0]) for f in a.out.glob("*.json.gz") if not complete(f)}
    while len(done) < a.epochs:
        try:
            head = nodes["lighthouse"].head_epoch()
        except RuntimeError as e:
            print("head:", e, flush=True)
            time.sleep(60)
            continue
        for e in sorted(retry):  # a node that failed: fetch it again while the epoch is still served
            if e < head - 3:
                retry.discard(e)
                continue
            f = a.out / f"{e}.json.gz"
            rec = json.loads(gzip.decompress(f.read_bytes()))
            for name, v in rec["nodes"].items():
                if "total" not in v:
                    try:
                        r = nodes[name].attestation_rewards(e, ids)
                        rec["nodes"][name] = {"ideal": {str(k): x for k, x in r["ideal"].items()},
                                              "total": {str(k): x for k, x in r["total"].items()}, "retried": True}
                    except RuntimeError:
                        pass
            f.write_bytes(gzip.compress(json.dumps(rec, separators=(",", ":")).encode(), mtime=0))
            if complete(f):
                retry.discard(e)
                print(f"epoch {e}: completed on retry", flush=True)
        target = head - 2
        if target in done:
            time.sleep(30)
            continue
        rec = {"epoch": target, "collected_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), "nodes": {}}
        for name, b in nodes.items():
            try:
                r = b.attestation_rewards(target, ids)
                rec["nodes"][name] = {"ideal": {str(k): v for k, v in r["ideal"].items()},
                                      "total": {str(k): v for k, v in r["total"].items()}}
            except RuntimeError as e:
                rec["nodes"][name] = {"error": str(e)[:300]}
        (a.out / f"{target}.json.gz").write_bytes(gzip.compress(json.dumps(rec, separators=(",", ":")).encode(), mtime=0))
        done.add(target)
        ok = [n for n, v in rec["nodes"].items() if "total" in v]
        if len(ok) < 2:
            retry.add(target)
        agree = len(ok) == 2 and rec["nodes"]["lighthouse"]["total"] == rec["nodes"]["lodestar"]["total"]
        print(f"epoch {target}: nodes {ok}, agree={agree}, {len(done)}/{a.epochs}", flush=True)


if __name__ == "__main__":
    main()
