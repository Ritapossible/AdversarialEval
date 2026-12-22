#!/usr/bin/env python3
"""Build the upload row for the STOCK_PRICE_ASX_EQUITY truth source.

    python truth-sources/asx-price/make_item.py [https://adversarialeval.vercel.app]

Checks the deployed API (a listed code must return a price, an unknown code 404, a malformed one
400), then writes truth-sources/asx-price/items.txt: one JSON line,
{"label_kind": "truth_source", "source": "<truth-source.yaml text>"}.
"""
import json
import sys
import urllib.error
import urllib.request
from pathlib import Path

HERE = Path(__file__).resolve().parent


def get(url):
    try:
        with urllib.request.urlopen(url, timeout=30) as r:
            return r.status, json.load(r)
    except urllib.error.HTTPError as e:
        return e.code, None


def main() -> int:
    base = (sys.argv[1] if len(sys.argv) > 1 else "https://adversarialeval.vercel.app").rstrip("/")
    status, body = get(base + "/api/truth_asx?ticker=BHP")
    if status != 200 or not body or not isinstance(body.get("price_aud"), (int, float)):
        raise SystemExit(f"deployed API check failed for BHP: {status} {body}")
    for code, want in (("XYZQ", 404), ("bad%20code", 400)):
        s, _ = get(f"{base}/api/truth_asx?ticker={code}")
        if s != want:
            raise SystemExit(f"{code}: expected {want}, got {s}")
    yaml_text = (HERE / "truth-source.yaml").read_text()
    if f"base_url: {base}\n" not in yaml_text:
        raise SystemExit(f"truth-source.yaml base_url is not {base}")
    if len(yaml_text.encode()) > 32 * 1024:
        raise SystemExit("source over 32 KB (the node refuses it)")
    (HERE / "items.txt").write_text(json.dumps({"label_kind": "truth_source", "source": yaml_text}) + "\n")
    print(f"API OK at {base} (BHP {body['price_aud']} AUD); wrote truth-sources/asx-price/items.txt")
    return 0


if __name__ == "__main__":
    sys.exit(main())
