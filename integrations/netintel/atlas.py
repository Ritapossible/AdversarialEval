"""Real reachability telemetry from RIPE Atlas, in Statseeker's shape.

RIPE Atlas is a public network of measurement probes in homes, offices and data centres. Every probe
pings the DNS root servers every 4 minutes (built-in measurement 1001), and the results are public:

    https://atlas.ripe.net/api/v2/measurements/1001/results/?probe_ids=<id>&start=<unix>&stop=<unix>

Here each probe stands in for one site's edge router: when the probe can't reach the internet, neither
could a store or pharmacy on that line. The results become 5-minute Statseeker values
(cdt_device ping_rtt and ping_lost_percent), with these rules:

- a 5-minute interval with results: loss = 1 - received / sent over those results, RTT = their mean;
- no result in the interval or the 5 minutes before it: the site was unreachable, 100% loss;
- no result from any reference probe either: RIPE Atlas itself had no data (it had a platform gap of
  about 24 hours from 13 Oct 2024 23:58 UTC). The value is None, "not measured", never an outage.

Raw results are cached under observed_raw/ (gzip) so a run is reproducible offline.
"""
from __future__ import annotations

import gzip
import json
import ssl
import urllib.request
from pathlib import Path

MSM = 1001
INTERVAL_S = 300
RAW = Path(__file__).resolve().parent / "observed_raw"
API = "https://atlas.ripe.net/api/v2/measurements/{msm}/results/?probe_ids={probe}&start={start}&stop={stop}&format=json"


def fetch(probe: int, start: int, stop: int, raw_dir: Path = RAW, offline: bool = False) -> list[list]:
    """[timestamp, sent, rcvd, avg_ms] for one probe, cached as gzip JSON."""
    fn = Path(raw_dir) / f"msm{MSM}-p{probe}-{start}-{stop}.json.gz"
    if fn.exists():
        return json.loads(gzip.decompress(fn.read_bytes()))
    if offline:
        raise FileNotFoundError(fn)
    url = API.format(msm=MSM, probe=probe, start=start, stop=stop) + "&fields=timestamp,sent,rcvd,avg"
    req = urllib.request.Request(url, headers={"User-Agent": "netintel/1.0"})
    with urllib.request.urlopen(req, timeout=300, context=ssl.create_default_context()) as r:
        data = json.loads(r.read())
    rows = sorted([x["timestamp"], x.get("sent"), x.get("rcvd"), x.get("avg")] for x in data)
    fn.parent.mkdir(parents=True, exist_ok=True)
    fn.write_bytes(gzip.compress(json.dumps(rows, separators=(",", ":")).encode(), mtime=0))
    return rows


def _buckets(rows: list[list], start: int, n: int) -> list[list]:
    out = [[] for _ in range(n)]
    for r in rows:
        i = (r[0] - start) // INTERVAL_S
        if 0 <= i < n:
            out[i].append(r)
    return out


def platform_gaps(reference: list[list[list]], start: int, n: int) -> set[int]:
    """Intervals where no reference probe reported anything (neither in the interval nor the one before)."""
    seen = [False] * n
    for rows in reference:
        b = _buckets(rows, start, n)
        for i in range(n):
            seen[i] = seen[i] or bool(b[i]) or (i > 0 and bool(b[i - 1]))
    return {i for i in range(n) if not seen[i]}


def samples(rows: list[list], start: int, n: int) -> list[int]:
    """How many probe results fall in each 5-minute interval (1 or 2 normally), so a reader can see how
    much evidence a value rests on."""
    return [len(x) for x in _buckets(rows, start, n)]


def series(rows: list[list], start: int, n: int, gaps: set[int] = frozenset()) -> tuple[list, list]:
    """(ping_rtt, ping_lost_percent) as 5-minute values; None where RIPE Atlas has no data at all."""
    b = _buckets(rows, start, n)
    rtt, loss = [], []
    for i in range(n):
        got = b[i] or (b[i - 1] if i > 0 else [])
        if i in gaps:
            rtt.append(None)
            loss.append(None)
        elif not got:
            rtt.append(None)
            loss.append(100.0)
        else:
            sent = sum(r[1] or 0 for r in got)
            rcvd = sum(r[2] or 0 for r in got)
            avgs = [r[3] for r in got if isinstance(r[3], (int, float)) and r[3] > 0]
            loss.append(round(100 * (1 - rcvd / sent), 1) if sent else 100.0)
            rtt.append(round(sum(avgs) / len(avgs), 3) if avgs else None)
    return rtt, loss


def source_url(probe: int, start: int, stop: int) -> str:
    return API.format(msm=MSM, probe=probe, start=start, stop=stop)
