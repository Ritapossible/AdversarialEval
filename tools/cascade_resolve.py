"""Cascade resolve: track checkable propositions about watched incidents to resolution.

The missing half of evaluation and historical accuracy (requirement 4.9): the app makes
claims about incidents every day, and nothing until now recorded whether those claims later
turned out to be confirmed. This job keeps a log of yes/no propositions — seeded from the
canon incidents and spawned automatically for every incident the watcher discovers — and
re-asks the open ones through Telegraph on EVENT_OUTCOME_RESOLUTION_GENERAL, routed by
ranking, one paid question per proposition per run.

Runs on a schedule (.github/workflows/cascade-resolve.yml):

  1. Spawn. Every incident in watch.json that has no proposition yet gets one, in a fixed
     template: did the incident expose customer data? A proposition about a disclosure five
     days old is honestly unresolvable today; the same proposition weeks later is the
     lifecycle closing its own loop.
  2. Resolve. Open propositions are asked oldest first, at most PER_RUN per run so the cost
     stays bounded. Each ask goes to Telegraph's ask endpoint exactly as the site's
     /api/telegraph sends it — {query, intent, maxBudgetUsd, idempotencyKey} with the
     Anjoman key in ANJOMAN_API_KEY — and the check records the Miner that answered, its
     rank, the payment receipt, the cost and the evidence.
  3. Judge the evidence, not the answer. A proposition is confirmed (or refuted) only when
     the answer carries a quote verified verbatim in its source. A bare "yes" from any
     Miner — however highly ranked — is recorded but changes nothing: the log is a measure
     of evidence, not of claims. This is the same fail-closed standard the Verify tab
     documents, applied over time.
  4. Publish. The state lives in site/data/cascade/resolutions.json so a run only reports
     what is new, and the Accuracy tab reads it like any other Cascade data.

An unresolved proposition is never a "no": absence of evidence is not evidence of absence.
The ransomware control seed (a claim the record does not support) stays open forever by
design — a system that cannot confirm a false claim is the point of the exercise.

Direct mode (--direct) asks the resolution Miner's own endpoint without payment, labelled
routed: false, and exists for the bootstrap seeding and for local testing. Scheduled runs
never fall back to it: if Telegraph cannot take payment the question is simply not asked,
and the run says so.

  python3 tools/cascade_resolve.py [--dry-run] [--seed] [--direct] [--max N]
"""
from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import json
import os
import re
import sys
import urllib.error
import urllib.parse
import urllib.request
import uuid
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "site" / "data" / "cascade"

UPSTREAM = os.environ.get("TELEGRAPH_ASK_URL", "https://backend.telegraphprotocol.com/engine/ask")
INTENT = "EVENT_OUTCOME_RESOLUTION_GENERAL"
MAX_ASK_USD = float(os.environ.get("CASCADE_MAX_ASK_USD", "0.01"))
PER_RUN = int(os.environ.get("CASCADE_RESOLVE_PER_RUN", "6"))
MAX_PROPOSITIONS = 40
MAX_CHECKS = 50  # per proposition, oldest dropped first; the terminal one is never dropped
DIRECT_URL = os.environ.get("CASCADE_RESOLVE_DIRECT_URL", "https://miner.sportwarren.com/event-outcome")

# The canon propositions, seeded on the first run: every confirmation a judge can check by
# following the source URL, plus one negative control that must never confirm.
SEED = [
    ("moveit-2023-scale", "MOVEit/CL0P breach, 2023",
     "Did the 2023 MOVEit data breach compromise more than 2,000 organizations?"),
    ("medibank-2022-exfiltration", "Medibank cyber incident, 13 Oct 2022",
     "Did the 2022 Medibank cyberattack exfiltrate personal and health information?"),
    ("medibank-2022-darkweb", "Medibank cyber incident, 13 Oct 2022",
     "Did the Medibank attackers publish stolen data on the dark web?"),
    ("dpworld-2023-ports", "DP World cyberattack, Nov 2023",
     "Did the November 2023 DP World cyberattack disrupt Australian port operations?"),
    ("crowdstrike-2024-impact", "CrowdStrike outage, 19 Jul 2024",
     "Did the July 2024 CrowdStrike outage disrupt airlines and hospitals?"),
    ("crowdstrike-2024-ransomware-control", "CrowdStrike outage, 19 Jul 2024",
     "Was the 2024 CrowdStrike outage caused by a ransomware attack?"),
    ("romania-water-2025-operations", "Romanian Waters ransomware attack, Dec 2025",
     "Did the December 2025 ransomware attack on Romania water utilities disrupt operations?"),
]

