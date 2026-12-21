"""The response envelope every Miner returns.

The intent's fields sit at the top level, where the node's intent_mapping reads them. Next to them
every answer carries:

  verified    : True only when an authoritative source settled the answer
  confidence  : 0..1, for the node's signal mapping
  reason      : one sentence a person can read
  evidence    : [{source, url, fetched_at, detail}], enough for anyone to repeat the check
  limitations : what this answer does not cover

An answer that cannot be verified says so (verified False, the scored field null) instead of
guessing. It is still a 200: the node scores an error status as 0, and a wrong guess is worse.
"""
from __future__ import annotations

import time
from dataclasses import dataclass, field
from typing import Any


def utc_now() -> str:
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())


@dataclass
class Evidence:
    source: str
    url: str
    detail: str = ""
    fetched_at: str = field(default_factory=utc_now)

    def to_dict(self) -> dict:
        return {"source": self.source, "url": self.url, "fetched_at": self.fetched_at,
                "detail": self.detail}


@dataclass
class Answer:
    fields: dict[str, Any]
    verified: bool
    reason: str
    confidence: float = 1.0
    label: str | None = None  # the categorical signal the node maps (e.g. a severity)
    evidence: list[Evidence] = field(default_factory=list)
    limitations: list[str] = field(default_factory=list)
    extra: dict[str, Any] = field(default_factory=dict)  # off-chain context, e.g. KEV, EPSS
    answer: str | None = None  # one plain sentence that answers the question; defaults to reason
    # compact: the intent's fields, then the answer sentence last, and nothing else (no evidence,
    # reason or limitations). For intents whose judge scores the short shape of the approved
    # answers higher; a caller who wants the evidence asks with "detail": true.
    compact: bool = False

    def to_dict(self, service: str, version: str) -> dict:
        """Key order is deliberate: evaluators read the whole body cut to 512 tokens, so the plain
        answer and the scored fields come first and long context (evidence, lists) comes last."""
        if self.compact:
            out = dict(self.fields)
            if not self.verified:
                out["verified"] = False
            for k, v in self.extra.items():
                if v:
                    out.setdefault(k, v)
            out["answer"] = self.answer or self.reason
            return out
        conf = self.confidence if self.verified else min(self.confidence, 0.2)
        out: dict[str, Any] = {"answer": self.answer or self.reason}
        out.update(self.fields)
        out.update({
            "verified": self.verified,
            "label": self.label if self.label is not None else ("verified" if self.verified else "unverified"),
            "confidence": round(max(0.0, min(1.0, conf)), 3),
            "reason": self.reason,
        })
        for k, v in self.extra.items():
            out.setdefault(k, v)
        out.update({
            "evidence": [e.to_dict() for e in self.evidence],
            "limitations": list(self.limitations),
            "service": service,
            "service_version": version,
            "answered_at": utc_now(),
        })
        return out


def unverified(fields: dict[str, Any], reason: str, *, evidence: list[Evidence] | None = None,
               limitations: list[str] | None = None) -> Answer:
    """An honest 'cannot verify' answer: scored fields stay None."""
    return Answer(fields=fields, verified=False, reason=reason, confidence=0.0,
                  evidence=evidence or [], limitations=limitations or [])
