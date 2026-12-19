"""Read request parameters tolerantly.

The node builds requests from the YAML, so a well-formed call is {"cve_id": "CVE-2024-3094"}. Real
callers also send the value nested ("params", "input", "inputs", "data"), under another common name,
or inside a sentence ("What is the CVSS score of cve-2024-3094?"). Each extractor finds the value
wherever it is and normalises it, or returns None. It never invents one.
"""
from __future__ import annotations

import ipaddress
import json
import re
from typing import Any, Callable

NESTED = ("params", "input", "inputs", "data", "arguments", "args", "query_params")
TEXT_KEYS = ("question", "query", "q", "prompt", "text", "target", "input", "message", "request")

CVE_RE = re.compile(r"\bCVE-(\d{4})-(\d{4,7})\b", re.I)
SHA256_RE = re.compile(r"\b[a-f0-9]{64}\b", re.I)
MD5_RE = re.compile(r"\b[a-f0-9]{32}\b", re.I)
SHA1_RE = re.compile(r"\b[a-f0-9]{40}\b", re.I)
URL_RE = re.compile(r"\b(?:https?://)[^\s<>\"']+", re.I)
# A hostname: labels of letters, digits and hyphens, a dot, and a letter TLD of 2+ characters.
HOST_RE = re.compile(r"\b((?:[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.)+[a-z]{2,63})\b\.?", re.I)
IPV4_RE = re.compile(r"\b(?:\d{1,3}\.){3}\d{1,3}\b")


def parse_body(raw: bytes | str | dict | None) -> dict[str, Any]:
    """JSON object from the request body; a bare string becomes {"text": ...}."""
    if raw is None:
        return {}
    if isinstance(raw, dict):
        return raw
    if isinstance(raw, bytes):
        raw = raw.decode("utf-8", "replace")
    raw = raw.strip()
    if not raw:
        return {}
    try:
        obj = json.loads(raw)
    except json.JSONDecodeError:
        return {"text": raw}
    if isinstance(obj, dict):
        return obj
    if isinstance(obj, str):
        return {"text": obj}
    return {}


def flatten(body: dict[str, Any]) -> dict[str, Any]:
    """Top-level keys plus one level of the usual wrappers; top level wins."""
    out: dict[str, Any] = {}
    for k in NESTED:
        v = body.get(k)
        if isinstance(v, str):
            v = parse_body(v)
        if isinstance(v, dict):
            for kk, vv in v.items():
                out.setdefault(kk.lower(), vv)
    for k, v in body.items():
        out[k.lower()] = v
    return out


def candidates(body: dict[str, Any], names: tuple[str, ...]) -> list[str]:
    """String values to search: the named fields first, then any free text."""
    flat = flatten(body)
    seen: list[str] = []
    for k in names + TEXT_KEYS:
        v = flat.get(k)
        if isinstance(v, (int, float)) and not isinstance(v, bool):
            v = str(v)
        if isinstance(v, str) and v.strip() and v.strip() not in seen:
            seen.append(v.strip())
    for v in _strings(body):  # last resort: the value may sit under any key, e.g. {"key": "..."}
        if v not in seen:
            seen.append(v)
    return seen


def _strings(obj: Any, depth: int = 0) -> list[str]:
    """Every non-empty string value in the body, depth-first, at most four levels down."""
    if depth > 4:
        return []
    if isinstance(obj, str):
        return [obj.strip()] if obj.strip() else []
    if isinstance(obj, dict):
        return [s for v in obj.values() for s in _strings(v, depth + 1)]
    if isinstance(obj, list):
        return [s for v in obj[:50] for s in _strings(v, depth + 1)]
    return []


def _first(body: dict, names: tuple[str, ...], fn: Callable[[str], str | None]) -> str | None:
    for text in candidates(body, names):
        got = fn(text)
        if got:
            return got
    return None


def cve_id(body: dict, names: tuple[str, ...] = ("cve_id", "cve", "id", "vulnerability")) -> str | None:
    def find(t: str) -> str | None:
        m = CVE_RE.search(t)
        return f"CVE-{m.group(1)}-{m.group(2)}" if m else None
    return _first(body, names, find)


def file_hash(body: dict, names: tuple[str, ...] = ("indicator", "hash", "sha256", "file_hash")) -> str | None:
    def find(t: str) -> str | None:
        for rx in (SHA256_RE, SHA1_RE, MD5_RE):
            m = rx.search(t)
            if m:
                return m.group(0).lower()
        return None
    return _first(body, names, find)


def url(body: dict, names: tuple[str, ...] = ("url", "link", "uri")) -> str | None:
    def find(t: str) -> str | None:
        m = URL_RE.search(t)
        if m:
            return m.group(0).rstrip(".,;)]}")
        h = hostname(t)
        if h and t.strip().lower().startswith(h):  # a bare "example.com/path" value
            return "http://" + t.strip().split()[0].rstrip(".,;)]}")
        return None
    return _first(body, names, find)


def hostname(text: str) -> str | None:
    t = text.strip()
    m = URL_RE.search(t)
    if m:
        t = m.group(0)
    t = re.sub(r"^[a-z][a-z0-9+.-]*://", "", t, flags=re.I)
    t = re.split(r"[/?#\s]", t, maxsplit=1)[0]
    t = t.rsplit("@", 1)[-1]
    t = re.sub(r":\d+$", "", t).strip(".").lower()
    if HOST_RE.fullmatch(t) or HOST_RE.fullmatch(t + "."):
        return t.encode("idna").decode() if not t.isascii() else t
    m = HOST_RE.search(text)
    return m.group(1).lower() if m else None


def host(body: dict, names: tuple[str, ...] = ("host", "hostname", "domain", "name", "url")) -> str | None:
    return _first(body, names, hostname)


def ip(body: dict, names: tuple[str, ...] = ("ip", "indicator", "address")) -> str | None:
    def find(t: str) -> str | None:
        for tok in re.split(r"[\s,;]+", t):
            try:
                return str(ipaddress.ip_address(tok.strip("[]()")))
            except ValueError:
                continue
        return None
    return _first(body, names, find)


def choice(body: dict, names: tuple[str, ...], allowed: tuple[str, ...]) -> str | None:
    """An enum value (case-insensitive) from the named fields, then as a whole word in free text."""
    allowed_u = {a.upper(): a for a in allowed}
    flat = flatten(body)
    for k in names:
        v = flat.get(k)
        if isinstance(v, str) and v.strip().upper() in allowed_u:
            return allowed_u[v.strip().upper()]
    for text in candidates(body, ()):
        for word in re.findall(r"[A-Za-z]+", text):
            if word.upper() in allowed_u and len(word) > 1:
                return allowed_u[word.upper()]
    return None
