"""Cascade's questions, asked through Telegraph: POST /api/telegraph.

    POST /api/telegraph  {"intent": "SANCTIONS_SCREENING_MATCH_GENERAL", "params": {"name": "Rosneft"}}
      -> {"ok": true, "intent", "routed": true, "miner": {"id", "name", "rank"}, "answer": {<intent fields>},
          "field_status", "raw": {<the Miner's own answer>}, "receipt": {"hash", "rail", "payer", "amount_usd",
          "epoch", "signal_hash"}, "cost_usd", "duration_ms", "cached": false}
    GET  /api/telegraph  -> {"ok": true, "intents": [...], "paid_by": "anjoman key" | "telegraph default payer"}

Every question goes to Telegraph's ask endpoint as {intent, params} and Telegraph's ranking picks the
Miner (routed), with the same two fields the official Telegraph MCP sends: maxBudgetUsd (MAX_ASK_USD,
so one Miner is billed and the escrow hold is that cap, not Telegraph's default $10) and an
idempotencyKey (a retry is refused instead of paid twice). Cascade never pays its own Miners: a Miner
id of ours is never pinned, and when one of ours ranks first on the intent the question is not sent at
all (the page asks that Miner's own endpoint, unpaid). An answer that still comes from one of ours is
marked own_miner. Params are checked against the intent's request
fields before anything is sent. The same question within CACHE_SECONDS is answered from the first
reply (same receipt, no second payment). Calls per client per minute and paid calls per instance per
day are capped; Telegraph's own rate limit and the payer's balance are the hard caps. With
ANJOMAN_API_KEY set, calls are charged to that Anjoman account; without it, to Telegraph's default payer.
"""
import hashlib
import uuid
import json
import os
import re
import threading
import time
import urllib.error
import urllib.parse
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
    # No request fields in its contract: the ask is a question in plain text, built here from a checked CVE id.
    "CVE_LOOKUP_CVSS": ("cve_id",),
}
# Intents asked of one named Miner, never routed: the Miners a caller may name for each.
PINNED = {"CVE_LOOKUP_CVSS": ("6227",)}  # nightshift-cve (NIGHTSHIFT, dc / onchaindc), at its builder's request
# Named Miners asked for one endpoint of their own through Telegraph (the MCP's direct call: method, endpoint,
# payload), where the Miner's registered intent does not cover the question. Footing (ace) asked for this.
CALLS = {"footing": {"miner": "7039", "intent": "DNS_RECORD_LOOKUP_GENERAL", "endpoint": "/footing", "method": "GET"},
         # sensei-disruption-cost (Go Hard Sensei), at its builder's request. Its host logs request text, so
         # the proxy sends only the fixed invented contracts below and takes nothing from the visitor.
         "cost": {"miner": "7040", "intent": "CONTRACT_OBLIGATION_AUDIT_GENERAL", "endpoint": "/disruption-cost",
                  "method": "POST"}}
COST_PAYLOAD = {"lasts_hours": [24, 168, 720], "contracts": [
    {"id": "hosting", "supplier": "Example cloud host", "terms": "Monthly fee AUD 120,000. Service credit of 10% of the "
     "monthly fee if availability falls below 99.9%, and 25% if it falls below 99.0%. The customer may terminate if an "
     "outage lasts more than 72 hours."},
    {"id": "carrier", "supplier": "Example freight carrier",
     "terms": "Delay damages of AUD 2,000 per day of delay, capped at AUD 30,000."},
    {"id": "payments", "supplier": "Example payments provider", "terms": "Monthly fee AUD 40,000. Service credit of 5% "
     "of the monthly fee for each full 24 hours of outage, capped at 50% of the monthly fee. No credit is due if the "
     "outage is caused by a third-party network failure."}]}
SLUG_RE = re.compile(r"[a-z0-9][a-z0-9-]{2,60}")
CVE_RE = re.compile(r"CVE-\d{4}-\d{4,7}", re.I)
OWN_MINERS = frozenset({"6350", "6493", "6494", "6499", "6677", "6678", "6758", "7043", "7054", "7055",
                        "7128", "7129", "7130"})
