"""Real drive telemetry from Backblaze's public Hard Drive Data (use case #26).

Backblaze publishes a daily snapshot of every drive in its data centres: model, capacity, the SMART
attributes and whether the drive failed that day (https://www.backblaze.com/cloud-storage/resources/hard-drive-test-data).
This module turns one quarter's zip into a fleet snapshot on one day:

- features at that day: SMART 5 (reallocated sectors), 187 (reported uncorrectable), 188 (command timeouts),
  197 (pending sectors), 198 (offline uncorrectable), 9 (power-on hours), 194 (temperature);
- the 14 days before it, for an investigator to read the trend;
- the outcome: whether, and on which day, the drive failed in the rest of the quarter.

Only drives present on the snapshot day are in the fleet. A drive that disappears without a failure
record (retired or moved) is not counted as a failure.
"""
from __future__ import annotations

import csv
import io
import json
import zipfile
from collections import defaultdict
from datetime import date, timedelta
from pathlib import Path

SMART = ["smart_5_raw", "smart_187_raw", "smart_188_raw", "smart_197_raw", "smart_198_raw", "smart_9_raw", "smart_194_raw"]
CRITICAL = ["smart_5_raw", "smart_187_raw", "smart_188_raw", "smart_197_raw", "smart_198_raw"]  # Backblaze's five


def _num(v):
    try:
        return float(v) if v not in ("", None) else None
    except ValueError:
        return None


def days_in(zf: zipfile.ZipFile) -> dict[str, str]:
    """{YYYY-MM-DD: member name} for the daily CSVs in a quarter's zip."""
    out = {}
    for n in zf.namelist():
        stem = Path(n).name
        if stem.endswith(".csv") and len(stem) == 14 and not Path(n).name.startswith("."):
            out[stem[:10]] = n
    return out


def snapshot(zips: list[Path], day0: str, history: int = 14) -> dict:
    """Fleet on day0 with features, history and outcome (failure date) through the last day in the zips."""
    members = {}
    for z in zips:
        zf = zipfile.ZipFile(z)
        for d, n in days_in(zf).items():
            members[d] = (zf, n)
    d0 = date.fromisoformat(day0)
    hist_days = {(d0 - timedelta(days=k)).isoformat() for k in range(1, history + 1)}
    fleet, hist, failed = {}, defaultdict(dict), {}
    for d in sorted(members):
        if d < min(hist_days) or (d not in hist_days and d != day0 and d < day0):
            continue
        zf, n = members[d]
        with zf.open(n) as f:
            text = io.TextIOWrapper(f, encoding="utf-8", errors="ignore")
            header = next(csv.reader([text.readline()]))
            if d > day0:  # after the snapshot only the failure flag matters: a fast scan, no full parse
                for line in text:
                    parts = line.split(",", 5)
                    if len(parts) > 4 and parts[4] == "1" and parts[1] in fleet and parts[1] not in failed:
                        failed[parts[1]] = d
                continue
            col = {k: i for i, k in enumerate(header)}
            want = SMART if d == day0 else CRITICAL + ["smart_194_raw"]
            for row in csv.reader(text):
                s = row[col["serial_number"]]
                vals = {k: _num(row[col[k]]) if k in col and col[k] < len(row) else None for k in want}
                if d == day0:
                    fleet[s] = {"model": row[col["model"]].strip(),
                                "capacity_tb": round((_num(row[col["capacity_bytes"]]) or 0) / 1e12, 1), **vals}
                else:
                    hist[s][d] = vals
    last = max(members)
    for s, f in fleet.items():
        f["failed_on"] = failed.get(s)
        f["history"] = [{"date": d, **hist[s][d]} for d in sorted(hist[s])]
    return {"day0": day0, "through": last, "drives": fleet}


def save(snap: dict, path: Path) -> None:
    import gzip
    path.write_bytes(gzip.compress(json.dumps(snap, separators=(",", ":")).encode(), mtime=0))


def model_afr(zips: list[Path], start: str, end: str) -> dict:
    """Annualized failure rate per model over [start, end]: failures / drive-days * 365 (Backblaze's formula)."""
    days, fails = defaultdict(int), defaultdict(int)
    for z in zips:
        zf = zipfile.ZipFile(z)
        for d, n in sorted(days_in(zf).items()):
            if not (start <= d <= end):
                continue
            with zf.open(n) as f:
                text = io.TextIOWrapper(f, encoding="utf-8", errors="ignore")
                text.readline()
                for line in text:
                    p = line.split(",", 5)
                    if len(p) > 4:
                        m = p[2].strip()
                        days[m] += 1
                        fails[m] += p[4] == "1"
    return {m: {"drive_days": days[m], "failures": fails[m],
                "afr_pct": round(100 * fails[m] / days[m] * 365, 2) if days[m] else None} for m in days}
