"""Nemotron Security Reviewer as a Vercel function: the miner endpoint Telegraph routes to.

    POST /api/miner  {"target": "pkg:npm/minimist@1.2.5" | "Is lodash 4.17.15 safe?" | "<code>"}
      -> {"verdict": "Secure"|"Needs changes"|"Insecure", "vulnerability_count", "issues", "summary",
          "confidence", "model", "sources", "checked_at"}
    GET  /api/miner  -> {"ok": true, "model_configured": <bool>}

NVIDIA_API_KEY (and optionally NEMOTRON_MODEL) live only in this deployment's environment. Without
a key, package questions in a known form are still answered from OSV by fixed rules ("model": null);
everything else is refused rather than guessed.
"""
import json
import os
import sys
from http.server import BaseHTTPRequestHandler

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _verify.miner import NemotronLLM, handle  # noqa: E402
from _verify.server import CACHE_MAX_AGE, RateLimiter, client_ip  # noqa: E402
from _verify.sources import LiveSources  # noqa: E402

MAX_BODY = 65_536
SRC = LiveSources(None, timeout=8, max_age=CACHE_MAX_AGE, max_entries=5_000)
LIMITER = RateLimiter(int(os.environ.get("MINER_RATE_PER_MIN", "120")))


class handler(BaseHTTPRequestHandler):  # Vercel's Python runtime looks for this name
    def _send(self, status: int, obj: dict) -> None:
        data = json.dumps(obj).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        self._send(200, {"ok": True, "service": "nemotron-security-reviewer",
                         "model_configured": bool(os.environ.get("NVIDIA_API_KEY"))})

    def do_POST(self):
        if not LIMITER.allow(client_ip(self.headers, self.client_address[0])):
            return self._send(429, {"error": "rate limit exceeded"})
        try:
            n = int(self.headers.get("Content-Length") or 0)
        except ValueError:
            return self._send(400, {"error": "bad Content-Length"})
        if n > MAX_BODY or n < 0:
            return self._send(413, {"error": "body too large"})
        status, obj = handle(self.rfile.read(n), SRC, NemotronLLM())
        self._send(status, obj)

    def log_message(self, *args):  # keep request bodies out of logs
        pass