# Our Miner on each intent, whose rank is checked before paying for a routed question.
OWN_BY_INTENT = {"CORPORATE_REGISTRY_LOOKUP_GENERAL": ("6678",), "SANCTIONS_SCREENING_MATCH_GENERAL": ("6677",),
                 "REGULATORY_FILING_MONITOR_GENERAL": ("6758",), "EMAIL_SECURITY_GENERAL": ("6494",),
                 "VULNERABILITY_TRIAGE_GENERAL": ("6493",)}
NODE = os.environ.get("TELEGRAPH_NODE_URL", "https://devnode.telegraphprotocol.com")
MAX_ASK_USD = float(os.environ.get("CASCADE_MAX_ASK_USD", "0.01"))
RANK_SECONDS = 600
MAX_PARAM = 200
MAX_BODY = 4096
CACHE_SECONDS = int(os.environ.get("CASCADE_CACHE_SECONDS", "900"))
PER_MINUTE = int(os.environ.get("CASCADE_RATE_PER_MIN", "60"))
PER_DAY = int(os.environ.get("CASCADE_MAX_CALLS_PER_DAY", "500"))


class State:
    """Per-instance cache, per-client rate limit and daily paid-call count."""

    def __init__(self, now=time.time):
        self.now, self.lock = now, threading.Lock()
        self.cache: dict[str, tuple[float, dict]] = {}
        self.hits: dict[str, list[float]] = {}
        self.day, self.paid = "", 0
        self.ranks: dict[str, tuple[float, bool]] = {}

    def own_leads(self, intent: str, fetch) -> bool:
        """True when one of our Miners ranks first on the intent (cached RANK_SECONDS). Unknown counts as not."""
        with self.lock:
            hit = self.ranks.get(intent)
            if hit and self.now() - hit[0] < RANK_SECONDS:
                return hit[1]
        lead = any(fetch(m, intent) == 1 for m in OWN_BY_INTENT.get(intent, ()))
        with self.lock:
            self.ranks[intent] = (self.now(), lead)
        return lead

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
    if "call" in req:
        return check_call(req)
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
    if "cve_id" in params:
        if not CVE_RE.fullmatch(params["cve_id"]):
            return intent, {}, None, "cve_id must look like CVE-2021-44228"
        params["cve_id"] = params["cve_id"].upper()
    miner = req.get("miner")
    if miner is not None:
        miner = str(miner)
        if not re.fullmatch(r"\d{1,8}", miner):
            return intent, {}, None, "miner must be a Miner id"
        if miner in OWN_MINERS:
            miner = None  # never pinned to our own Miners: Telegraph's ranking picks instead
    if intent in PINNED:
        miner = miner or PINNED[intent][0]
        if miner not in PINNED[intent]:
            return intent, {}, None, f"{intent} is asked only of Miner {', '.join(PINNED[intent])}"
    return intent, params, miner, None


def check_call(req: dict) -> tuple[str | None, dict, str | None, str | None]:
    """A named Miner's own endpoint: only the calls in CALLS, only their known fields."""
    name = req.get("call")
    if name not in CALLS:
        return None, {}, None, f"call must be one of {', '.join(CALLS)}"
    raw = req.get("params") if isinstance(req.get("params"), dict) else {}
    if name == "cost":
        if raw:
            return name, {}, None, "the cost call takes no params: it only ever sends Cascade's example contracts"
        return name, COST_PAYLOAD, CALLS[name]["miner"], None
    org, inc = raw.get("organisation"), raw.get("incident")
    if isinstance(org, str) and org.strip() and inc is None:
        if len(org) > 120:
            return name, {}, None, "organisation is longer than 120 characters"
        depth = str(raw.get("depth", "2"))
        if depth not in ("1", "2"):
            return name, {}, None, "depth must be 1 or 2"
        return name, {"organisation": org.strip(), "depth": depth}, CALLS[name]["miner"], None
    if isinstance(inc, str) and SLUG_RE.fullmatch(inc) and org is None:
        return name, {"incident": inc}, CALLS[name]["miner"], None
    return name, {}, None, "give organisation (with depth 1 or 2) or an incident id, not both"


