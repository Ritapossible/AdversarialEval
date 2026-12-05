"""Site connectivity history from RIPE Atlas connection events (use cases #42 and #43).

RIPE Atlas built-in measurement 7000 records every time a probe loses or regains its connection to the
RIPE Atlas infrastructure (`disconnect` / `connect`), with the network (ASN) it connects from. That is the
real outage history of each site: power cuts, line failures and ISP faults all appear as disconnects.

    https://atlas.ripe.net/api/v2/measurements/7000/results/?probe_ids=<ids>&start=<unix>&stop=<unix>

Events are cached per month as gzip JSON, so the build is reproducible offline.
"""
from __future__ import annotations

import calendar
import gzip
import json
import time
import urllib.request
from collections import defaultdict
from pathlib import Path

API = "https://atlas.ripe.net/api/v2/measurements/7000/results/?probe_ids={ids}&start={a}&stop={b}&format=json&fields=timestamp,prb_id,event,asn"


def _get(url: str):
    err = None
    for t in range(5):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "netintel/1.0"})
            with urllib.request.urlopen(req, timeout=300) as r:
                return json.loads(r.read())
        except Exception as e:  # noqa: BLE001  (network errors are retried, then raised)
            err = e
            time.sleep(5 * (t + 1))
    raise RuntimeError(f"{url[:120]}: {err}")


def month_bounds(y: int, m: int) -> tuple[int, int]:
    return calendar.timegm((y, m, 1, 0, 0, 0)), calendar.timegm((y + (m == 12), m % 12 + 1, 1, 0, 0, 0))


def fetch_month(ids: list[int], y: int, m: int, cache: Path) -> list[list]:
    fn = cache / f"msm7000-{y}-{m:02d}-{len(ids)}p.json.gz"
    if fn.exists():
        return json.loads(gzip.decompress(fn.read_bytes()))
    a, b = month_bounds(y, m)
    rows = []
    for i in range(0, len(ids), 200):
        d = _get(API.format(ids=",".join(map(str, ids[i:i + 200])), a=a, b=b))
        rows += [[r["timestamp"], r["prb_id"], r["event"], r.get("asn")] for r in d]
    rows.sort()
    cache.mkdir(parents=True, exist_ok=True)
    fn.write_bytes(gzip.compress(json.dumps(rows, separators=(",", ":")).encode(), mtime=0))
    return rows


def outages(events: list[list], start: int, stop: int, ids: set) -> dict[int, list[tuple[int, int]]]:
    """Disconnected intervals per probe, clipped to [start, stop): a disconnect followed by the next connect.
    A probe disconnected at `stop` is counted down until `stop`."""
    by = defaultdict(list)
    for ts, p, ev, _ in events:
        if p in ids:
            by[p].append((ts, ev))
    out = defaultdict(list)
    for p, evs in by.items():
        evs.sort()
        down = None
        for ts, ev in evs:
            if ev == "disconnect" and down is None:
                down = ts
            elif ev == "connect" and down is not None:
                a, b = max(down, start), min(ts, stop)
                if b > a:
                    out[p].append((a, b))
                down = None
        if down is not None and down < stop:
            out[p].append((max(down, start), stop))
    return out


def connected_at(events: list[list], t: int) -> dict[int, bool]:
    """Whether each probe's last event before t was a connect."""
    last = {}
    for ts, p, ev, _ in events:
        if ts < t:
            last[p] = ev
    return {p: ev == "connect" for p, ev in last.items()}


def asn_of(events: list[list]) -> dict[int, int]:
    a = {}
    for _, p, ev, asn in events:
        if ev == "disconnect" and asn:
            a[p] = asn
    return a
