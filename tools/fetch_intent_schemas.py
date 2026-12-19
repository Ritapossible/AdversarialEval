#!/usr/bin/env python3
"""Snapshot the node's published intent schemas into providers/schemas/, or check for drift.

    python tools/fetch_intent_schemas.py                 # refresh every snapshot in providers/schemas/
    python tools/fetch_intent_schemas.py NEW_INTENT ...  # add snapshots
    python tools/fetch_intent_schemas.py --check         # exit 1 if a live request/response schema moved

Only `request`, `response` and `class` fail the check: they are what a Miner must send and answer.
A change of evaluator (adapter, comparator, fusion) does not change the contract, so --check only
warns about it; a new evaluator can still change which answers pass, as CVE_LOOKUP_CVSS showed.
Needs the network, so it runs before a registration and hourly in miner-health, not in offline CI.
"""
import json
import sys
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DIR = ROOT / "providers" / "schemas"
NODE = "https://devnode.telegraphprotocol.com/engine/v1/intents/"


def live(intent: str) -> dict:
    with urllib.request.urlopen(NODE + intent, timeout=30) as r:
        d = json.loads(r.read())
    if not d.get("request") and not d.get("miner_count"):
        sys.exit(f"{intent}: the node returned no schema (misspelled, or a prefix rather than an intent)")
    return d


def contract(d: dict) -> dict:
    return {k: d.get(k) for k in ("class", "request", "response")}


def grader(d: dict) -> dict:
    e = d.get("evaluation") or {}
    a = e.get("adapter") or {}
    return {"kind": e.get("kind"), "via": e.get("via"), "adapter": a.get("registration_id"),
            "adapter_hash": a.get("hash"), "comparator": e.get("comparator"), "fusion": e.get("fusion")}


def main() -> None:
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    intents = args or sorted(p.stem for p in DIR.glob("*.json"))
    if "--check" in sys.argv:
        moved = []
        for i in intents:
            now, saved = live(i), json.loads((DIR / f"{i}.json").read_text())
            if contract(now) != contract(saved):
                moved.append(i)
            elif grader(now) != grader(saved):
                was, new = grader(saved), grader(now)
                diff = ", ".join(f"{k} {was[k]!r} -> {new[k]!r}" for k in new if was[k] != new[k] and k != "adapter_hash")
                print(f"::warning::{i}: the evaluator changed ({diff or 'adapter hash'}). Recheck validation.")
        if moved:
            sys.exit(f"live schema changed for: {', '.join(moved)}. Review, then refresh the snapshots.")
        print(f"{len(intents)} schemas match the node")
        return
    DIR.mkdir(parents=True, exist_ok=True)
    for i in intents:
        (DIR / f"{i}.json").write_text(json.dumps(live(i), indent=2) + "\n")
        print(f"saved {i}")


if __name__ == "__main__":
    main()
