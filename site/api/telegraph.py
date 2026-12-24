"""Cascade's questions, asked through Telegraph: POST /api/telegraph.

    POST /api/telegraph  {"intent": "SANCTIONS_SCREENING_MATCH_GENERAL", "params": {"name": "Rosneft"}}
      -> {"ok": true, "intent", "routed": true, "miner": {"id", "name", "rank"}, "answer": {<intent fields>},
          "field_status", "raw": {<the Miner's own answer>}, "receipt": {"hash", "rail", "payer", "amount_usd",
          "epoch", "signal_hash"}, "cost_usd", "duration_ms", "cached": false}
    GET  /api/telegraph  -> {"ok": true, "intents": [...], "paid_by": "anjoman key" | "telegraph default payer"}

Every question goes to Telegraph's ask endpoint as {intent, params} and Telegraph's ranking picks the
Miner (routed). A Miner can be named for intents where Cascade needs one builder's Miner, but never one
of ours: Cascade does not buy calls to its own Miners. Params are checked against the intent's request
fields before anything is sent. The same question within CACHE_SECONDS is answered from the first
reply (same receipt, no second payment). Calls per client per minute and paid calls per instance per
day are capped; Telegraph's own rate limit and the payer's balance are the hard caps. With
ANJOMAN_API_KEY set, calls are charged to that Anjoman account; without it, to Telegraph's default payer.
"""
import hashlib
import json
import os
import re
import threading
import time
import urllib.error
import urllib.request
from http.server import BaseHTTPRequestHandler

UPSTREAM = os.environ.get("TELEGRAPH_ASK_URL", "https://backend.telegraphprotocol.com/engine/ask")
# Request fields per intent, as the node publishes them (GET /engine/v1/intents/<id>): all required.
INTENTS = {
    "CORPORATE_REGISTRY_LOOKUP_GENERAL": ("company", "jurisdiction"),
    "SANCTIONS_SCREENING_MATCH_GENERAL": ("name",),
    "REGULATORY_FILING_MONITOR_GENERAL": ("entity", "period"),
    "EMAIL_SECURITY_GENERAL": ("domain", "record_type"),
    "VULNERABILITY_TRIAGE_GENERAL": ("cve_id",),
}
OWN_MINERS = frozenset({"6350", "6493", "6494", "6499", "6677", "6678", "6758", "7043", "7054", "7055"})
MAX_PARAM = 200
MAX_BODY = 4096
CACHE_SECONDS = int(os.environ.get("CASCADE_CACHE_SECONDS", "900"))
PER_MINUTE = int(os.environ.get("CASCADE_RATE_PER_MIN", "30"))
PER_DAY = int(os.environ.get("CASCADE_MAX_CALLS_PER_DAY", "500"))


class State:
    """Per-instance cache, per-client rate limit and daily paid-call count."""

    def __init__(self, now=time.time):
        self.now, self.lock = now, threading.Lock()
        self.cache: dict[str, tuple[float, dict]] = {}
        self.hits: dict[str, list[float]] = {}
        self.day, self.paid = "", 0

    def cached(self, key: str) -> dict | None:
        with self.lock:
            hit = self.cache.get(key)
            return hit[1] if hit and self.now() - hit[0] < CACHE_SECONDS else None

    def store(self, key: str, obj: dict) -> None:
        with self.lock:
            if len(self.cache) > 2000:
                self.cache.clear()
            self.cache[key] = (self.now(), obj)

    def allow(self, client: str) -> bool:
        with self.lock:
            t = self.now()
            xs = [x for x in self.hits.get(client, []) if t - x < 60]
            if len(xs) >= PER_MINUTE:
                self.hits[client] = xs
                return False
            self.hits[client] = xs + [t]
            return True

    def spend(self) -> bool:
        with self.lock:
            d = time.strftime("%Y-%m-%d", time.gmtime(self.now()))
            if d != self.day:
                self.day, self.paid = d, 0
            if self.paid >= PER_DAY:
                return False
            self.paid += 1
            return True


def check(req: object) -> tuple[str | None, dict, str | None, str | None]:
    """(intent, params, miner, problem). Unknown fields are dropped; every required one must be text."""
    if not isinstance(req, dict):
        return None, {}, None, "the body must be a JSON object"
    intent = req.get("intent")
    if intent not in INTENTS:
        return None, {}, None, f"intent must be one of {', '.join(INTENTS)}"
    raw = req.get("params") if isinstance(req.get("params"), dict) else {}
    params = {}
    for k in INTENTS[intent]:
        v = raw.get(k)
        if not isinstance(v, str) or not v.strip():
            return intent, {}, None, f"{k} is required (text)"
        if len(v) > MAX_PARAM:
            return intent, {}, None, f"{k} is longer than {MAX_PARAM} characters"
        params[k] = v.strip()
    miner = req.get("miner")
    if miner is not None:
        miner = str(miner)
        if not re.fullmatch(r"\d{1,8}", miner):
            return intent, {}, None, "miner must be a Miner id"
        if miner in OWN_MINERS:
            miner = None  # never pinned to our own Miners: Telegraph's ranking picks instead
    return intent, params, miner, None


