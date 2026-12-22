#!/usr/bin/env python3
"""Match the rows of a pool batch to the node's verdict on each one.

The node identifies a submitted row only by its row_hash and returns no content
(GET /api/evalpool/submissions/mine). This tool recomputes each row's hash with the
documented rule, so a reviewer holding the batch can see the node's verdict per row:

  row_hash = keccak256 of the row's stored form: a compact JSON object with the keys
  prompt, chosen, rejected, then truth when present; each text is Unicode NFC, runs of
  whitespace collapsed to one space, ends trimmed, and escaped as Go's encoding/json does
  (<, > and & written as unicode escapes). (anjoman.ai/docs/scoring/contribute-evaluation-data)

    python tools/material/node_status.py BATCH.jsonl --intent INTENT --submitter 0x...
    python tools/material/node_status.py BATCH.jsonl --mine mine.json      # offline, a saved /mine reply

Prints the count per status and reason, and how many rows matched. With --meta it also
breaks the verdicts down by a field of the sidecar meta (default: flaw). Reads public
node data only; writes nothing unless --out is given.
"""
from __future__ import annotations

import argparse
import collections
import json
import re
import sys
import unicodedata
import urllib.request

NODE = "https://devnode.telegraphprotocol.com"
KEYS = ("prompt", "chosen", "rejected", "truth")


def keccak256(data: bytes) -> str:
    try:
        from eth_hash.auto import keccak
        return keccak(data).hex()
    except ImportError:  # pycryptodome
        from Crypto.Hash import keccak as k
        return k.new(data=data, digest_bits=256).hexdigest()


def normalise(text: str) -> str:
    return re.sub(r"\s+", " ", unicodedata.normalize("NFC", text)).strip()


def go_json_string(text: str) -> str:
    return json.dumps(text, ensure_ascii=False).replace("<", "\\u003c").replace(">", "\\u003e").replace("&", "\\u0026")


def stored_form(row: dict) -> str:
    parts = [f'"{k}":{go_json_string(normalise(row[k]))}' for k in KEYS if k in row and row[k] is not None]
    return "{" + ",".join(parts) + "}"


def row_hash(row: dict) -> str:
    return keccak256(stored_form(row).encode("utf-8"))


def fetch_mine(intent: str, submitter: str, node: str = NODE) -> list[dict]:
    rows, offset = [], 0
    while True:
        url = f"{node}/api/evalpool/submissions/mine?submitter={submitter}&intent_id={intent}&limit=5000&offset={offset}"
        with urllib.request.urlopen(url, timeout=60) as r:
            page = json.load(r).get("rows") or []
        rows += page
        if len(page) < 5000:
            return rows
        offset += len(page)


def match(rows: list[dict], mine: list[dict]) -> list[tuple[int, dict | None]]:
    by_hash = {m["row_hash"].lower().removeprefix("0x"): m for m in mine}
    return [(i, by_hash.get(row_hash(r))) for i, r in enumerate(rows)]


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("batch")
    ap.add_argument("--intent")
    ap.add_argument("--submitter")
    ap.add_argument("--mine", help="a saved /mine reply (JSON) instead of asking the node")
    ap.add_argument("--meta", help="sidecar meta JSONL, one line per row")
    ap.add_argument("--by", default="flaw", help="meta field to break verdicts down by")
    ap.add_argument("--out", help="write per-row verdicts (index, row_hash, status, reason) as JSONL")
    a = ap.parse_args(argv)

    rows = [json.loads(l) for l in open(a.batch, encoding="utf-8") if l.strip()]
    if a.mine:
        mine = json.load(open(a.mine)).get("rows") or []
    elif a.intent and a.submitter:
        mine = fetch_mine(a.intent, a.submitter)
    else:
        ap.error("give --mine, or --intent and --submitter")
    pairs = match(rows, mine)
    verdict = lambda m: f'{m["status"]}/{m.get("reason_code") or "-"}' if m else "not found on the node"
    print(f"{sum(m is not None for _, m in pairs)} of {len(rows)} rows matched")
    for k, n in collections.Counter(verdict(m) for _, m in pairs).most_common():
        print(f"  {n:5}  {k}")
    if a.meta:
        meta = [json.loads(l) for l in open(a.meta, encoding="utf-8") if l.strip()]
        table = collections.defaultdict(collections.Counter)
        for i, m in pairs:
            table[str(meta[i].get(a.by))][verdict(m)] += 1
        print(f"by {a.by}:")
        for k in sorted(table):
            print(f"  {k}: " + ", ".join(f"{v} {n}" for n, v in table[k].most_common()))
    if a.out:
        with open(a.out, "w", encoding="utf-8") as f:
            for i, m in pairs:
                f.write(json.dumps({"index": i, "row_hash": row_hash(rows[i]), "status": m and m["status"],
                                    "reason": m and m.get("reason_code")}) + "\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
