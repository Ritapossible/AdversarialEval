"""The node's published intent schemas, and checks of an answer against them.

Snapshots live in providers/schemas/<INTENT>.json, fetched from
GET {node}/engine/v1/intents/{INTENT} by tools/fetch_intent_schemas.py. A snapshot makes the build
reproducible; `--check` in CI fails when the live schema has moved, so drift is caught early.

providers/schemas/proposed/<INTENT>.json holds intents we propose that the node does not publish yet,
in the same request/response shape. The drift check reads only the top folder, so they are not
compared with the node.
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any

SCHEMA_DIR = Path(__file__).resolve().parents[1] / "schemas"


def load(intent: str) -> dict:
    path = SCHEMA_DIR / f"{intent}.json"
    if not path.exists():
        path = SCHEMA_DIR / "proposed" / f"{intent}.json"
    return json.loads(path.read_text())


def request_params(intent: str) -> list[dict]:
    return (load(intent).get("request") or {}).get("params") or []


def response_fields(intent: str) -> list[dict]:
    return (load(intent).get("response") or {}).get("fields") or []


def scored_fields(intent: str) -> list[str]:
    return [f["name"] for f in response_fields(intent) if f.get("scored")]


def check(intent: str, answer: dict[str, Any]) -> list[str]:
    """Problems with an answer, by the intent's published schema. Empty list = conforms.

    A scored field may be None only when the answer says verified False: an honest abstention.
    """
    problems: list[str] = []
    for f in response_fields(intent):
        name, typ = f["name"], f.get("type")
        if name not in answer:
            if f.get("scored"):
                problems.append(f"missing scored field {name}")
            continue
        v = answer[name]
        if v is None:
            if f.get("scored") and answer.get("verified", False):
                problems.append(f"{name} is null on a verified answer")
            continue
        if typ == "number":
            if isinstance(v, bool) or not isinstance(v, (int, float)):
                problems.append(f"{name} should be a number, got {type(v).__name__}")
                continue
            lo, hi = (f.get("range") or [None, None])[:2]
            if lo is not None and v < lo or hi is not None and v > hi:
                problems.append(f"{name}={v} outside {f.get('range')}")
        elif typ == "bool" and not isinstance(v, bool):
            problems.append(f"{name} should be a bool, got {type(v).__name__}")
        elif typ == "enum" and v not in (f.get("allowed") or []):
            problems.append(f"{name}={v!r} not in {f.get('allowed')}")
        elif typ in ("string", "date") and not isinstance(v, str):
            problems.append(f"{name} should be a string")
        elif typ == "list" and not isinstance(v, list):
            problems.append(f"{name} should be a list")
    return problems
