"""Refresh providers/data/spamhaus-drop.json from the Spamhaus DROP lists (IPv4 and IPv6).

Spamhaus asks that DROP be downloaded at most once a day and that "the date and copy text should
remain with the file". A serverless Miner downloads on every cold start, so threat-feed-check reads
this copy instead. The copy holds both files exactly as served (their metadata lines carry the
timestamp, copyright and terms URL), plus when and from where they were read, and their sha256.

    python tools/spamhaus_drop.py      # download; rewrite the copy only if a file changed
Run daily by .github/workflows/spamhaus-drop.yml.
"""
from __future__ import annotations

import hashlib
import json
import sys
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "providers" / "data" / "spamhaus-drop.json"
FILES = {"drop_v4.json": "https://www.spamhaus.org/drop/drop_v4.json",
         "drop_v6.json": "https://www.spamhaus.org/drop/drop_v6.json"}
UA = "adversarialeval-providers/0.1 (+https://github.com/Ritapossible/AdversarialEval)"


def fetch(url: str) -> str:
    with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": UA}), timeout=60) as r:
        return r.read().decode("utf-8")


def check(name: str, text: str) -> None:
    rows = [json.loads(line) for line in text.splitlines() if line.strip()]
    meta = [r for r in rows if r.get("type") == "metadata"]
    nets = [r for r in rows if "cidr" in r]
    if not meta or not nets or meta[-1].get("records") != len(nets):
        raise SystemExit(f"{name}: unexpected content ({len(nets)} networks, metadata {meta[-1:]})")


def main() -> int:
    files = {name: fetch(url) for name, url in FILES.items()}
    for name, text in files.items():
        check(name, text)
    old = json.loads(OUT.read_text()) if OUT.exists() else {}
    if old.get("files") == files:
        print("Spamhaus DROP unchanged")
        return 0
    doc = {
        "about": "Copy of the Spamhaus DROP lists, kept verbatim with their copyright and terms lines. "
                 "Credit: The Spamhaus Project, https://www.spamhaus.org/drop/terms/",
        "read_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "sources": FILES,
        "sha256": {name: hashlib.sha256(text.encode()).hexdigest() for name, text in files.items()},
        "files": files,
    }
    OUT.write_text(json.dumps(doc, indent=1) + "\n")
    print(f"wrote {OUT.relative_to(ROOT)}: " + ", ".join(f"{n} {len(t.splitlines()) - 1} networks" for n, t in files.items()))
    return 0


if __name__ == "__main__":
    sys.exit(main())
