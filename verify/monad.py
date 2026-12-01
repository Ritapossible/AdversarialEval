"""Monad gateway: pay in USDC on Monad testnet, get a Telegraph answer that was checked first.

    POST /api/monad   {"target": "pkg:npm/minimist@1.2.5", "miner": "<optional miner id>"}
      no PAYMENT-SIGNATURE header -> 402, PAYMENT-REQUIRED (x402 v2, exact, eip155:10143, $0.02 USDC)
      with a payment             -> the facilitator verifies it, we buy one Telegraph SECURITY_REVIEW
                                    answer through Anjoman and check it free against OSV and the
                                    registry (Dependency.Guard), then:
                                      verified (PASS or BLOCK) -> settle on Monad, 200 + PAYMENT-RESPONSE
                                      not verified (FLAG)      -> no settlement, 200, charged: false

The Telegraph node takes payment on Base Sepolia, Solana devnet and a Sepolia escrow, not on Monad.
So the gateway takes the buyer's payment on Monad and pays Telegraph from our Anjoman escrow. The
buyer pays only for an answer that the free check verified. The facilitator pays the Monad gas.
"""
from __future__ import annotations

import base64
import json
import re
import ssl
import time
import urllib.error
import urllib.request

from .core import parse_target
from .guard import MAX_TARGET, Budget, anjoman_ask, guard

NETWORK = "eip155:10143"  # Monad testnet
USDC = "0x534b2f3A21130d7a60830c2Df862319e593943A3"  # Circle test USDC on Monad testnet, 6 decimals
PAY_TO = "0xA0C8e08b6911F034B1Bff4770668033097096C1C"  # the project's test burner (same as the miner fee address)
PRICE = "20000"  # $0.02: one Telegraph answer ($0.01) plus the free check
FACILITATOR = "https://x402-facilitator.molandak.org"
EXPLORER = "https://testnet.monadscan.com/tx/"
CHARGED = {"PASS", "BLOCK"}
MINER_ID = re.compile(r"^[0-9]{1,12}$")


def requirements(resource_url: str) -> dict:
    return {"scheme": "exact", "network": NETWORK, "amount": PRICE, "asset": USDC, "payTo": PAY_TO,
            "maxTimeoutSeconds": 300, "extra": {"name": "USDC", "version": "2"}}


def payment_required(resource_url: str, error: str = "payment required") -> dict:
    return {"x402Version": 2, "error": error,
            "resource": {"url": resource_url, "mimeType": "application/json",
                         "description": "One Telegraph SECURITY_REVIEW answer, checked against OSV before you pay"},
            "accepts": [requirements(resource_url)]}


def b64json(obj: dict) -> str:
    return base64.b64encode(json.dumps(obj, separators=(",", ":")).encode()).decode()


def decode_payment(header: str | None) -> dict | None:
    if not header or len(header) > 8192:
        return None
    try:
        p = json.loads(base64.b64decode(header, validate=True))
    except (ValueError, UnicodeDecodeError):
        return None
    return p if isinstance(p, dict) else None


def matches(payment: dict, req: dict) -> str | None:
    """Our own checks before asking the facilitator. Returns the problem, or None."""
    if payment.get("x402Version") != 2:
        return "x402Version must be 2"
    acc = payment.get("accepted") or {}
    for k in ("scheme", "network", "amount"):
        if str(acc.get(k)) != str(req[k]):
            return f"accepted.{k} does not match"
    for k in ("asset", "payTo"):
        if str(acc.get(k, "")).lower() != req[k].lower():
            return f"accepted.{k} does not match"
    auth = ((payment.get("payload") or {}).get("authorization")) or {}
    if str(auth.get("to", "")).lower() != PAY_TO.lower():
        return "authorization.to is not the gateway"
    if str(auth.get("value")) != PRICE:
        return "authorization.value is not the price"
    return None


def facilitator(path: str, payment: dict, req: dict, timeout: int = 30) -> dict:
    body = json.dumps({"x402Version": 2, "paymentPayload": payment, "paymentRequirements": req}).encode()
    r = urllib.request.Request(f"{FACILITATOR}/{path}", data=body, method="POST",
                               headers={"Content-Type": "application/json", "User-Agent": "adversarialeval-monad/1.0"})
    try:
        with urllib.request.urlopen(r, timeout=timeout, context=ssl.create_default_context()) as resp:
            return json.loads(resp.read())
    except urllib.error.HTTPError as e:
        try:
            return json.loads(e.read()) | {"http_status": e.code}
        except ValueError:
            return {"http_status": e.code}
    except (urllib.error.URLError, TimeoutError, OSError, ValueError) as e:
        return {"error": f"facilitator unreachable: {str(e)[:120]}"}


