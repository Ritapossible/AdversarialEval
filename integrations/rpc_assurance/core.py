"""Pure logic for RPC assurance: classify provider responses, form a quorum, score providers.

No network here, so every rule is unit-tested. The probe (probe.py) collects raw observations;
this module decides what they mean.

An observation is one provider's answer to one query at one block:
    {"provider", "query", "value" | None, "error_class" | None, "ms"}
A query's truth is the quorum: the value at least QUORUM_MIN providers returned, held by a strict
majority of the providers that answered. Without one, the query has no truth from providers alone.
"""
from __future__ import annotations

import re
from collections import Counter

QUORUM_MIN = 3

ERROR_CLASSES = (
    ("method_unsupported", re.compile(r"not whitelisted|method not (found|supported|allowed)|-32601", re.I)),
    ("missing_data", re.compile(r"null result|not found\)", re.I)),
    ("rate_limited", re.compile(r"rate.?limit|too many requests|usage limit|429|-32005|-32029|-32001", re.I)),
    ("archive_unavailable", re.compile(r"archive|changeset|missing trie node|pruned|state.*not available|header not found", re.I)),
    ("needs_key", re.compile(r"api.?key|personal token|unauthori[sz]ed|401|403", re.I)),
    ("timeout", re.compile(r"timed? ?out|timeout", re.I)),
    ("server_error", re.compile(r"internal error|-32603|5\d\d|bad gateway|service unavailable", re.I)),
)


def classify_error(text: str) -> str:
    for name, pattern in ERROR_CLASSES:
        if pattern.search(text or ""):
            return name
    return "other"


def quorum(values: list) -> tuple[object | None, int, int]:
    """(agreed value or None, providers agreeing, providers that answered)."""
    answered = [v for v in values if v is not None]
    if not answered:
        return None, 0, 0
    value, n = Counter(answered).most_common(1)[0]
    if n >= QUORUM_MIN and n * 2 > len(answered):
        return value, n, len(answered)
    return None, n, len(answered)


def judge(observations: list[dict]) -> dict:
    """Group observations by query, form each quorum, and label every observation:
    correct | divergent | error:<class> | unjudged (an answer where there is no quorum)."""
    by_query: dict[str, list[dict]] = {}
    for o in observations:
        by_query.setdefault(o["query"], []).append(o)
    truth = {}
    for q, obs in by_query.items():
        value, agree, answered = quorum([o["value"] for o in obs])
        truth[q] = {"value": value, "agree": agree, "answered": answered, "asked": len(obs)}
        for o in obs:
            if o["value"] is None:
                o["label"] = f"error:{o.get('error_class') or 'other'}"
            elif value is None:
                o["label"] = "unjudged"
            else:
                o["label"] = "correct" if o["value"] == value else "divergent"
    return truth


def head_lags(heads: dict[str, int | None]) -> dict[str, int | None]:
    """Blocks behind the highest head any provider reported in the same round."""
    best = max((h for h in heads.values() if h is not None), default=None)
    return {p: (None if h is None or best is None else best - h) for p, h in heads.items()}


def percentile(xs: list[float], p: float) -> float | None:
    if not xs:
        return None
    xs = sorted(xs)
    k = min(len(xs) - 1, max(0, round(p / 100 * (len(xs) - 1))))
    return xs[k]


def scorecard(observations: list[dict], lags: list[dict]) -> dict:
    """Per provider: availability, correctness, divergences, errors by class, latency, freshness."""
    out = {}
    for o in observations:
        s = out.setdefault(o["provider"], {"asked": 0, "answered": 0, "correct": 0, "divergent": 0, "unjudged": 0,
                                           "errors": Counter(), "ms": [], "divergences": []})
        s["asked"] += 1
        if o["value"] is not None:
            s["answered"] += 1
            s["ms"].append(o["ms"])
        lab = o.get("label", "")
        if lab == "correct":
            s["correct"] += 1
        elif lab == "divergent":
            s["divergent"] += 1
            s["divergences"].append({"query": o["query"], "value": o["value"]})
        elif lab == "unjudged":
            s["unjudged"] += 1
        elif lab.startswith("error:"):
            s["errors"][lab[6:]] += 1
    for p, s in out.items():
        lag = [r[p] for r in lags if r.get(p) is not None]
        s.update(availability=round(s["answered"] / s["asked"], 3) if s["asked"] else None,
                 correct_of_judged=(round(s["correct"] / (s["correct"] + s["divergent"]), 3)
                                    if s["correct"] + s["divergent"] else None),
                 p50_ms=percentile(s["ms"], 50), p95_ms=percentile(s["ms"], 95),
                 max_head_lag=max(lag) if lag else None, errors=dict(s["errors"]))
        del s["ms"]
    return out


def telegraph_matches(value, tg_gwei: float | None) -> bool:
    """A provider balance (exact wei, as a decimal string) against Telegraph's gwei answer (6 decimals)."""
    if tg_gwei is None or value is None:
        return False
    try:
        wei = int(value)
    except (TypeError, ValueError):
        return False
    return abs(tg_gwei * 1e9 - wei) <= max(1000, wei * 1e-12)


def strategies(truth: dict, observations: list[dict], telegraph: dict, defaults: tuple[str, ...]) -> dict:
    """How many queries an application gets a confirmed value for, under different ways of reading:
    one default provider; a provider quorum; the quorum with Telegraph as one more independent
    attester. Telegraph never overrules a quorum and is never trusted alone: it counts only where
    Telegraph plus the providers agreeing with it reach QUORUM_MIN and a strict majority."""
    queries = sorted(truth)
    by = {(o["provider"], o["query"]): o for o in observations}
    res = {}
    for d in defaults:
        res[f"single provider: {d}"] = sum(1 for q in queries if by.get((d, q), {}).get("label") == "correct")
    res["provider quorum"] = sum(1 for q in queries if truth[q]["value"] is not None)
    with_tg = 0
    for q in queries:
        if truth[q]["value"] is not None:
            with_tg += 1
            continue
        t = (telegraph.get(q) or {}).get("gwei")
        answers = [o["value"] for o in observations if o["query"] == q and o["value"] is not None]
        agree = sum(1 for v in answers if telegraph_matches(v, t))
        if agree and agree + 1 >= QUORUM_MIN and (agree + 1) * 2 > len(answers) + 1:
            with_tg += 1
    res["quorum + Telegraph attester"] = with_tg
    res["queries"] = len(queries)
    return res
