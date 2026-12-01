"""The ACP seller's and buyer's decisions, with no network and no CLI: easy to test.

Seller ("Telegraph Intelligence"): for a funded job, buy one Telegraph SECURITY_REVIEW answer
through Anjoman, check it free against OSV and the registry (Dependency.Guard), and deliver only
structured fields: never a miner's free text.

Buyer: before releasing escrow, check the deliverable itself. It must be about the package that was
asked, carry a well-formed Telegraph receipt, and its decision must be one the buyer reproduces from
OSV on its own. Only then COMPLETE (the seller is paid); otherwise REJECT (escrow goes back to the
buyer). A FLAG is delivered honestly and rejected, so a buyer never pays for an answer nobody
could check.
"""
from __future__ import annotations

import json
import re
import time

from verify.core import parse_target, verify
from verify.guard import decide, safe_fields

OFFERING_NAME = "Verified package security check"
PRICE_USD = 0.01
INTENT = "SECURITY_REVIEW_GENERAL"
RECEIPT = re.compile(r"^0x[0-9a-fA-F]{64}$")
REQUIREMENT_SCHEMA = {
    "type": "object", "required": ["target"],
    "properties": {"target": {"type": "string", "maxLength": 256,
                              "description": "one exact package version as a purl, e.g. pkg:npm/minimist@1.2.5"}}}
DELIVERABLE_SCHEMA = {
    "type": "object", "required": ["target", "decision"],
    "properties": {"target": {"type": "string"}, "decision": {"type": "string", "enum": ["PASS", "BLOCK", "FLAG"]},
                   "telegraph": {"type": "object"}, "osv_ids": {"type": "array"}}}


def read_requirement(content) -> tuple[str | None, str]:
    """The purl from a job's requirement message (a JSON string or object). Returns (purl, problem)."""
    try:
        req = json.loads(content) if isinstance(content, str) else content
    except (json.JSONDecodeError, TypeError):
        req = {"target": content} if isinstance(content, str) else None
    target = req.get("target") if isinstance(req, dict) else None
    if not isinstance(target, str) or not target.strip() or len(target) > 256:
        return None, "the requirement needs a 'target': one exact package version as a purl"
    target = target.strip()
    if parse_target(target) is None:
        return None, f"'{target[:80]}' is not an exact package version purl (e.g. pkg:npm/minimist@1.2.5)"
    return target, ""


def build_deliverable(target: str, guard_status: int, g: dict, now: float | None = None) -> dict:
    """The seller's deliverable from Dependency.Guard's result (verify.guard.guard)."""
    ok = guard_status == 200
    return {
        "service": "Telegraph Intelligence (AdversarialEval): verified package security check",
        "target": target,
        "decision": g.get("decision") if ok else "FLAG",
        "reason": g.get("reason") if ok else (g.get("error") or "no Telegraph answer; a person decides"),
        "check": g.get("check") if ok else "no answer",
        "answer": g.get("answer") if ok else None,
        "osv_ids": (g.get("osv_ids") or [])[:20] if ok else [],
        "telegraph": {"intent": INTENT, "receipt": g.get("receipt"), "provider": g.get("provider"),
                      "cost_usd": g.get("cost_usd"), "signal_hash": g.get("signal_hash"),
                      "verify_url": g.get("verify_url")},
        "rule": "verified + no known vulnerability = PASS; verified + vulnerable = BLOCK; anything unconfirmed = FLAG",
        "checked_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(now or time.time())),
    }


def buyer_review(asked: str, deliverable, src) -> tuple[bool, str, dict]:
    """Should the buyer release escrow? Returns (complete, reason, the buyer's own check)."""
    try:
        d = json.loads(deliverable) if isinstance(deliverable, str) else deliverable
    except (json.JSONDecodeError, TypeError):
        return False, "the deliverable is not JSON", {}
    if not isinstance(d, dict):
        return False, "the deliverable is not a JSON object", {}
    if d.get("target") != asked:
        return False, f"delivered for '{str(d.get('target'))[:80]}', but the job asked for '{asked}'", {}
    decision = d.get("decision")
    if decision not in ("PASS", "BLOCK"):
        return False, f"decision {decision!r}: the answer was not verified, so nothing is paid", {}
    receipt = (d.get("telegraph") or {}).get("receipt")
    if not isinstance(receipt, str) or not RECEIPT.match(receipt):
        return False, "no well-formed Telegraph receipt", {}
    a = d.get("answer") or {}
    fields = safe_fields({"verdict": a.get("verdict"), "vulnerability_count": a.get("vulnerability_count"),
                          "issues": a.get("advisory_ids") or []})
    v = verify(asked, {"verdict": fields["verdict"], "vulnerability_count": fields["vulnerability_count"],
                       "issues": fields["advisory_ids"]}, src)
    mine, why = decide(v.label, fields)
    own = {"label": v.label, "decision": mine, "osv_ids": v.osv_ids[:20]}
    if mine != decision:
        return False, f"the buyer's own OSV check says {mine} ({why}), the deliverable says {decision}", own
    return True, f"{decision} reproduced from OSV by the buyer ({v.label})", own
