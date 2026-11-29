#!/usr/bin/env python3
"""Run the benchmark cases against the Nemotron Security Reviewer endpoint (bench/RULE-nemotron.md).

    python bench/nemotron_run.py --arm N0 [--url https://adversarialeval.vercel.app/api/miner]

Writes bench/out/nemotron/<arm>/calls.ndjson in the benchmark's record format; refuses to
overwrite an existing arm (each case is called once).
"""
import argparse
import json
import time
import urllib.error
import urllib.request
from pathlib import Path

HERE = Path(__file__).resolve().parent
MODELS = {"N1": "nvidia/nemotron-3.5-bolt-e4b", "N2": "nvidia/nemotron-3-ultra-550b-a55b"}  # amendment 1


def call(url: str, target: str, model: str | None = None) -> tuple[int, dict | None, str | None, int]:
    req = urllib.request.Request(url, json.dumps({"target": target, **({"model": model} if model else {})}).encode(), method="POST",
                                 headers={"Content-Type": "application/json", "User-Agent": "adversarialeval-bench/1.0"})
    t0 = time.time()
    try:
        with urllib.request.urlopen(req, timeout=90) as r:
            return r.status, json.loads(r.read()), None, int((time.time() - t0) * 1000)
    except urllib.error.HTTPError as e:
        body = e.read()[:300].decode(errors="replace")
        return e.code, None, body, int((time.time() - t0) * 1000)
    except (urllib.error.URLError, TimeoutError, OSError) as e:
        return 0, None, str(e)[:200], int((time.time() - t0) * 1000)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--arm", required=True, choices=["N0", "N1", "N2"])
    ap.add_argument("--url", default="https://adversarialeval.vercel.app/api/miner")
    a = ap.parse_args()
    out = HERE / "out" / "nemotron" / a.arm
    if (out / "calls.ndjson").exists():
        raise SystemExit(f"{out}/calls.ndjson exists: each case is called once")
    out.mkdir(parents=True, exist_ok=True)
    cases = json.loads((HERE / "cases-v2.json").read_text())["cases"]
    with open(out / "calls.ndjson", "w") as f:
        for c in cases:
            http, result, err, ms = call(a.url, c["target"], MODELS.get(a.arm))
            rec = {"case": c["id"], "miner_id": f"nemotron-{a.arm}", "miner": f"nemotron-reviewer ({a.arm})", "rank": None,
                   "target": c["target"], "at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), "http": http,
                   "wall_ms": ms, "free": True, "result": result, "error": err}
            f.write(json.dumps(rec) + "\n")
            print(f"{c['id']:40} {http} {(result or {}).get('verdict')} {(result or {}).get('model')} {ms}ms")


if __name__ == "__main__":
    main()
