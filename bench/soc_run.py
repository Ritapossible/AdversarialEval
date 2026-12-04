#!/usr/bin/env python3
"""Run bench/RULE-soc.md: triage 20 real-indicator alerts four ways and score them against the frozen keys.

    python bench/soc_run.py --out bench/out/soc/run1

Every Telegraph answer is written to answers.ndjson as it arrives; a rerun reuses it and never pays twice.
"""
from __future__ import annotations

import argparse
import json
import sys
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from integrations.soc.triage import INTENTS, SECOND, analyst, reading, two_operator  # noqa: E402

ALERTS = ROOT / "integrations" / "soc" / "data" / "alerts.json"
CAP_USD = 0.65
# Amendment 1 (bench/RULE-soc.md): the ranked route refuses asks, so the first opinion is a named miner.
FIRST = {"url": "6121", "hash": "6121", "cert": "6126"}


def operators() -> dict:
    with urllib.request.urlopen("https://devnode.telegraphprotocol.com/api/miners", timeout=60) as r:
        return {str(m["id"]): m.get("fee_address") for m in json.loads(r.read())}


def main() -> None:
    from integrations.telegraph_guard.tools import anjoman_ask
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--first-named", action="store_true", help="amendment 1: first opinion from FIRST, not the ranked route")
    a = ap.parse_args()
    a.out.mkdir(parents=True, exist_ok=True)
    alerts = json.loads(ALERTS.read_text())["alerts"]
    fee = operators()
    (a.out / "operators.json").write_text(json.dumps(fee, indent=0) + "\n")
    log = a.out / "answers.ndjson"
    # An ask that failed before reaching a miner (e.g. the escrow check) is asked again; a real answer never is.
    seen = {}
    if log.exists():
        for r in map(json.loads, log.read_text().splitlines()):
            if r.get("miner_id") or r.get("skipped"):
                seen[(r["alert"], r["role"], r.get("asked_miner"))] = r
    spent = sum(r.get("cost_usd") or 0 for r in seen.values())

    def ask(al, role, miner=None):
        nonlocal spent
        if (al["id"], role, miner) in seen:
            return seen[(al["id"], role, miner)]
        intent, param, field, _ = INTENTS[al["kind"]]
        if spent >= CAP_USD:
            rec = {"alert": al["id"], "role": role, "asked_miner": miner, "skipped": "spend cap reached"}
        else:
            r = anjoman_ask(intent, {param: al["indicator"]}, miner=miner)
            res = r.get("result") if r.get("ok") else None
            rec = {"alert": al["id"], "role": role, "intent": intent, "asked_miner": miner, "miner_id": r.get("miner_id"),
                   "operator": fee.get(str(r.get("miner_id"))), "result": res, "reading": reading(al["kind"], res),
                   "truth": "bad" if al["truth"] == "malicious" else "good", "cost_usd": r.get("cost_usd"),
                   "receipt": r.get("receipt"), "signal_hash": r.get("signal_hash"), "error": r.get("error")}
            spent += r.get("cost_usd") or 0
        with open(log, "a") as f:
            f.write(json.dumps(rec) + "\n")
        if rec.get("miner_id") or rec.get("skipped"):
            seen[(al["id"], role, miner)] = rec
        print(al["id"], role, rec.get("miner_id"), rec.get("reading"), "truth", al["truth"], flush=True)
        return rec

    rows = []
    for al in alerts:
        alone = analyst(al)
        first = ask(al, "first", FIRST[al["kind"]]) if a.first_named else ask(al, "ranked")
        second_miner = next((m for m in SECOND[al["kind"]] if fee.get(m) and fee.get(m) != first.get("operator")), None)
        second = ask(al, "second", second_miner) if second_miner else {"result": None, "skipped": "no other operator"}
        withev = analyst(al, {k: first.get(k) for k in ("miner_id", "result")} if first.get("result") is not None else
                         {"note": "the provider gave no usable answer", "error": first.get("error")})
        two = two_operator(al["kind"], first.get("result"), second.get("result"))
        rows.append({"id": al["id"], "kind": al["kind"], "key": al["key"],
                     "conventional": "GENUINE", "analyst_alone": alone, "analyst_plus_one": withev, "two_operators": two})
    arms = {"conventional": lambda r: r["conventional"], "analyst_alone": lambda r: r["analyst_alone"]["decision"],
            "analyst_plus_one": lambda r: r["analyst_plus_one"]["decision"], "two_operators": lambda r: r["two_operators"]["decision"]}
    score = {}
    for arm, f in arms.items():
        d = [(f(r), r["key"]) for r in rows]
        score[arm] = {"correct": sum(x == k for x, k in d), "of": len(d),
                      "missed_threats": sum(x == "FALSE_ALARM" and k == "GENUINE" for x, k in d),
                      "false_escalations": sum(x == "GENUINE" and k == "FALSE_ALARM" for x, k in d),
                      "to_a_person": sum(x == "INCOMPLETE" for x, k in d)}
    ans = [r for r in seen.values() if "reading" in r]
    failed = [r for r in map(json.loads, log.read_text().splitlines()) if not r.get("miner_id") and not r.get("skipped")]
    score["asks_that_failed_before_a_miner"] = len(failed)
    by_op = {}
    for r in ans:
        o = by_op.setdefault(r.get("operator") or "?", {"answers": 0, "right": 0, "wrong": 0, "unusable": 0, "miners": set()})
        o["answers"] += 1
        o["miners"].add(str(r.get("miner_id")))
        o["unusable" if r["reading"] is None else "right" if r["reading"] == r["truth"] else "wrong"] += 1
    score["telegraph"] = {"asks": len(ans), "cost_usd": round(sum(r.get("cost_usd") or 0 for r in ans), 4),
                          "by_operator": {k: {**v, "miners": sorted(v["miners"])} for k, v in by_op.items()}}
    (a.out / "triage.json").write_text(json.dumps(rows, indent=1) + "\n")
    (a.out / "score.json").write_text(json.dumps(score, indent=1) + "\n")
    print(json.dumps(score, indent=1))


if __name__ == "__main__":
    main()
