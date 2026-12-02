#!/usr/bin/env python3
"""A third source for the live P2P.org record: does a public archive beacon node return the same rewards?

    python bench/staking_archive_check.py --live bench/out/staking/live1 --out bench/out/staking/archive-check.json

Not part of the frozen rule; reported separately. The two live nodes keep only the last 2 or 3 epochs. An
archive node keeps every epoch, which would let assurance look back in time, but only if it agrees with
nodes read live. This compares it, epoch by epoch and validator by validator, with what was collected live.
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
from integrations.staking.beacon import Beacon  # noqa: E402

ARCHIVE = "https://docs-demo.quiknode.pro"  # QuickNode's public documentation endpoint (Lighthouse, archive)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--live", type=Path, required=True)
    ap.add_argument("--out", type=Path, required=True)
    a = ap.parse_args()
    arch = Beacon(ARCHIVE)
    rows = []
    for f in sorted(a.live.glob("*.json.gz")):
        rec = json.loads(gzip.decompress(f.read_bytes()))
        live = {k: v for k, v in rec["nodes"].items() if "total" in v}
        if not live:
            continue
        ref = next(iter(live.values()))["total"]
        ids = sorted(int(k) for k in ref)
        try:
            got = arch.attestation_rewards(rec["epoch"], ids)["total"]
        except RuntimeError as e:
            rows.append({"epoch": rec["epoch"], "error": str(e)[:200]})
            continue
        diff = [k for k in ref if tuple(ref[k]) != tuple(got.get(int(k), ()))]
        rows.append({"epoch": rec["epoch"], "live_nodes": sorted(live), "validators": len(ref),
                     "identical": len(ref) - len(diff), "different": len(diff), "examples": diff[:5]})
        print(rows[-1] if diff else f"epoch {rec['epoch']}: identical for {len(ref)}", flush=True)
        time.sleep(1)
    ok = [r for r in rows if "different" in r]
    out = {"archive": ARCHIVE, "epochs_compared": len(ok),
           "epochs_identical": sum(r["different"] == 0 for r in ok),
           "validator_epochs_compared": sum(r["validators"] for r in ok),
           "validator_epochs_different": sum(r["different"] for r in ok), "per_epoch": rows}
    a.out.write_text(json.dumps(out, indent=1) + "\n")
    print({k: v for k, v in out.items() if k != "per_epoch"})


if __name__ == "__main__":
    main()