def shape(intent: str, body: dict, pinned: str | None) -> dict:
    """The parts of Telegraph's reply a reader needs, under stable names."""
    r, rc = body.get("result") or {}, body.get("receipt") or {}
    pay = (r.get("payments") or [{}])[0]
    amount = rc.get("amount_uusdc") or pay.get("amount_uusdc")
    return {"ok": True, "intent": intent, "routed": pinned is None,
            "miner": {"id": str(r.get("miner_id") or rc.get("miner") or ""), "name": r.get("miner_name"),
                      "slug": pay.get("miner"), "rank": r.get("served_rank"), "endpoint": r.get("endpoint")},
            "answer": r.get("result") if isinstance(r.get("result"), dict) else {},
            "field_status": r.get("field_status") or {},
            "raw": pay.get("raw_result") if isinstance(pay.get("raw_result"), dict) else {},
            "receipt": {"hash": rc.get("receipt_hash") or pay.get("receipt_hash"), "rail": rc.get("rail"),
                        "payer": rc.get("payer"), "epoch": rc.get("epoch_id"), "settlement": rc.get("settlement"),
                        "amount_usd": int(amount) / 1e6 if str(amount or "").isdigit() else None,
                        "signal_hash": r.get("signal_hash") or pay.get("signal_hash")},
            "cost_usd": r.get("cost_usd_total") or r.get("cost_usd"), "duration_ms": r.get("duration_ms"),
            "asked_at": r.get("timestamp"), "cached": False}


def upstream(intent: str, params: dict, miner: str | None, timeout: float = 25) -> tuple[int, dict]:
    headers = {"Content-Type": "application/json", "User-Agent": "telegraph-cascade/1.0"}
    if os.environ.get("ANJOMAN_API_KEY"):
        headers["Authorization"] = f"Bearer {os.environ['ANJOMAN_API_KEY']}"
    req = urllib.request.Request(UPSTREAM + (f"/{miner}" if miner else ""), method="POST", headers=headers,
                                 data=json.dumps({"intent": intent, "params": params}).encode())
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return resp.status, json.loads(resp.read() or b"{}")
    except urllib.error.HTTPError as e:
        try:
            return e.code, json.loads(e.read() or b"{}")
        except json.JSONDecodeError:
            return e.code, {}
    except (urllib.error.URLError, TimeoutError, OSError, json.JSONDecodeError) as e:
        return 0, {"error": f"Telegraph unreachable: {str(e)[:120]}"}


def ask(body: bytes, client: str, state: State, call=upstream) -> tuple[int, dict]:
    if not state.allow(client):
        return 429, {"ok": False, "error": "too many questions from this client; try again in a minute"}
    try:
        req = json.loads(body or b"{}")
    except json.JSONDecodeError:
        return 400, {"ok": False, "error": "the body is not JSON"}
    intent, params, miner, problem = check(req)
    if problem:
        return 400, {"ok": False, "intent": intent, "error": problem}
    key = hashlib.sha256(json.dumps([intent, params, miner], sort_keys=True).encode()).hexdigest()
    hit = state.cached(key)
    if hit:
        return 200, {**hit, "cached": True}
    if not state.spend():
        return 429, {"ok": False, "intent": intent, "error": "Cascade's daily question budget is used up"}
    status, up = call(intent, params, miner)
    if status != 200 or not isinstance(up.get("result"), dict):
        msg = str(up.get("message") or up.get("error") or f"HTTP {status}")[:300]
        if status in (401, 402) or "payment" in msg.lower() or "escrow" in msg.lower():
            # Not the visitor's fault and not a Miner's: the paying account cannot pay right now.
            return 402, {"ok": False, "intent": intent, "upstream_status": status,
                         "error": "Telegraph would not take payment for this question: " + msg}
        return (502 if status in (0, 200) else status), {
            "ok": False, "intent": intent, "upstream_status": status, "error": msg}
    out = shape(intent, up, miner)
    state.store(key, out)
    return 200, out


STATE = State()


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
        self._send(200, {"ok": True, "service": "telegraph-cascade", "upstream": UPSTREAM, "intents": list(INTENTS),
                         "paid_by": "anjoman key" if os.environ.get("ANJOMAN_API_KEY") else "telegraph default payer"})

    def do_POST(self):
        try:
            n = int(self.headers.get("Content-Length") or 0)
        except ValueError:
            return self._send(400, {"ok": False, "error": "bad Content-Length"})
        if n > MAX_BODY or n < 0:
            return self._send(413, {"ok": False, "error": "body too large"})
        fwd = (self.headers.get("x-forwarded-for") or "").split(",")[0].strip()
        self._send(*ask(self.rfile.read(n), fwd or self.client_address[0], STATE))

    def log_message(self, *args):  # keep request bodies out of logs
        pass
