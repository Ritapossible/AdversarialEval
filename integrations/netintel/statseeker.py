"""Read Statseeker telemetry: from a live Statseeker server, or from fixtures in the same envelope.

Statseeker REST API (docs.statseeker.com, API reference, v2.1):
    GET https://{server}/api/v2.1/{resource}/?fields=...&timefilter=range=...&{field}_formats=...
    Authorization: Bearer <token from POST /ss-auth>
    -> {"version": "2.1", "data": {"success": true, "objects": [{"type": ..., "data_total": n, "data": [rows]}]}}

Only the parts this product uses:
    cdt_device  id, name, ipaddress, site, region, ping_state, ping_rtt, ping_lost_percent (time series)
    cdt_port    id, deviceid, name, ifAlias, ifSpeed, ifOperStatus, RxUtil, TxUtil, InErrors, OutErrors
                (IF-MIB style names; confirm on your server with GET /api/v2.1/cdt_port/describe)

Time-series fields are requested with formats=vals and an interval; each value list is aligned to
the request's time filter. FixtureSource reads the same envelopes from <dir>/<resource>.json, so the
engine can't tell a fixture from a live server.
"""
from __future__ import annotations

import json
import ssl
import urllib.parse
import urllib.request
from pathlib import Path


def rows(envelope: dict) -> list[dict]:
    """The rows of a Statseeker API response, or an error naming what went wrong."""
    data = envelope.get("data") if isinstance(envelope, dict) else None
    if not isinstance(data, dict) or not data.get("success", False):
        raise ValueError(f"Statseeker error: {(data or {}).get('errmsg', 'malformed envelope')}")
    objs = data.get("objects") or []
    return list(objs[0].get("data") or []) if objs else []


class StatseekerAPI:
    """A live Statseeker server. Read-only: this product never writes to Statseeker."""

    def __init__(self, server: str, token: str, timeout: int = 60):
        self.base = server.rstrip("/") + "/api/v2.1"
        self.token, self.timeout = token, timeout

    def get(self, resource: str, fields: list[str], timefilter: str | None = None,
            interval: int | None = None, formats: str | None = None, limit: int = 10_000) -> list[dict]:
        q = {"fields": ",".join(fields), "limit": str(limit)}
        if timefilter:
            q["timefilter"] = timefilter
        if formats:
            q["formats"] = formats
        if interval:
            q["interval"] = str(interval)
        url = f"{self.base}/{resource}/?{urllib.parse.urlencode(q)}"
        req = urllib.request.Request(url, headers={"Authorization": f"Bearer {self.token}", "Accept": "application/json"})
        with urllib.request.urlopen(req, timeout=self.timeout, context=ssl.create_default_context()) as r:
            return rows(json.loads(r.read()))


class FixtureSource:
    """Saved or simulated responses in Statseeker's own envelope, one file per resource."""

    def __init__(self, directory: Path):
        self.dir = Path(directory)

    def get(self, resource: str, fields: list[str] | None = None, **_) -> list[dict]:
        data = rows(json.loads((self.dir / f"{resource}.json").read_text()))
        return [{k: v for k, v in r.items() if fields is None or k in fields or k == "id"} for r in data]


def envelope(resource: str, data: list[dict]) -> dict:
    """Wrap rows exactly as the Statseeker API returns them (for fixtures and tests)."""
    return {"version": "2.1", "revision": "16", "info": "The Statseeker RESTful API",
            "data": {"success": True, "errmsg": "ok", "time": 0,
                     "objects": [{"type": resource, "sequence": 0, "status": {"success": True, "errcode": 0},
                                  "data_total": len(data), "data": data}]},
            "links": []}
