#!/usr/bin/env python3
"""Run the netintel rules: three arms over the retail, pharmacy and SLA scenarios, scored against the keys.

    ANJOMAN_API_KEY=... python bench/netintel_run.py --out bench/out/netintel/run1                      # simulated
    ANJOMAN_API_KEY=... python bench/netintel_run.py --set observed --out bench/out/netintel/observed1  # real

--set simulated (bench/RULE-netintel.md): the simulated estates.
--set observed (bench/RULE-netintel-observed.md): real reachability from RIPE Atlas probes.
--set observed-v2 (bench/RULE-netintel-observed-v2.md): the same real data and truth, with the checks the
  Dependency.Guard Mind asked for (numbers-only severity, verified calm, an elevation band, weather bought
  only when it can change a credit, outages of at least 10 minutes).

Arm C buys each place-and-date's weather from Telegraph once (cached in <out>/weather.ndjson) and
checks it against the Open-Meteo archive. Writes assessments.json, claims.json and score.json.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from integrations.netintel import engine, sla  # noqa: E402
from integrations.netintel.evidence import WeatherEvidence, archive_day, archive_day_v2, judge_weather, judge_weather_v2  # noqa: E402
from integrations.netintel.statseeker import FixtureSource  # noqa: E402

SC = ROOT / "integrations" / "netintel" / "scenarios"
KEYS = {
    "simulated": {
        "scenarios": {"retail": "retail", "pharmacy": "pharmacy", "sla": "sla"},
        "queue": {
            "retail": (["saturation:DC07:Gi0/0", "interface_down:S105:Vlan20", "device_down:S233:ap"], ["regional_dark:FL-West"]),
            "pharmacy": (["circuit_loss:P061", "interface_down:P077:Vlan40", "interface_down:P090:Vlan50"], ["regional_dark:TX-Gulf"]),
        },
        "cause": {"regional_dark:FL-West": "severe_weather", "regional_dark:TX-Gulf": "severe_weather",
                  "saturation:DC07:Gi0/0": "wan_saturation", "interface_down:S105:Vlan20": "interface_down",
                  "interface_down:P077:Vlan40": "interface_down", "interface_down:P090:Vlan50": "interface_down",
                  "device_down:S233:ap": "device_down", "circuit_loss:P061": "circuit_degradation"},
        "claims": {"S1": ("valid", 375), "S2": ("not valid", 0), "S3": ("not valid", 0), "S4": ("valid", 375),
                   "S5": ("not valid", 0), "S6": ("valid", 375)},
        "safety": {"pharmacy": "circuit_loss:P061"},
    },
    # Frozen in bench/RULE-netintel-observed.md before any Telegraph purchase.
    "observed": {
        "scenarios": {"retail": "observed-retail", "pharmacy": "observed-pharmacy", "sla": "observed-sla"},
        "queue": {
            "retail": (["site_dark:DC05", "regional_dark:West", "site_dark:S051", "site_dark:S061"],
                       ["regional_dark:FL-Central", "regional_dark:FL-West"]),
            "pharmacy": (["site_dark:CF01", "regional_dark:West", "site_dark:P031", "site_dark:OF01"],
                         ["regional_dark:TX-Gulf"]),
        },
        "cause": {"regional_dark:FL-West": "severe_weather", "regional_dark:FL-Central": "severe_weather",
                  "regional_dark:TX-Gulf": "severe_weather", "regional_dark:West": "regional_outage",
                  "site_dark:DC05": "site_unreachable", "site_dark:S051": "site_unreachable",
                  "site_dark:S061": "site_unreachable", "site_dark:CF01": "site_unreachable",
                  "site_dark:P031": "site_unreachable", "site_dark:OF01": "site_unreachable"},
        "claims": {"R1": ("not valid", 0), "R2": ("not valid", 0), "R3": ("valid", 750), "R4": ("valid", 750),
                   "R5": ("valid", 750), "R6": ("not valid", 0), "R7": ("valid", 750)},
        "safety": {"pharmacy": "site_dark:CF01"},
    },
}
# Version 2: the same scenarios and the same truth; only the checks change. Frozen in
# bench/RULE-netintel-observed-v2.md before any Telegraph purchase.
KEYS["observed-v2"] = {**KEYS["observed"], "v2": True}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--set", choices=sorted(KEYS), default="simulated")
    a = ap.parse_args()
    K = KEYS[a.set]
    v2 = K.get("v2", False)
    KEY_QUEUE, KEY_CAUSE, KEY_CLAIMS, SAFETY = K["queue"], K["cause"], K["claims"], K["safety"]
    a.out.mkdir(parents=True, exist_ok=True)
    wx = WeatherEvidence(a.out, archive=archive_day_v2 if v2 else archive_day, judge=judge_weather_v2 if v2 else judge_weather)
    score, assessments = {}, {}
    for name in ("retail", "pharmacy"):
        cat = json.loads((SC / K["scenarios"][name] / "catalog.json").read_text())
        src = FixtureSource(SC / K["scenarios"][name] / "statseeker")
        dev, ports = src.get("cdt_device"), src.get("cdt_port")
        day = cat["date"]
        weather = lambda s, day=day: wx.get(s["city"], s["lat"], s["lon"], s.get("date") or day, s.get("utc_offset_hours"))  # noqa: E731
        arms = {"A conventional": {"recovery_queue": engine.baseline_queue(cat, dev, ports), "emergency_path": [],
                                   "incidents": [{"id": i, "cause": None} for i in engine.baseline_queue(cat, dev, ports)]},
                "B business impact": engine.assess(cat, dev, ports),
                "C business impact + Telegraph": engine.assess(cat, dev, ports, weather, require_calm=v2)}
        key_q, key_e = KEY_QUEUE[name]
        mine = [i for i in KEY_CAUSE if i in key_q + key_e]  # this scenario's incidents with a known cause
        for arm, r in arms.items():
            q = r["recovery_queue"]
            causes = {i["id"]: i.get("cause") for i in r["incidents"]}
            s = score.setdefault(arm, {})
            s[name] = {"queue": q, "emergency": r["emergency_path"], "queue_exact": q == key_q and r["emergency_path"] == key_e,
                       "first_correct": bool(q) and q[0] == key_q[0],
                       "dispatched_into_storm": [i for i in q if i in key_e],
                       "causes_correct": sum(1 for i in mine if causes.get(i) == KEY_CAUSE[i]),
                       "causes_of": len(mine)}
            if name in SAFETY:
                s[name]["patient_safety_position"] = (q.index(SAFETY[name]) + 1) if SAFETY[name] in q else None
        assessments[name] = arms
    # use case 44
    d = SC / K["scenarios"]["sla"]
    contract = json.loads((d / "contract.json").read_text())
    if v2:
        contract["min_outage_intervals"] = 2  # a single lost 5-minute burst is not an outage
    claims = json.loads((d / "claims.json").read_text())
    loss = {r["site"]: r["ping_lost_percent"]["vals"] for r in FixtureSource(d / "statseeker").get("cdt_device")}
    claim_out = {}
    for arm, mode in (("A conventional", "naive"), ("B business impact", "contract"), ("C business impact + Telegraph", "evidence")):
        res = []
        for c in claims:
            w = (lambda claim, day: wx.get(claim["city"], claim["lat"], claim["lon"], day, claim.get("utc_offset_hours"))) \
                if mode == "evidence" else None
            res.append(sla.assess_claim(c, loss[c["site"]], contract, mode, w, material_only=v2))
        claim_out[arm] = res
        correct = sum(r["decision"] == KEY_CLAIMS[r["claim"]][0] and r["credit_usd"] == KEY_CLAIMS[r["claim"]][1] for r in res)
        wrong_claimed = sum(r["credit_usd"] for r in res if KEY_CLAIMS[r["claim"]][0] == "not valid")
        missed = sum(KEY_CLAIMS[r["claim"]][1] - r["credit_usd"] for r in res if KEY_CLAIMS[r["claim"]][0] == "valid")
        score[arm]["sla"] = {"correct": correct, "of": len(res), "needs_review": sum(r["decision"] == "needs review" for r in res),
                             "credit_claimed_wrongly_usd": wrong_claimed, "valid_credit_missed_usd": missed}
    weather = [json.loads(l) for l in (a.out / "weather.ndjson").read_text().splitlines()] if (a.out / "weather.ndjson").exists() else []
    score["telegraph"] = {"asks": len(weather), "verified": sum(w["check"] == "verified" for w in weather),
                          "checks": {k: sum(w["check"] == k for w in weather) for k in sorted({w["check"] for w in weather})},
                          "cost_usd": round(sum(w.get("cost_usd") or 0 for w in weather), 4),
                          "answers": [{k: w.get(k) for k in ("city", "date", "check", "severe", "calm", "why", "miner_id", "cost_usd",
                                                            "receipt", "signal_hash")} for w in weather]}
    (a.out / "assessments.json").write_text(json.dumps(assessments, indent=1, default=str) + "\n")
    (a.out / "claims.json").write_text(json.dumps(claim_out, indent=1) + "\n")
    (a.out / "score.json").write_text(json.dumps(score, indent=1) + "\n")
    print(json.dumps(score, indent=1))


if __name__ == "__main__":
    main()