MONTHS = ("January", "February", "March", "April", "May", "June", "July", "August", "September",
          "October", "November", "December")


def now() -> str:
    return dt.datetime.now(dt.timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def prop_key(proposition: str) -> str:
    return hashlib.sha256(proposition.strip().lower().encode()).hexdigest()[:16]


def spawn_text(company: str, date: str) -> str:
    """The fixed template for a watched incident. The company is named as the watcher names it,
    legal suffix and all: precision beats elegance when the answer must be checkable."""
    y, m, _ = date.split("-")
    return (f"Did the cyber incident disclosed by {company} in {MONTHS[int(m) - 1]} {y} "
            "expose customer data?")


def spawn(state: dict, incidents: list[dict], t: str) -> list[dict]:
    """One proposition per watched incident, in the fixed template, never duplicated.
    Returns the spawn events for the run log."""
    have = {p.get("incident_id") for p in state.get("propositions", [])}
    events = []
    for i in incidents:
        if i["id"] in have or len(state.get("propositions", [])) + len(events) >= MAX_PROPOSITIONS + len(SEED):
            continue
        text = spawn_text(i.get("company") or i["code"], i["date"])
        state.setdefault("propositions", []).append({
            "id": f"watch-{i['id'].lower()}", "incident_id": i["id"],
            "incident": f"{i.get('company') or i['code']}, disclosed {i['date']}",
            "proposition": text, "origin": "watch", "created": t, "status": "open", "checks": []})
        events.append({"type": "spawned", "text": f"watching for resolution: {text}"})
    return events


def seed(state: dict, t: str) -> list[dict]:
    have = {p["id"] for p in state.get("propositions", [])}
    events = []
    for pid, incident, text in SEED:
        if pid in have:
            continue
        state.setdefault("propositions", []).append({
            "id": pid, "incident_id": None, "incident": incident, "proposition": text,
            "origin": "seed", "created": t, "status": "open", "checks": []})
        events.append({"type": "seeded", "text": f"seeded: {text}"})
    return events


def verdict(answer: dict) -> tuple[str | None, bool, str]:
    """The evidence standard, applied to one Miner answer. A proposition moves to confirmed or
    refuted only on verbatim-verified evidence; every other answer — including a confident bare
    yes — leaves it open and says why. The miner's own answer may carry the outcome at the top
    level or one envelope deep (engine result wrapping)."""
    if not isinstance(answer, dict):
        return None, False, "the answer was not an object"
    if "outcome" not in answer and isinstance(answer.get("result"), dict):
        answer = answer["result"]
    outcome = answer.get("outcome")
    ev = answer.get("evidence") or {}
    quote = (ev.get("quote") or "").strip()
    verified = ev.get("quote_verified") is True
    if outcome in ("yes", "no"):
        if verified and quote:
            return ("confirmed" if outcome == "yes" else "refuted", True,
                    f"{outcome}, quote verified verbatim in the source")
        return None, False, f"{outcome} claimed but the evidence is not verbatim-verified"
    if outcome == "unresolved":
        return None, False, "unresolved: the record does not explicitly confirm it"
    return None, False, "no outcome in the answer"


def evidence_of(answer: dict) -> dict:
    if isinstance(answer, dict) and "outcome" not in answer and isinstance(answer.get("result"), dict):
        answer = answer["result"]
    ev = (answer or {}).get("evidence") or {}
    keep = ("title", "url", "publish_date", "quote", "quote_verified", "coverage", "source")
    return {k: ev[k] for k in keep if ev.get(k) is not None}


def ask_telegraph(question: str, timeout: float = 90) -> dict:
    """One routed ask through Telegraph, the same body the site's own proxy sends. Returns a
    check skeleton with whatever came back — including failures, which are data too."""
    key = os.environ.get("ANJOMAN_API_KEY") or os.environ.get("TELEGRAPH_API_KEY")
    if not key:
        return {"routed": True, "error": "no ANJOMAN_API_KEY in the environment; the question was not asked"}
    body = {"query": question, "intent": INTENT, "maxBudgetUsd": MAX_ASK_USD, "idempotencyKey": str(uuid.uuid4())}
    req = urllib.request.Request(UPSTREAM, method="POST",
                                 headers={"Content-Type": "application/json", "User-Agent": "cascade-resolve/1.0",
                                          "Authorization": f"Bearer {key}"},
                                 data=json.dumps(body).encode())
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            status, up = r.status, json.loads(r.read() or b"{}")
    except urllib.error.HTTPError as e:
        try:
            up = json.loads(e.read() or b"{}")
        except json.JSONDecodeError:
            up = {}
        return {"routed": True, "error": f"Telegraph answered HTTP {e.code}: "
                f"{str(up.get('message') or up.get('error') or '')[:160]}"}
    except (urllib.error.URLError, TimeoutError, OSError, json.JSONDecodeError) as e:
        return {"routed": True, "error": f"Telegraph unreachable: {str(e)[:140]}"}
    if status != 200 or not isinstance(up.get("result"), dict):
        return {"routed": True, "error": f"Telegraph answered HTTP {status}: "
                f"{str(up.get('message') or up.get('error') or '')[:160]}"}
    r, rc = up.get("result") or {}, up.get("receipt") or {}
    pay = (r.get("payments") or [{}])[0]
    amount = rc.get("amount_uusdc") or pay.get("amount_uusdc")
    return {"routed": True,
            "miner": {"id": str(r.get("miner_id") or rc.get("miner") or ""), "name": r.get("miner_name"),
                      "rank": r.get("served_rank")},
            "receipt": {"hash": rc.get("receipt_hash") or pay.get("receipt_hash"), "epoch": rc.get("epoch_id"),
                        "amount_usd": int(amount) / 1e6 if str(amount or "").isdigit() else None},
            "cost_usd": r.get("cost_usd_total") or r.get("cost_usd"), "duration_ms": r.get("duration_ms"),
            "answer": r.get("result") if isinstance(r.get("result"), dict) else {}}


def ask_direct(question: str, timeout: float = 90) -> dict:
    """The resolution Miner's own endpoint, unpaid and labelled as such: bootstrap and local
    testing only, never a scheduled fallback."""
    url = DIRECT_URL + "?event=" + urllib.parse.quote(question)
    t0 = dt.datetime.now(dt.timezone.utc)
    try:
        with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "cascade-resolve/1.0"}),
                                    timeout=timeout) as r:
            answer = json.loads(r.read() or b"{}")
    except (urllib.error.URLError, urllib.error.HTTPError, TimeoutError, OSError, json.JSONDecodeError) as e:
        return {"routed": False, "error": f"direct endpoint unreachable: {str(e)[:140]}"}
    ms = int((dt.datetime.now(dt.timezone.utc) - t0).total_seconds() * 1000)
    return {"routed": False, "miner": {"id": "6309", "name": "fourcast-sports-intelligence", "rank": None},
            "receipt": {}, "cost_usd": 0, "duration_ms": ms, "answer": answer}


