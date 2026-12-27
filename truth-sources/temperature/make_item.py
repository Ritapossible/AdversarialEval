#!/usr/bin/env python3
"""Build the upload row for the WEATHER_CHECK_TEMPERATURE truth source.

    python truth-sources/temperature/make_item.py [https://adversarialeval.vercel.app]

Checks the deployed API (London, Karachi and Tokyo, the intent's question keys, must return a
temperature; an unknown place 404; no location 400), then writes truth-sources/temperature/items.txt: one JSON line,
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
    seen = []
    for city in ("London", "Karachi", "Tokyo"):
        status, body = get(f"{base}/api/truth_temp?location={city}")
        if status != 200 or not body or not isinstance(body.get("temperature_c"), (int, float)):
            raise SystemExit(f"deployed API check failed for {city}: {status} {body}")
        seen.append(f"{city} {body['temperature_c']} C at {body['station']}")
    for q, want in (("location=Xqzzyplace", 404), ("", 400)):
        s, _ = get(f"{base}/api/truth_temp?{q}")
        if s != want:
            raise SystemExit(f"{q or 'no location'}: expected {want}, got {s}")
    yaml_text = (HERE / "truth-source.yaml").read_text()
    if f"base_url: {base}\n" not in yaml_text:
        raise SystemExit(f"truth-source.yaml base_url is not {base}")
    if len(yaml_text.encode()) > 32 * 1024:
        raise SystemExit("source over 32 KB (the node refuses it)")
    (HERE / "items.txt").write_text(json.dumps({"label_kind": "truth_source", "source": yaml_text}) + "\n")
    print(f"API OK at {base} ({'; '.join(seen)}); wrote truth-sources/temperature/items.txt")
    return 0


if __name__ == "__main__":
    sys.exit(main())
