"""Self-test: the gate before any registration.

Cases are JSONL, one per line:

  {"id": "log4shell", "endpoint": "/cvss", "body": {"cve_id": "CVE-2021-44228"},
   "expect": {"cvss_score": 10.0, "severity": "CRITICAL"}, "verified": true,
   "note": "why this case matters", "source": "https://nvd.nist.gov/vuln/detail/CVE-2021-44228"}

- expect   : field -> value. Numbers match within `tolerance` (relative, default 3%, the node's
             CVE_LOOKUP comparator); strings match exactly, case-insensitive.
- verified : the answer's verified flag must equal this (an abstention case sets it false).
- includes : field -> [partial dicts]; each must match some entry of that list field.
- status   : expected HTTP status (default 200).
- tags     : e.g. ["live-tls"]; --skip-tags leaves them out (a run that skips says so).

Every answer is also checked against the intent's published schema. A case passes only when the
values, the verified flag and the schema all agree. The run fails below --min (default 100%):
the cases are ours, so anything short of all of them is a bug to fix before registering.

    python -m providers.kit.selftest <slug> [--url https://host/p/<slug>] [--min 1.0] [--report out.json]
"""
from __future__ import annotations

import argparse
import json
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any

from . import schema
from .http import HttpFetcher

CASES_DIR = Path(__file__).resolve().parents[1] / "cases"


def load_cases(slug: str) -> list[dict]:
    rows = []
    for line in (CASES_DIR / f"{slug}.jsonl").read_text().splitlines():
        if line.strip() and not line.lstrip().startswith("#"):
            rows.append(json.loads(line))
    return rows


def matches(got: Any, want: Any, tol: float) -> bool:
    if want is None:
        return got is None
    if isinstance(want, bool) or isinstance(got, bool):
        return got is want
    if isinstance(want, (int, float)) and isinstance(got, (int, float)):
        return abs(got - want) <= tol * max(abs(want), 1e-9) + 1e-9
    if isinstance(want, str) and isinstance(got, str):
        return got.strip().lower() == want.strip().lower()
    return got == want


def run_case(service, case: dict, fetcher, url: str | None) -> dict:
    ep = service.endpoint(case["endpoint"])
    t0 = time.monotonic()
    if url:
        req = urllib.request.Request(url.rstrip("/") + case["endpoint"], method="POST",
                                     data=json.dumps(case["body"]).encode(),
                                     headers={"Content-Type": "application/json"})
        try:
            with urllib.request.urlopen(req, timeout=60) as r:
                status, ans = r.status, json.loads(r.read())
        except urllib.error.HTTPError as e:
            status, ans = e.code, {}
    else:
        status, ans = service.handle(case["endpoint"], case["body"], fetcher)
    ms = int((time.monotonic() - t0) * 1000)
    problems: list[str] = []
    if status != case.get("status", 200):
        problems.append(f"status {status}, expected {case.get('status', 200)}")
    if status == 200 and ep is not None:
        problems += [f"schema: {p}" for p in schema.check(ep.intent, ans)]
        # A compact answer omits the flag when it is true (see Answer.compact).
        if "verified" in case and ans.get("verified", True) is not case["verified"]:
            problems.append(f"verified={ans.get('verified', True)}, expected {case['verified']}")
        tol = float(case.get("tolerance", 0.03))
        for k, want in (case.get("expect") or {}).items():
            if not matches(ans.get(k), want, tol):
                problems.append(f"{k}={ans.get(k)!r}, expected {want!r}")
        for k, wants in (case.get("includes") or {}).items():  # list fields: each subset must appear
            items = ans.get(k) if isinstance(ans.get(k), list) else []
            for w in wants:
                if not any(isinstance(i, dict) and all(matches(i.get(a), b, tol) for a, b in w.items()) for i in items):
                    problems.append(f"{k} has no entry matching {w!r}")
    return {"id": case["id"], "endpoint": case["endpoint"], "ok": not problems,
            "problems": problems, "ms": ms, "reason": ans.get("reason")}


def run(service, *, url: str | None = None, fetcher=None, skip_tags: tuple[str, ...] = ()) -> dict:
    fetcher = fetcher or HttpFetcher()
    cases = load_cases(service.slug)
    skipped = [c["id"] for c in cases if set(c.get("tags", ())) & set(skip_tags)]
    results = [run_case(service, c, fetcher, url) for c in cases if c["id"] not in skipped]
    passed = sum(r["ok"] for r in results)
    lat = sorted(r["ms"] for r in results)
    return {"service": service.slug, "version": service.version, "target": url or "in-process",
            "ran_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
            "passed": passed, "total": len(results), "skipped": skipped,
            "p50_ms": lat[len(lat) // 2] if lat else None, "max_ms": lat[-1] if lat else None,
            "results": results}


def main(argv: list[str] | None = None) -> int:
    from ..services import REGISTRY
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("slug", choices=sorted(REGISTRY))
    ap.add_argument("--url", help="test a deployed service instead of the in-process one")
    ap.add_argument("--min", type=float, default=1.0, help="pass fraction required (default 1.0)")
    ap.add_argument("--report", help="write the full JSON report here")
    ap.add_argument("--skip-tags", default="", help="comma-separated case tags to skip, e.g. live-tls")
    a = ap.parse_args(argv)
    rep = run(REGISTRY[a.slug], url=a.url, skip_tags=tuple(x for x in a.skip_tags.split(",") if x))
    for r in rep["results"]:
        print(("PASS " if r["ok"] else "FAIL ") + f"{r['id']:<28} {r['ms']:>6} ms  " + "; ".join(r["problems"]))
    if rep["skipped"]:
        print(f"skipped {len(rep['skipped'])} (tags {a.skip_tags}): {', '.join(rep['skipped'])}")
    print(f"{rep['passed']}/{rep['total']} passed, p50 {rep['p50_ms']} ms, max {rep['max_ms']} ms ({rep['target']})")
    if a.report:
        Path(a.report).parent.mkdir(parents=True, exist_ok=True)
        Path(a.report).write_text(json.dumps(rep, indent=2) + "\n")
    return 0 if rep["total"] and rep["passed"] / rep["total"] >= a.min else 1


if __name__ == "__main__":
    sys.exit(main())
