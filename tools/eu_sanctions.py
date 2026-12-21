"""Refresh providers/data/eu-sanctions.json.gz from the European Commission's consolidated
financial sanctions file (the public FSF export, about 32 MB of XML).

The sanctions-list-screen Miner reads this compact copy instead of the Commission's file, because
that file takes 10-30 s to download and a cold request has a 30 s budget. The copy keeps every
entry, name, alias, programme and IMO number, and records the file's URL, generationDate and
sha256, so any answer can be traced back to the exact Commission file.

    python tools/eu_sanctions.py            # download, write the copy if the file changed
    python tools/eu_sanctions.py FILE.xml   # build from a saved file
Run daily by .github/workflows/eu-sanctions.yml.
"""
from __future__ import annotations

import gzip
import json
import sys
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from providers.services.sanctions import EU_XML, eu_compact  # noqa: E402

OUT = ROOT / "providers" / "data" / "eu-sanctions.json.gz"


def main() -> int:
    if len(sys.argv) > 1:
        raw = Path(sys.argv[1]).read_bytes()
    else:
        req = urllib.request.Request(EU_XML, headers={"User-Agent": "sanctions-list-refresh"})
        with urllib.request.urlopen(req, timeout=180) as r:
            raw = r.read()
    now = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    new = eu_compact(raw, now)
    doc = json.loads(gzip.decompress(new))
    if OUT.exists():
        old = json.loads(gzip.decompress(OUT.read_bytes()))
        if old.get("sha256") == doc["sha256"]:
            print(f"unchanged: generated {doc['generated']}, sha256 {doc['sha256'][:16]}")
            return 0
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_bytes(new)
    print(f"wrote {OUT.relative_to(ROOT)}: {len(doc['entries'])} entries, generated {doc['generated']}, "
          f"sha256 {doc['sha256'][:16]}, {len(new)} bytes")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
