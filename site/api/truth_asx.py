"""STOCK_PRICE_ASX_EQUITY truth source: the exchange's own last price for one ASX code.

    GET /api/truth_asx?ticker=BHP  -> 200 {"ticker", "price_aud", "company", "source", "source_url", "fetched_at"}
                                      400 malformed code, 404 code not listed, 503 exchange service down

Evaluation material, not a Miner: one source and one rule, no fallback and no cross-check, so the
reference is always the ASX's own priceLast (the number asx.com.au shows). Self-contained on
purpose: it shares no code with our ASX Miner (providers/services/asxquote.py).
"""
import json
import re
import time
import urllib.error
import urllib.parse
import urllib.request
from http.server import BaseHTTPRequestHandler

API = "https://asx.api.markitdigital.com/asx-research/1.0/companies/{}/header"
PAGE = "https://www.asx.com.au/markets/trade-our-cash-market/overview/equities/{}"
CODE = re.compile(r"(?:ASX:)?([A-Z0-9]{2,6})(?:\.AX)?")


def lookup(code: str) -> tuple[int, dict]:
    req = urllib.request.Request(API.format(urllib.parse.quote(code)),
                                 headers={"User-Agent": "adversarialeval-truth/1.0"})
    try:
        with urllib.request.urlopen(req, timeout=8) as r:
            data = (json.load(r) or {}).get("data") or {}
    except urllib.error.HTTPError as e:
        if e.code in (400, 404):
            return 404, {"error": f"{code} is not a listed ASX code"}
        return 503, {"error": f"ASX quote service answered HTTP {e.code}"}
    except (urllib.error.URLError, TimeoutError, ValueError) as e:
        return 503, {"error": f"ASX quote service unreachable ({e.__class__.__name__})"}
    price = data.get("priceLast")
    if not isinstance(price, (int, float)) or price <= 0:
        return 404, {"error": f"{code} has no last price"}
    return 200, {"ticker": code, "price_aud": round(float(price), 4), "company": data.get("displayName"),
                 "source": "ASX company quote (priceLast)", "source_url": PAGE.format(code.lower()),
                 "fetched_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())}


class handler(BaseHTTPRequestHandler):  # Vercel's Python runtime looks for this name
    def _send(self, status: int, obj: dict, cache: str) -> None:
        body = json.dumps(obj).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Cache-Control", cache)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        q = urllib.parse.parse_qs(urllib.parse.urlparse(self.path).query)
        raw = (q.get("ticker") or q.get("symbol") or [""])[0].strip().upper()
        m = CODE.fullmatch(raw)
        if not m:
            return self._send(400, {"error": "give ?ticker=<ASX code>, e.g. BHP"}, "no-store")
        status, obj = lookup(m.group(1))
        self._send(status, obj, "public, s-maxage=60" if status == 200 else "no-store")

    def log_message(self, *args):
        pass
