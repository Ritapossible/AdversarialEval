"""Visual inspection against a written spec and a known-good reference image (use case #27).

The inspector is an NVIDIA vision model. It sees the spec, optionally a reference image of a good unit,
and the unit under test, and says PASS or REJECT with the defect it sees. Code decides the policy:
- a single model;
- consensus of two models: agree, take that verdict; disagree, HOLD the unit for a person.
"""
from __future__ import annotations

from pathlib import Path

from integrations.nim import chat_json

VERDICTS = ("PASS", "REJECT")


def inspect(spec: str, unit: Path, model: str, reference: Path | None = None) -> dict:
    ref = ("The FIRST image is a known-good reference unit. The SECOND image is the unit under test.\n"
           if reference else "The image is the unit under test.\n")
    prompt = ("You are a quality-control inspector on a production line.\n"
              f"Specification for a good unit: {spec}\n{ref}"
              "Reject the unit if it shows any defect the specification rules out; otherwise pass it. "
              "Normal variation in lighting, position and natural colour is not a defect.\n"
              'Reply with JSON only: {"verdict": "PASS|REJECT", "defect": "what you see, or none", "confidence": 0.0-1.0}')
    r = chat_json(prompt, model=model, images=[reference, unit] if reference else [unit], max_tokens=200)
    j = r["json"] or {}
    v = str(j.get("verdict", "")).upper()
    return {"verdict": v if v in VERDICTS else None, "defect": j.get("defect"), "confidence": j.get("confidence"),
            "model": model, "with_reference": bool(reference), "seconds": r["seconds"], "usage": r["usage"],
            "error": r["error"]}


def consensus(a: str | None, b: str | None) -> str:
    if a is None or b is None or a != b:
        return "HOLD"
    return a
