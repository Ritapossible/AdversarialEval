#!/usr/bin/env python3
"""Add a reference answer (`truth`) to each preference pair, for the reference-aware MiniCheck kit.

The reference is built only from the chosen answer, by one fixed rule, with no model and no
hand edits: the verdict, the issue count, and the advisory and CWE ids the chosen answer cites.
    python3 tools/add_reference.py IN.jsonl OUT.jsonl
"""
import json, re, sys

VERDICT = re.compile(r"\b(Needs changes|Insecure|Secure)\b", re.I)
COUNT = re.compile(r"(?:vulnerability_count\"?\s*[:=]\s*|COUNT=|\b(?:Secure|Insecure|Needs changes),\s*)(\d+)", re.I)
IDS = re.compile(r"\b(GHSA(?:-[23456789cfghjmpqrvwx]{4}){3}|CVE-\d{4}-\d{4,7}|PYSEC-\d{4}-\d+|CWE-\d+)\b", re.I)
CANON = {"secure": "Secure", "insecure": "Insecure", "needs changes": "Needs changes"}


def reference(chosen: str) -> str:
    v = VERDICT.search(chosen)
    if not v:
        raise ValueError("no verdict in chosen answer: " + chosen[:80])
    parts = [f"Correct verdict: {CANON[v.group(1).lower()]}."]
    c = COUNT.search(chosen)
    if c:
        parts.append(f"Issue count: {c.group(1)}.")
    ids = []
    for m in IDS.finditer(chosen):
        i = m.group(1).upper() if not m.group(1).upper().startswith("GHSA") else "GHSA" + m.group(1)[4:].lower()
        if i not in ids:
            ids.append(i)
    parts.append("Cited: " + ", ".join(ids) + "." if ids else "Cited: none.")
    return " ".join(parts)


def main(src: str, dst: str) -> None:
    n = 0
    with open(src, encoding="utf-8") as fi, open(dst, "w", encoding="utf-8") as fo:
        for line in fi:
            row = json.loads(line)
            row["truth"] = reference(row["chosen"])
            fo.write(json.dumps(row, ensure_ascii=False) + "\n")
            n += 1
    print(f"{dst}: {n} rows")


if __name__ == "__main__":
    main(*sys.argv[1:3])
