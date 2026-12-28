#!/usr/bin/env python3
"""Fetch public NVD API 2.0 records for the VULNERABILITY_TRIAGE pair generator.

One 60-day publication window per year (and two in the test year), up to 2,000 records each, no API
key (the public rate limit is respected with a pause between pages). Writes two files in the shape
tools/adapters/vt_pairs.py reads:

  records.json   CVEs NVD itself scored under CVSS v3.1 (the primary score), with the CNA's v3.1
                 score, v2 and v4.0 scores where present
  unscored.json  CVEs NVD has not scored (status Deferred, Awaiting Analysis...) that carry only a
                 CNA v3.1 score: the right answer for them is null

    python tools/adapters/nvd_fetch.py OUTDIR
"""
from __future__ import annotations

import json
import sys
import time
import urllib.request
from pathlib import Path

API = "https://services.nvd.nist.gov/rest/json/cves/2.0"
WINDOWS = [(f"{y}-03-01", f"{y}-04-29") for y in range(2016, 2025)] + [("2025-02-01", "2025-03-31"),
                                                                     ("2025-06-01", "2025-07-30")]
UA = {"user-agent": "AdversarialEval-vt-pairs/1.0 (public NVD API research)"}


def page(start: str, end: str, idx: int) -> dict:
    url = (f"{API}?pubStartDate={start}T00:00:00.000&pubEndDate={end}T23:59:59.999"
           f"&resultsPerPage=2000&startIndex={idx}&noRejected")
    for attempt in range(5):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=120) as r:
                return json.load(r)
        except Exception as e:  # the public API answers 403/503 when busy; wait and retry
            print(f"  retry {attempt + 1} after {e}", file=sys.stderr)
            time.sleep(12 * (attempt + 1))
    raise SystemExit(f"NVD did not answer for {start}..{end} at {idx}")


def shape(v: dict) -> tuple[dict | None, dict | None]:
    c = v["cve"]
    m = c.get("metrics", {})
    desc = next((d["value"] for d in c.get("descriptions", []) if d.get("lang") == "en"), "")
    v31 = m.get("cvssMetricV31", [])
    prim = [x for x in v31 if x.get("type") == "Primary" and x.get("source") == "nvd@nist.gov"]
    cna = [[x.get("source"), x["cvssData"]["baseScore"], x["cvssData"]["vectorString"]]
           for x in v31 if x.get("type") == "Secondary"]
    v2 = [x["cvssData"]["baseScore"] for x in m.get("cvssMetricV2", [])][:1]
    v40 = [x["cvssData"]["baseScore"] for x in m.get("cvssMetricV40", [])][:1]
    base = {"id": c["id"], "desc": desc, "cna": cna, "v2": v2, "v40": v40, "status": c.get("vulnStatus")}
    if prim:
        d = prim[0]["cvssData"]
        return {**base, "nvd": [d["baseScore"], d["vectorString"], d["baseSeverity"]]}, None
    if cna and c.get("vulnStatus") in ("Deferred", "Awaiting Analysis", "Undergoing Analysis", "Received"):
        return None, {**base, "nvd": None}
    return None, None


def main() -> int:
    out = Path(sys.argv[1])
    out.mkdir(parents=True, exist_ok=True)
    scored, unscored = [], []
    for start, end in WINDOWS:
        d = page(start, end, 0)
        n = 0
        for v in d.get("vulnerabilities", []):
            s, u = shape(v)
            if s:
                scored.append(s)
                n += 1
            elif u:
                unscored.append(u)
        print(f"{start}..{end}: {d.get('totalResults')} total, {len(d.get('vulnerabilities', []))} read, {n} NVD-scored",
              file=sys.stderr)
        time.sleep(7)
    (out / "records.json").write_text(json.dumps(scored))
    (out / "unscored.json").write_text(json.dumps(unscored))
    print(f"records {len(scored)}, unscored {len(unscored)}", file=sys.stderr)
    return 0


if __name__ == "__main__":
    sys.exit(main())
