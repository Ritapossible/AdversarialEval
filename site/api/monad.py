"""Monad gateway as a Vercel serverless function: POST /api/monad (x402 v2 on Monad testnet).

    POST /api/monad  {"target": "pkg:npm/minimist@1.2.5"}
      -> 402 + PAYMENT-REQUIRED until a PAYMENT-SIGNATURE header carries a USDC authorization
      -> 200 with the checked Telegraph answer; the payment settles only if the check verified it
    GET  /api/monad  -> the price, network and whether the deployment is configured

The buyer's payment is the only credential. The Anjoman key stays in this deployment's environment
(ANJOMAN_API_KEY). MONAD_MAX_USD_PER_DAY caps Telegraph spend per instance (default $0.50).
"""
import json
import os
import sys
from http.server import BaseHTTPRequestHandler

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _verify.guard import Budget  # noqa: E402
from _verify.monad import FACILITATOR, NETWORK, PAY_TO, PRICE, USDC, Nonces, handle  # noqa: E402
from _verify.server import CACHE_MAX_AGE, MAX_BODY, RateLimiter, client_ip  # noqa: E402
from _verify.sources import LiveSources  # noqa: E402

SRC = LiveSources(None, timeout=6, max_age=CACHE_MAX_AGE, max_entries=5_000)
LIMITER = RateLimiter(int(os.environ.get("MONAD_RATE_PER_MIN", "10")))
BUDGET = Budget(float(os.environ.get("MONAD_MAX_USD_PER_DAY", "0.50")))
NONCES = Nonces()
RESOURCE = "https://adversarialeval.vercel.app/api/monad"


class handler(BaseHTTPRequestHandler):  # Vercel's Python runtime looks for this name
    def _send(self, status: int, obj: dict, headers: dict | None = None) -> None:
        data = json.dumps(obj).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Cache-Control", "no-store")
        self.send_header("Access-Control-Expose-Headers", "PAYMENT-REQUIRED, PAYMENT-RESPONSE")
        for k, v in (headers or {}).items():
            self.send_header(k, v)
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        self._send(200, {"ok": True, "service": "dependency-guard-monad", "x402Version": 2, "network": NETWORK,
                         "asset": USDC, "payTo": PAY_TO, "price_usd": int(PRICE) / 1e6, "facilitator": FACILITATOR,
                         "pays_only_if": "the Telegraph answer is verified by the free check (PASS or BLOCK)",
                         "configured": bool(os.environ.get("ANJOMAN_API_KEY"))})

    def do_POST(self):
        key = os.environ.get("ANJOMAN_API_KEY")
        if not key:
            return self._send(503, {"error": "not configured: set ANJOMAN_API_KEY in the deployment"})
        if not LIMITER.allow(client_ip(self.headers, self.client_address[0])):
            return self._send(429, {"error": "rate limit exceeded"})
        try:
            n = int(self.headers.get("Content-Length") or 0)
        except ValueError:
            return self._send(400, {"error": "bad Content-Length"})
        if n > MAX_BODY or n < 0:
            return self._send(413, {"error": "body too large"})
        status, obj, headers = handle(self.rfile.read(n), self.headers.get("PAYMENT-SIGNATURE"), RESOURCE,
                                      SRC, BUDGET, NONCES, key)
        self._send(status, obj, headers)

    def log_message(self, *args):  # keep request bodies and payments out of logs
        pass
