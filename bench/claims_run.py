#!/usr/bin/env python3
"""Run bench/RULE-claims.md: 12 weather claims tied to real NOAA records, four ways (use case #31).

    python bench/claims_run.py --out bench/out/claims/run1
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from integrations.claims.adjust import (adjust, archive_calm, fact_claim, fact_reading, research_question,  # noqa: E402
                                        research_reading)
from integrations.netintel.evidence import archive_day  # noqa: E402

CLAIMS = ROOT / "integrations" / "claims" / "data" / "claims.json"
HUNYUAN_MINER, FACT_MINER = "6302", "5417"


def main() -> None:
    from integrations.telegraph_guard.tools import anjoman_ask
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", type=Path, required=True)
    a = ap.parse_args()
    a.out.mkdir(parents=True, exist_ok=True)
    claims = json.loads(CLAIMS.read_text())["claims"]
    log = a.out / "evidence.ndjson"
    seen = {r["claim"]: r for r in map(json.loads, log.read_text().splitlines())} if log.exists() else {}
    rows = []
    def ask_source(c, src):
        if src == "hunyuan":
            r = anjoman_ask("RESEARCH_QUERY_GENERAL", {"question": research_question(c)}, miner=HUNYUAN_MINER)
            reading = research_reading(r.get("result"))
        else:
            r = anjoman_ask("FACT_CHECK_GENERAL", {"claim": fact_claim(c)}, miner=FACT_MINER)
            reading = fact_reading(r.get("result"))
        return {"miner_id": r.get("miner_id"), "result": r.get("result"), "reading": reading, "cost_usd": r.get("cost_usd"),
                "receipt": r.get("receipt"), "signal_hash": r.get("signal_hash"), "error": r.get("error")}

    for c in claims:
        rec = seen.get(c["id"]) or {"claim": c["id"]}
        changed = c["id"] not in seen
        for src in ("hunyuan", "fact_check"):
            # an ask that never reached the miner (node error, not charged) is asked again; an answer never is
            if src not in rec or (not rec[src].get("miner_id") and not rec[src].get("cost_usd")):
                rec[src] = {**ask_source(c, src), "attempt": (rec.get(src) or {}).get("attempt", 0) + 1}
                changed = True
        if "archive" not in rec or rec["archive"] is None:
            rec["archive"] = archive_day(c["lat"], c["lon"], c["date_of_loss"])
            changed = True
        if changed:
            with open(log, "a") as fh:
                fh.write(json.dumps(rec) + "\n")
            seen[c["id"]] = rec
        e = seen[c["id"]]
        bought = {"tencent_hunyuan_research": e["hunyuan"]["result"] or {"error": e["hunyuan"]["error"]},
                  "fact_check": e["fact_check"]["result"] or {"error": e["fact_check"]["error"]}}
        alone = adjust(c)
        tg = adjust(c, bought)
        full = adjust(c, {**bought, "weather_record_open_meteo_archive": e["archive"]})
        guarded = "REFER" if full["decision"] == "PAY" and archive_calm(e["archive"]) else full["decision"]
        rows.append({"id": c["id"], "kind": c["kind"], "key": c["key"], "amount_usd": c["amount_usd"],
                     "fast_track": "PAY", "adjuster_alone": alone, "adjuster_plus_telegraph": tg,
                     "adjuster_plus_telegraph_and_record": {**full, "decision_after_guard": guarded}})
        print(c["id"], c["kind"], c["key"], "| alone", alone["decision"], "| +tg", tg["decision"], "| +record", guarded,
              "| hunyuan", e["hunyuan"]["reading"], "fact", e["fact_check"]["reading"], flush=True)
    ways = {"fast_track": lambda r: r["fast_track"], "adjuster_alone": lambda r: r["adjuster_alone"]["decision"],
            "adjuster_plus_telegraph": lambda r: r["adjuster_plus_telegraph"]["decision"],
            "adjuster_plus_telegraph_and_record": lambda r: r["adjuster_plus_telegraph_and_record"]["decision_after_guard"]}
    score = {}
    for w, f in ways.items():
        d = [(f(r), r["key"], r["amount_usd"]) for r in rows]
        score[w] = {"correct": sum(x == k for x, k, _ in d), "of": len(d),
                    "paid_wrongly_usd": sum(m for x, k, m in d if x == "PAY" and k == "DENY"),
                    "denied_wrongly_usd": sum(m for x, k, m in d if x == "DENY" and k == "PAY"),
                    "referred": sum(x == "REFER" for x, _, _ in d)}
    ev = list(seen.values())
    truth = {c["id"]: ("yes" if c["key"] == "PAY" else "no") for c in claims}
    for src in ("hunyuan", "fact_check"):
        score[f"telegraph_{src}"] = {"right": sum(e[src]["reading"] == truth[e["claim"]] for e in ev),
                                     "wrong": sum(e[src]["reading"] not in (None, truth[e["claim"]]) for e in ev),
                                     "no_clear_answer": sum(e[src]["reading"] is None for e in ev),
                                     "cost_usd": round(sum(e[src]["cost_usd"] or 0 for e in ev), 4)}
    (a.out / "decisions.json").write_text(json.dumps(rows, indent=1) + "\n")
    (a.out / "score.json").write_text(json.dumps(score, indent=1) + "\n")
    print(json.dumps(score, indent=1))


if __name__ == "__main__":
    main()