def resolve(state: dict, ask, per_run: int, t: str) -> list[dict]:
    """Ask the oldest open propositions, record every check, move the ones the evidence settles."""
    events = []
    open_props = [p for p in state.get("propositions", []) if p["status"] == "open"]
    open_props.sort(key=lambda p: (p["checks"] or [{}])[-1].get("at") or "")  # never-checked first, then oldest check first
    for p in open_props[:per_run]:
        got = ask(p["proposition"])
        check = {"at": t, "routed": got.get("routed"), "miner": got.get("miner"),
                 "receipt": got.get("receipt") or {}, "cost_usd": got.get("cost_usd"),
                 "duration_ms": got.get("duration_ms")}
        if got.get("error"):
            check.update(outcome=None, accepted=False, why=got["error"])
            events.append({"type": "error", "text": f"{p['id']}: {got['error']}"})
        else:
            answer = got.get("answer") or {}
            outcome = answer.get("outcome") if isinstance(answer, dict) else None
            if isinstance(answer, dict) and "outcome" not in answer and isinstance(answer.get("result"), dict):
                outcome = answer["result"].get("outcome")
            status, accepted, why = verdict(answer)
            check.update(outcome=outcome, accepted=accepted, why=why, evidence=evidence_of(answer))
            if status:
                p["status"] = status
                p[f"{status}_at"] = t
                events.append({"type": status, "text": f"{status}: {p['proposition']}"})
            else:
                events.append({"type": "checked", "text": f"still open ({why}): {p['proposition'][:80]}"})
        p.setdefault("checks", []).append(check)
        if len(p["checks"]) > MAX_CHECKS:
            p["checks"] = p["checks"][-MAX_CHECKS:]
    return events


