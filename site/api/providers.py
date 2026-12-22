"""Every provider-kit Miner behind one Vercel function.

    POST /p/<slug>/<endpoint>   {"cve_id": "CVE-2024-3094"}  -> the Miner's answer envelope
    GET  /p/<slug>/<endpoint>?cve_id=...  -> the same answer, for callers that only GET
    GET  /p/<slug>              -> health of that Miner
    GET  /p                     -> the list of Miners

vercel.json rewrites /p/... to /api/providers?slug=...&ep=..., so one function serves every Miner:
adding a Miner adds no function (the free plan allows 12 per deployment).
"""
import json
import os
import sys
import urllib.parse
from http.server import BaseHTTPRequestHandler

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _providers.kit.http import HttpFetcher  # noqa: E402
from _providers.kit.service import CLIENT, MAX_BODY  # noqa: E402
from _providers.services import REGISTRY  # noqa: E402
from _verify.server import RateLimiter, client_ip  # noqa: E402

FETCHER = HttpFetcher(timeout=6, deadline=20)
LIMITER = RateLimiter(int(os.environ.get("PROVIDERS_RATE_PER_MIN", "240")))


class handler(BaseHTTPRequestHandler):  # Vercel's Python runtime looks for this name
    def _send(self, status: int, obj: dict) -> None:
        data = json.dumps(obj).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def _route(self) -> tuple[str, str]:
        q = urllib.parse.parse_qs(urllib.parse.urlsplit(self.path).query)
        return (q.get("slug") or [""])[0], (q.get("ep") or [""])[0]

    def do_GET(self):
        slug, ep = self._route()
        if slug and ep:  # GET /p/<slug>/<endpoint>?cve_id=... answers like the POST
            ip = client_ip(self.headers, self.client_address[0])
            if not LIMITER.allow(ip):
                return self._send(429, {"error": "rate limit exceeded"})
            CLIENT.set(ip)
            svc = REGISTRY.get(slug)
            if svc is None:
                return self._send(404, {"error": f"unknown miner {slug!r}", "miners": sorted(REGISTRY)})
            q = urllib.parse.parse_qs(urllib.parse.urlsplit(self.path).query)
            body = {k: v[0] for k, v in q.items() if k not in ("slug", "ep") and v}
            status, out = svc.handle(ep, body, FETCHER)
            return self._send(status, out)
        if not slug:
            return self._send(200, {"ok": True, "miners": {s: v.health() for s, v in REGISTRY.items()}})
        svc = REGISTRY.get(slug)
        if svc is None:
            return self._send(404, {"error": f"unknown miner {slug!r}", "miners": sorted(REGISTRY)})
        self._send(200, svc.health())

    def do_POST(self):
        ip = client_ip(self.headers, self.client_address[0])
        if not LIMITER.allow(ip):
            return self._send(429, {"error": "rate limit exceeded"})
        CLIENT.set(ip)
        slug, ep = self._route()
        svc = REGISTRY.get(slug)
        if svc is None:
            return self._send(404, {"error": f"unknown miner {slug!r}", "miners": sorted(REGISTRY)})
        try:
            n = int(self.headers.get("Content-Length") or 0)
        except ValueError:
            return self._send(400, {"error": "bad Content-Length"})
        if n < 0 or n > MAX_BODY:
            return self._send(413, {"error": f"body larger than {MAX_BODY} bytes"})
        status, obj = svc.handle(ep, self.rfile.read(n), FETCHER)
        self._send(status, obj)

    def log_message(self, *args):  # keep request bodies out of logs
        pass
