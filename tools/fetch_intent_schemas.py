#!/usr/bin/env python3
"""Snapshot the node's published intent schemas into providers/schemas/, or check for drift.

    python tools/fetch_intent_schemas.py                 # refresh every snapshot in providers/schemas/
    python tools/fetch_intent_schemas.py NEW_INTENT ...  # add snapshots
    python tools/fetch_intent_schemas.py --check         # exit 1 if a live request/response schema moved

Only `request`, `response` and `class` are compared: the evaluation block (current adapter, scoring
keys) changes with every canonical promotion and does not change what a Miner must send.
Needs the network, so it runs before a registration, not in offline CI.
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


def main() -> None:
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    intents = args or sorted(p.stem for p in DIR.glob("*.json"))
    if "--check" in sys.argv:
        moved = [i for i in intents if contract(live(i)) != contract(json.loads((DIR / f"{i}.json").read_text()))]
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
