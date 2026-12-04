#!/usr/bin/env python3
"""Run bench/RULE-maintenance.md on real Backblaze drive data (use case #26).

    python bench/maintenance_run.py --train <snap-train.json.gz> --test <snap-test.json.gz> --afr <afr-q3.json> \
        --out bench/out/maintenance/run1

Snapshots are built from Backblaze's public quarters with integrations/maintenance/backblaze.py.
"""
from __future__ import annotations

import argparse
import gzip
import json
import re
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from integrations.maintenance.predict import (CRITICAL, features, fit, model_prior, outcome, rule_flag,  # noqa: E402
                                              score)
from integrations.nim import ULTRA, chat_json  # noqa: E402

BUDGET_SHARE = 0.005          # replace at most 0.5% of the fleet
INVESTIGATE = 80              # Nemotron reviews a fixed, evenly spaced sample of the budgeted alarms
AFR_MODELS = ["ST12000NM0008", "HGST HUH721212ALE604"]
AFR_MINERS = ["6302", "6126", "5357", "6204"]
AFR_TOLERANCE_PP = 0.3


def load(p: Path) -> dict:
    return json.loads(gzip.decompress(p.read_bytes()))


def investigate(d: dict, prior: dict) -> dict:
    hist = [{k: h.get(k) for k in ("date", "smart_5_raw", "smart_197_raw", "smart_198_raw", "smart_187_raw")}
            for h in d.get("history") or []][-7:]
    prompt = ("You are a data-centre reliability engineer. A risk model has flagged this hard drive. Decide whether to "
              "replace it now (planned, $300) or keep watching it. An unplanned failure costs $1,000, so replace only if "
              "it is likely (30% or more) to fail in the next 11 weeks.\n"
              f"Model: {d['model']}, {d['capacity_tb']} TB, power-on {round((d.get('smart_9_raw') or 0) / 8760, 1)} years, "
              f"temperature {d.get('smart_194_raw')} C.\n"
              f"SMART now: " + ", ".join(f"{k.replace('_raw', '')}={d.get(k)}" for k in CRITICAL) + "\n"
              f"Last 7 days of SMART 5, 197, 198, 187: {json.dumps(hist)}\n"
              f"This model's failure share in the last quarter: {round(100 * prior.get(d['model'], prior['_base']), 2)}% "
              f"over 11 weeks (fleet {round(100 * prior['_base'], 2)}%).\n"
              'Reply with JSON only: {"decision": "REPLACE_NOW|WATCH", "probability": 0.0-1.0, "reason": "one sentence"}')
    r = chat_json(prompt, model=ULTRA, max_tokens=200)
    j = r["json"] or {}
    dec = str(j.get("decision", "")).upper()
    return {"decision": dec if dec in ("REPLACE_NOW", "WATCH") else None, "probability": j.get("probability"),
            "reason": j.get("reason"), "seconds": r["seconds"], "usage": r["usage"], "error": r["error"]}


def afr_from(answer) -> float | None:
    text = json.dumps(answer) if not isinstance(answer, str) else answer
    m = re.search(r"(\d+(?:\.\d+)?)\s*%", text)
    return float(m.group(1)) if m else None


