"""Serve every provider-kit Miner from one process: for a VM, a container or a laptop.

    python -m providers.serve --host 0.0.0.0 --port 8080

Routes are the same as on Vercel, so a Miner's YAML works unchanged behind either host:
    GET  /p                     list of Miners
    GET  /p/<slug>              health of one Miner
    POST /p/<slug>/<endpoint>   the answer
    GET  /healthz               200 when the process is up (for load balancers and systemd)

Standard library only. Put a TLS-terminating reverse proxy (Caddy) in front of it; see
docs/HOSTING_MINERS.md.
"""
from __future__ import annotations

import argparse
import json
import logging
import threading
import time
import urllib.parse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from .kit.http import HttpFetcher
from .kit.service import MAX_BODY
from .services import REGISTRY

FETCHER = HttpFetcher(timeout=6, deadline=20)
log = logging.getLogger("providers.serve")


class RateLimiter:
    """Fixed one-minute window per client IP."""

    def __init__(self, per_min: int):
        self.per_min, self.hits, self.lock = per_min, {}, threading.Lock()

    def allow(self, ip: str) -> bool:
        now = int(time.time() // 60)
        with self.lock:
            win, n = self.hits.get(ip, (now, 0))
            if win != now:
                win, n = now, 0
            self.hits[ip] = (win, n + 1)
            if len(self.hits) > 10_000:
                self.hits = {k: v for k, v in self.hits.items() if v[0] == now}
            return n < self.per_min


class Handler(BaseHTTPRequestHandler):
    limiter = RateLimiter(240)
    trust_proxy = True
    server_version = "adversarialeval-providers"

    def _ip(self) -> str:
        fwd = self.headers.get("X-Forwarded-For", "") if self.trust_proxy else ""
        return fwd.split(",")[0].strip() or self.client_address[0]

    def _send(self, status: int, obj: dict) -> None:
        data = json.dumps(obj).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def _parts(self) -> list[str]:
        return [p for p in self.path.split("?", 1)[0].split("/") if p]

    def do_GET(self):
        parts = self._parts()
        if parts == ["healthz"]:
            return self._send(200, {"ok": True})
        if parts == ["p"]:
            return self._send(200, {"ok": True, "miners": {s: v.health() for s, v in REGISTRY.items()}})
        if len(parts) == 2 and parts[0] == "p" and parts[1] in REGISTRY:
            return self._send(200, REGISTRY[parts[1]].health())
        if len(parts) == 3 and parts[0] == "p" and parts[1] in REGISTRY:  # GET with query params
            if not self.limiter.allow(self._ip()):
                return self._send(429, {"error": "rate limit exceeded"})
            q = urllib.parse.parse_qs(urllib.parse.urlsplit(self.path).query)
            status, obj = REGISTRY[parts[1]].handle(parts[2], {k: v[0] for k, v in q.items() if v}, FETCHER)
            return self._send(status, obj)
        self._send(404, {"error": "not found"})

    def do_POST(self):
        if not self.limiter.allow(self._ip()):
            return self._send(429, {"error": "rate limit exceeded"})
        parts = self._parts()
        if len(parts) != 3 or parts[0] != "p" or parts[1] not in REGISTRY:
            return self._send(404, {"error": "not found", "miners": sorted(REGISTRY)})
        try:
            n = int(self.headers.get("Content-Length") or 0)
        except ValueError:
            return self._send(400, {"error": "bad Content-Length"})
        if n < 0 or n > MAX_BODY:
            return self._send(413, {"error": f"body larger than {MAX_BODY} bytes"})
        t0 = time.monotonic()
        status, obj = REGISTRY[parts[1]].handle(parts[2], self.rfile.read(n), FETCHER)
        self._send(status, obj)
        log.info("%s %s/%s %d %dms", self._ip(), parts[1], parts[2], status, (time.monotonic() - t0) * 1000)

    def log_message(self, *args):  # request bodies never reach the logs
        pass


def main(argv: list[str] | None = None) -> None:
    ap = argparse.ArgumentParser(description="Serve the provider-kit Miners")
    ap.add_argument("--host", default="127.0.0.1")
    ap.add_argument("--port", type=int, default=8080)
    ap.add_argument("--rate-per-min", type=int, default=240)
    ap.add_argument("--no-trust-proxy", action="store_true", help="ignore X-Forwarded-For (no reverse proxy)")
    a = ap.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(message)s")
    Handler.limiter = RateLimiter(a.rate_per_min)
    Handler.trust_proxy = not a.no_trust_proxy
    srv = ThreadingHTTPServer((a.host, a.port), Handler)
    log.info("serving %s on %s:%d", ", ".join(sorted(REGISTRY)), a.host, a.port)
    srv.serve_forever()


if __name__ == "__main__":
    main()