def summarize(state: dict) -> dict:
    props = state.get("propositions", [])
    checks = [c for p in props for c in p.get("checks", [])]
    paid = [c for c in checks if c.get("receipt", {}).get("hash")]
    return {"total": len(props),
            "confirmed": sum(1 for p in props if p["status"] == "confirmed"),
            "refuted": sum(1 for p in props if p["status"] == "refuted"),
            "open": sum(1 for p in props if p["status"] == "open"),
            "checks": len(checks), "receipted_checks": len(paid),
            "spent_usd": round(sum(c.get("cost_usd") or 0 for c in checks if isinstance(c.get("cost_usd"), (int, float))), 4)}


def load_incidents() -> list[dict]:
    wp = OUT / "watch.json"
    if not wp.exists():
        return []
    try:
        return (json.loads(wp.read_text()) or {}).get("incidents", [])
    except json.JSONDecodeError:
        return []


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--seed", action="store_true", help="seed the canon propositions even if state exists")
    ap.add_argument("--direct", action="store_true", help="ask the resolution Miner directly, unpaid, labelled routed:false")
    ap.add_argument("--max", type=int, default=PER_RUN, help="at most this many questions this run")
    a = ap.parse_args()
    OUT.mkdir(parents=True, exist_ok=True)
    rp = OUT / "resolutions.json"
    state = json.loads(rp.read_text()) if rp.exists() else {}
    state.setdefault("propositions", [])
    t = now()
    events = []
    if a.seed or not state["propositions"]:
        events += seed(state, t)
    events += spawn(state, load_incidents(), t)
    ask = ask_direct if a.direct else ask_telegraph
    events += resolve(state, ask, a.max, t)
    state["updated"] = t
    state["rule"] = ("A proposition is confirmed or refuted only on evidence verified verbatim in its source. "
                     "Unresolved is never a no: absence of evidence is not evidence of absence.")
    state["summary"] = summarize(state)
    for e in events:
        print(f"{e['type']:10} {e['text']}")
    if a.dry_run:
        print(f"{state['summary']['open']} open, {state['summary']['confirmed']} confirmed, {len(events)} event(s)")
        return 0
    rp.write_text(json.dumps(state, indent=1, ensure_ascii=False) + "\n")
    print(f"{state['summary']['open']} open, {state['summary']['confirmed']} confirmed, "
          f"{state['summary']['refuted']} refuted, {len(events)} event(s)")  # last line: read by the workflow
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