def main() -> None:
    from integrations.telegraph_guard.tools import anjoman_ask
    ap = argparse.ArgumentParser()
    ap.add_argument("--train", type=Path, required=True)
    ap.add_argument("--test", type=Path, required=True)
    ap.add_argument("--afr", type=Path, required=True)
    ap.add_argument("--out", type=Path, required=True)
    a = ap.parse_args()
    a.out.mkdir(parents=True, exist_ok=True)
    tr, te = load(a.train), load(a.test)
    train, test = tr["drives"], te["drives"]
    prior = model_prior(train)
    ids_tr, ids_te = list(train), list(test)
    Xtr = np.array([features(train[s], prior) for s in ids_tr])
    ytr = np.array([1.0 if train[s]["failed_on"] else 0.0 for s in ids_tr])
    model = fit(Xtr, ytr)
    p = score(model, np.array([features(test[s], prior) for s in ids_te]))
    order = [ids_te[i] for i in np.argsort(-p)]
    failed = {s for s in ids_te if test[s]["failed_on"]}
    rule = {s for s in ids_te if rule_flag(test[s])}
    k_budget = int(BUDGET_SHARE * len(ids_te))
    top = order[:k_budget]
    res = {"fleet": len(ids_te), "failed_in_window": len(failed), "train_day0": tr["day0"], "test_day0": te["day0"],
           "test_through": te["through"], "budget_drives": k_budget,
           "policies": {"run to failure": outcome(set(), failed, len(ids_te)),
                        "Backblaze SMART rule": outcome(rule, failed, len(ids_te)),
                        "learned risk, same count as the rule": outcome(set(order[:len(rule)]), failed, len(ids_te)),
                        "learned risk, top 0.5%": outcome(set(top), failed, len(ids_te)),
                        "SMART rule capped at 0.5% (most critical sectors first)": outcome(
                            set(sorted(rule, key=lambda s: -sum((test[s].get(k) or 0) for k in CRITICAL))[:k_budget]),
                            failed, len(ids_te))},
           "model": model}
    # Investigator on an evenly spaced sample of the budgeted alarms (rank order), fixed by the rule.
    step = max(1, k_budget // INVESTIGATE)
    sample = top[::step][:INVESTIGATE]
    inv = []
    for s in sample:
        r = investigate(test[s], prior)
        inv.append({"serial": s, "model": test[s]["model"], "risk": round(float(p[ids_te.index(s)]), 4),
                    "failed_on": test[s]["failed_on"], **r})
        print(s, r["decision"], "failed" if test[s]["failed_on"] else "-", flush=True)
    sf = {x["serial"] for x in inv if x["failed_on"]}
    keep = {x["serial"] for x in inv if x["decision"] == "REPLACE_NOW"}
    res["investigator_sample"] = {"drives": len(inv), "failed": len(sf),
                                  "replace_all_flagged": outcome({x["serial"] for x in inv}, sf, len(inv)),
                                  "replace_only_REPLACE_NOW": outcome(keep, sf, len(inv)),
                                  "no_decision": sum(x["decision"] is None for x in inv)}
    (a.out / "investigations.json").write_text(json.dumps(inv, indent=1) + "\n")
    # Telegraph: fleet reliability facts, checked against the rate computed from the same public data.
    truth = json.loads(a.afr.read_text())
    log = a.out / "afr_answers.ndjson"
    done = {(r["model"], r["asked_miner"]) for r in map(json.loads, log.read_text().splitlines())} if log.exists() else set()
    for m in AFR_MODELS:
        for miner in AFR_MINERS:
            if (m, miner) in done:
                continue
            q = (f"According to Backblaze's Drive Stats, what was the annualized failure rate (AFR) of the hard drive "
                 f"model {m} in Q3 2025? Give the percentage.")
            r = anjoman_ask("RESEARCH_QUERY_GENERAL", {"question": q}, miner=miner)
            got = afr_from(r.get("result")) if r.get("ok") else None
            t = truth[m]["afr_pct"]
            rec = {"model": m, "asked_miner": miner, "miner_id": r.get("miner_id"), "question": q, "answer": r.get("result"),
                   "afr_answered_pct": got, "afr_from_data_pct": t,
                   "verdict": "no answer" if got is None else "matches" if abs(got - t) <= AFR_TOLERANCE_PP else "wrong",
                   "cost_usd": r.get("cost_usd"), "receipt": r.get("receipt"), "signal_hash": r.get("signal_hash"),
                   "error": r.get("error")}
            with open(log, "a") as f:
                f.write(json.dumps(rec) + "\n")
            print(m, miner, got, "truth", t, rec["verdict"], flush=True)
    rs = [json.loads(l) for l in log.read_text().splitlines()]
    res["telegraph_afr"] = {"asks": len(rs), "cost_usd": round(sum(r["cost_usd"] or 0 for r in rs), 4),
                            "by_miner": {m: [r["verdict"] for r in rs if r["asked_miner"] == m] for m in AFR_MINERS}}
    (a.out / "results.json").write_text(json.dumps(res, indent=1) + "\n")
    print(json.dumps({k: v for k, v in res.items() if k != "model"}, indent=1))


if __name__ == "__main__":
    main()