class Nonces:
    """Best-effort replay guard per instance: one Telegraph purchase per signed authorization."""

    def __init__(self, keep: int = 10_000):
        self.seen: dict[str, float] = {}
        self.keep = keep

    def claim(self, nonce: str) -> bool:
        if not nonce or nonce in self.seen:
            return False
        if len(self.seen) >= self.keep:
            self.seen.pop(next(iter(self.seen)))
        self.seen[nonce] = time.time()
        return True


def handle(body: bytes, payment_header: str | None, resource_url: str, src, budget: Budget, nonces: Nonces,
           key: str | None, fac=facilitator, ask=None) -> tuple[int, dict, dict]:
    """One request. Returns (status, json body, extra headers)."""
    try:
        req_body = json.loads(body or b"{}")
    except (json.JSONDecodeError, UnicodeDecodeError):
        return 400, {"error": "body must be JSON"}, {}
    target = req_body.get("target") if isinstance(req_body, dict) else None
    if not isinstance(target, str) or not target or len(target) > MAX_TARGET or parse_target(target) is None:
        return 400, {"error": "target must be an exact package URL, e.g. pkg:npm/minimist@1.2.5"}, {}
    miner = req_body.get("miner")
    if miner is not None and not (isinstance(miner, str) and MINER_ID.match(miner)):
        return 400, {"error": "miner must be a numeric Telegraph miner id, or left out for the ranked route"}, {}
    if miner and ask is None:
        ask = lambda t, k: anjoman_ask(t, k, miner=miner)  # noqa: E731
    req = requirements(resource_url)
    if payment_header is None:
        pr = payment_required(resource_url)
        return 402, pr, {"PAYMENT-REQUIRED": b64json(pr)}
    payment = decode_payment(payment_header)
    problem = "PAYMENT-SIGNATURE is not base64 JSON" if payment is None else matches(payment, req)
    if problem:
        pr = payment_required(resource_url, problem)
        return 402, pr, {"PAYMENT-REQUIRED": b64json(pr)}
    v = fac("verify", payment, req)
    if not v.get("isValid"):
        reason = v.get("invalidReason") or v.get("error") or "payment not valid"
        pr = payment_required(resource_url, f"facilitator: {reason}")
        return 402, pr, {"PAYMENT-REQUIRED": b64json(pr)}
    nonce = str(payment["payload"]["authorization"].get("nonce", ""))
    if not nonces.claim(nonce):
        pr = payment_required(resource_url, "this authorization was already used")
        return 402, pr, {"PAYMENT-REQUIRED": b64json(pr)}

    status, g = guard(json.dumps({"target": target}).encode(), src, budget, ask=ask, key=key)
    result = {k: g.get(k) for k in ("target", "decision", "reason", "check", "answer", "osv_ids",
                                    "provider", "receipt", "signal_hash", "verify_url", "error") if g.get(k) is not None}
    result["telegraph_cost_usd"] = g.get("cost_usd")
    result["payer"] = v.get("payer")
    result["route"] = f"miner {miner}" if miner else "ranked route"
    if status != 200 or g.get("decision") not in CHARGED:
        result.update(charged=False, price_usd=0.0,
                      why_free="the answer was not verified by the free check, so the payment was not settled")
        if status == 429:
            return 429, result | {"error": g.get("error")}, {}
        return 200, result, {}
    s = fac("settle", payment, req)
    if not s.get("success"):
        result.update(charged=False, price_usd=0.0, decision=None,
                      error=f"settlement failed: {s.get('errorReason') or s.get('error') or 'unknown'}")
        pr = payment_required(resource_url, result["error"])
        return 402, pr | {"result_withheld": True}, {"PAYMENT-REQUIRED": b64json(pr)}
    tx = s.get("transaction")
    result.update(charged=True, price_usd=0.02, monad_tx=tx, monad_explorer=f"{EXPLORER}{tx}" if tx else None)
    return 200, result, {"PAYMENT-RESPONSE": b64json(s)}
