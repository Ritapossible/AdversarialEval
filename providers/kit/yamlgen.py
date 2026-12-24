"""Generate a Service's registration YAML (Telegraph Miner Standard v1, V2 node rules).

The YAML is built from the same Service object the code runs, so endpoints, params, intents and
the intent_mapping cannot disagree with the implementation. Output is deterministic (stable key
order, JSON-quoted strings), so its SHA-256, the hash registerMiner records, only changes when the
content does.

    python -m providers.kit.yamlgen <slug> --base-url https://adversarialeval.vercel.app [--out miner/x.yaml]
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path
from typing import Any

REPO = "https://github.com/Ritapossible/AdversarialEval"


def _scalar(v: Any) -> str:
    if v is None:
        return "null"
    if isinstance(v, bool):
        return "true" if v else "false"
    if isinstance(v, (int, float)):
        return json.dumps(v)
    return json.dumps(str(v), ensure_ascii=False)  # a JSON string is a valid YAML string


def dump(obj: Any, indent: int = 0) -> str:
    pad = "  " * indent
    lines: list[str] = []
    if isinstance(obj, dict):
        for k, v in obj.items():
            if isinstance(v, (dict, list)) and v:
                lines.append(f"{pad}{k}:")
                lines.append(dump(v, indent + 1))
            else:
                lines.append(f"{pad}{k}: {_scalar(v) if not isinstance(v, (dict, list)) else ('{}' if isinstance(v, dict) else '[]')}")
    elif isinstance(obj, list):
        for v in obj:
            if isinstance(v, (dict, list)) and v:
                inner = dump(v, indent + 1).splitlines()
                lines.append(f"{pad}- {inner[0].lstrip()}")
                lines.extend(inner[1:])
            else:
                lines.append(f"{pad}- {_scalar(v)}")
    return "\n".join(lines)


def build(service, base_url: str) -> dict:
    base_url = base_url.rstrip("/")
    endpoints, intent_mapping, props = [], {}, {}
    # A field is required at the top level only if every endpoint requires it; otherwise each
    # endpoint's own params say what it needs (a DNS lookup does not need a TLS host).
    per_ep = [{p.name for p in e.params if p.required} for e in service.registered()]
    common = set.intersection(*per_ep) if per_ep else set()
    required: list[str] = []
    for e in service.registered():
        endpoints.append({
            "path": e.path,
            "external_path": f"/p/{service.slug}{e.path}",
            "method": "POST",
            "content_type": "application/json",
            "description": e.description,
            "intents": [e.intent],
            "params": {"body": {
                "required": [{"name": p.name, "type": p.type, "intents": [e.intent],
                              "description": p.description} for p in e.params if p.required],
                **({"optional": [{"name": p.name, "type": p.type, "intents": [e.intent],
                                  "description": p.description} for p in e.params if not p.required]}
                   if any(not p.required for p in e.params) else {}),
            }},
        })
        for p in e.params:
            props.setdefault(p.name, {"type": p.type, "minLength": 1, "maxLength": p.max_length})
            if p.required and p.name in common and p.name not in required:
                required.append(p.name)
        out = {}
        for field, path in e.output.items():
            out[field] = {"path": path, **({"unit": e.units[field]} if field in e.units else {})}
        intent_mapping[e.intent] = {
            "endpoint": e.path,
            "input": {p.name: {"from": p.name} for p in e.params},
            "output": out,
        }
    sources = "; ".join(f"{s.name} ({s.licence})" for s in service.sources)
    return {
        "version": "1",
        "kind": "miner",
        "slug": service.slug,
        "protocol": "generic",
        "name": service.name,
        "description": f"{service.description} Sources: {sources}. Every answer carries verified, "
                       "evidence (source URL and fetch time) and limitations; when a source cannot "
                       "settle the question the scored field is null and verified is false, never a guess.",
        "base_url": base_url,
        "rate_limit_per_sec": 2,
        "cache_ttl_sec": service.cache_ttl_sec,
        "circuit_threshold": 5,
        "circuit_cooldown_seconds": 60,
        "docs": {"repository": REPO},
        "limitations": [{"code": "MAX_BODY_SIZE", "message": "JSON body at most 65536 bytes",
                         "property": "size_bytes", "value_bytes": 65536, "operator": "lte"}],
        "errors": {"message_path": "error"},
        "endpoints": endpoints,
        "input_schema": {"type": "object", **({"required": required} if required else {}), "properties": props},
        **({"output_schema": service.output_schema} if service.output_schema else {}),
        "intent_mapping": intent_mapping,
        "semantics": {
            "supported_intents": [e.intent for e in service.registered()],
            "signal_mapping": {"label_field": service.label_field, "confidence_field": "confidence",
                               "reason_field": "reason"},
        },
    }


def render(service, base_url: str) -> str:
    return dump(build(service, base_url)) + "\n"


def sha256_hex(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def main(argv: list[str] | None = None) -> int:
    from ..services import REGISTRY
    ap = argparse.ArgumentParser()
    ap.add_argument("slug", choices=sorted(REGISTRY))
    ap.add_argument("--base-url", default="https://adversarialeval.vercel.app")
    ap.add_argument("--out")
    a = ap.parse_args(argv)
    text = render(REGISTRY[a.slug], a.base_url)
    if a.out:
        Path(a.out).write_text(text)
        print(f"wrote {a.out}  sha256 0x{sha256_hex(text)}")
    else:
        sys.stdout.write(text)
    return 0


if __name__ == "__main__":
    sys.exit(main())
