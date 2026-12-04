#!/usr/bin/env python3
"""Run bench/RULE-inspection.md on the VisA set (use case #27).

    python bench/inspection_run.py --out bench/out/inspection/run1

Every model call is written to calls.ndjson as it happens; a rerun skips calls already made.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from integrations.inspection.inspect import consensus, inspect  # noqa: E402
from integrations.nim import NANO_OMNI, SUPER_VL  # noqa: E402

DATA = ROOT / "integrations" / "inspection" / "data"
ARMS = {"super_vl_ref": (SUPER_VL, True), "super_vl_noref": (SUPER_VL, False), "nano_omni_ref": (NANO_OMNI, True)}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", type=Path, required=True)
    a = ap.parse_args()
    a.out.mkdir(parents=True, exist_ok=True)
    s = json.loads((DATA / "set.json").read_text())
    refs = {i["category"]: DATA / i["image"] for i in s["items"] if i["role"] == "reference"}
    units = [i for i in s["items"] if i["role"] != "reference"]
    log = a.out / "calls.ndjson"
    done = {(r["image"], r["arm"]): r for r in map(json.loads, log.read_text().splitlines())} if log.exists() else {}
    for u in units:
        for arm, (model, use_ref) in ARMS.items():
            if (u["image"], arm) in done:
                continue
            r = inspect(s["specs"][u["category"]], DATA / u["image"], model, refs[u["category"]] if use_ref else None)
            rec = {"image": u["image"], "category": u["category"], "key": u["key"], "visa_label": u["visa_label"], "arm": arm, **r}
            with open(log, "a") as f:
                f.write(json.dumps(rec) + "\n")
            done[(u["image"], arm)] = rec
            print(u["image"], arm, r["verdict"], "key", u["key"], flush=True)
    policies = {arm: (lambda u, arm=arm: done[(u["image"], arm)]["verdict"] or "HOLD") for arm in ARMS}
    policies["consensus_super_nano"] = lambda u: consensus(done[(u["image"], "super_vl_ref")]["verdict"],
                                                           done[(u["image"], "nano_omni_ref")]["verdict"])
    out = {}
    for name, f in policies.items():
        v = [(f(u), u["key"], u["category"]) for u in units]
        row = {"defects_caught": sum(x == "REJECT" and k == "REJECT" for x, k, _ in v),
               "defects_escaped": sum(x == "PASS" and k == "REJECT" for x, k, _ in v),
               "good_rejected": sum(x == "REJECT" and k == "PASS" for x, k, _ in v),
               "held": sum(x == "HOLD" for x, k, _ in v),
               "defective": sum(k == "REJECT" for _, k, _ in v), "good": sum(k == "PASS" for _, k, _ in v)}
        row["by_category"] = {c: {"caught": sum(x == "REJECT" and k == "REJECT" for x, k, cc in v if cc == c),
                                  "escaped": sum(x == "PASS" and k == "REJECT" for x, k, cc in v if cc == c),
                                  "good_rejected": sum(x == "REJECT" and k == "PASS" for x, k, cc in v if cc == c)}
                              for c in s["specs"]}
        out[name] = row
    calls = list(done.values())
    out["calls"] = {arm: {"n": sum(c["arm"] == arm for c in calls),
                          "no_verdict": sum(c["arm"] == arm and c["verdict"] is None for c in calls),
                          "median_seconds": sorted(c["seconds"] for c in calls if c["arm"] == arm)[len(units) // 2],
                          "prompt_tokens": sum((c["usage"] or {}).get("prompt_tokens", 0) for c in calls if c["arm"] == arm),
                          "completion_tokens": sum((c["usage"] or {}).get("completion_tokens", 0) for c in calls if c["arm"] == arm)}
                    for arm in ARMS}
    (a.out / "score.json").write_text(json.dumps(out, indent=1) + "\n")
    print(json.dumps({k: {kk: vv for kk, vv in v.items() if kk != "by_category"} for k, v in out.items()}, indent=1))


if __name__ == "__main__":
    main()