def ask_body(intent: str, params: dict, miner: str | None) -> dict:
    """What Telegraph is sent. A routed ask carries the spend cap and retry key the official MCP sends; the
    named-Miner route refuses both (MCP 2.4.4, askMiner), so a pinned ask is the plain query or params. A
    plain-text question goes in "query" (MCP askBody); the route refuses a "question" field."""
    if intent in CALLS:
        return {"method": CALLS[intent]["method"], "endpoint": CALLS[intent]["endpoint"], "payload": params}
    if intent == "CVE_LOOKUP_CVSS":
        body = {"query": f"What is the CVSS v3 base score of {params['cve_id']}?", "intent": intent}
    else:
        body = {"intent": intent, "params": params}
    if miner is None:
        body.update(maxBudgetUsd=MAX_ASK_USD, idempotencyKey=str(uuid.uuid4()))
    return body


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


def own_rank(miner: str, intent: str, timeout: float = 10) -> int | None:
    """Our Miner's latest rank on the intent, from the node's public per-intent miner list (GET /api/miners/<id>
    carries no scores). None when it cannot be read or the Miner is not ranked."""
    url = f"{NODE}/api/miners?intent={urllib.parse.quote(intent)}&limit=200"
    try:
        with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "telegraph-cascade/1.0"}),
                                    timeout=timeout) as r:
            rec = json.loads(r.read() or b"[]")
    except (urllib.error.URLError, TimeoutError, OSError, json.JSONDecodeError):
        return None
    rows = rec if isinstance(rec, list) else (rec.get("miners") or []) if isinstance(rec, dict) else []
    mine = next((x for x in rows if isinstance(x, dict) and str(x.get("id")) == miner), {})
    sc = [x for x in (mine.get("scores") or []) if isinstance(x, dict) and x.get("intent_id") == intent]
    sc.sort(key=lambda x: x.get("epoch_id") or 0)
    return sc[-1].get("rank") if sc else None


def upstream(intent: str, params: dict, miner: str | None, timeout: float = 25) -> tuple[int, dict]:
    headers = {"Content-Type": "application/json", "User-Agent": "telegraph-cascade/1.0"}
    if os.environ.get("ANJOMAN_API_KEY"):
        headers["Authorization"] = f"Bearer {os.environ['ANJOMAN_API_KEY']}"
    req = urllib.request.Request(UPSTREAM + (f"/{miner}" if miner else ""), method="POST", headers=headers,
                                 data=json.dumps(ask_body(intent, params, miner)).encode())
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


def ask(body: bytes, client: str, state: State, call=upstream, rank=own_rank) -> tuple[int, dict]:
    try:
        req = json.loads(body or b"{}")
    except json.JSONDecodeError:
        return 400, {"ok": False, "error": "the body is not JSON"}
    intent, params, miner, problem = check(req)
    if problem:
        return 400, {"ok": False, "intent": intent, "error": problem}
    key = hashlib.sha256(json.dumps([intent, params, miner], sort_keys=True).encode()).hexdigest()
    hit = state.cached(key)
    if hit:  # an answer already paid for costs nothing, so it is not rate-limited
        return 200, {**hit, "cached": True}
    if not state.allow(client):
        return 429, {"ok": False, "error": "too many questions from this client; try again in a minute"}
    if miner is None and state.own_leads(intent, rank):
        return 409, {"ok": False, "intent": intent, "own_leads": True,
                     "error": "one of our own Miners ranks first on this intent, so Cascade does not pay Telegraph for it"}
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
    if intent in CALLS:
        out.update(call=intent, intent=CALLS[intent]["intent"], endpoint=CALLS[intent]["endpoint"])
    out["own_miner"] = out["miner"]["id"] in OWN_MINERS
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
