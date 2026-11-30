#!/usr/bin/env python3
"""A buyer for the Monad gateway: Telegraph security answers paid in USDC on Monad testnet, x402 v2.

    from integrations.monad_pay.client import MonadGatewayClient
    c = MonadGatewayClient(key_file="~/.monad-buyer.key", max_usd_per_call=0.05, max_usd_total=0.50)
    r = c.check("pkg:npm/minimist@1.2.5")          # optionally miner="20260828"
    r["decision"], r["charged"], r["monad_explorer"]

    python -m integrations.monad_pay.client --key-file KEY [--miner ID] [--max-usd 0.05] pkg:npm/x@1.0.0
        prints one JSON line per target

The gateway answers 402 with its terms; the client refuses any terms that aren't Monad testnet
USDC at or below the per-call cap, before signing. It signs one EIP-3009 USDC authorization locally
(the key never leaves this process), and the facilitator pays the gas: the wallet needs test USDC only.
The gateway settles the payment only when its free check verified Telegraph's answer, so a FLAG
costs nothing; "charged" in the reply says which happened.

Needs eth-account (pip install "telegraph-guard-mcp[monad]" or eth-account==0.13.7).
"""
from __future__ import annotations

import argparse
import base64
import json
import secrets
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

GATEWAY = "https://adversarialeval.vercel.app/api/monad"
NETWORK = "eip155:10143"
CHAIN_ID = 10143
USDC = "0x534b2f3A21130d7a60830c2Df862319e593943A3"
UA = "adversarialeval-monad-client/1.0"


class GatewayRefused(Exception):
    pass


def _post(url: str, body: dict, headers: dict | None = None, timeout: int = 90):
    r = urllib.request.Request(url, data=json.dumps(body).encode(), method="POST",
                               headers={"Content-Type": "application/json", "User-Agent": UA, **(headers or {})})
    try:
        with urllib.request.urlopen(r, timeout=timeout) as resp:
            return resp.status, {k.lower(): v for k, v in resp.headers.items()}, json.loads(resp.read() or b"{}")
    except urllib.error.HTTPError as e:
        raw = e.read()
        try:
            return e.code, {k.lower(): v for k, v in e.headers.items()}, json.loads(raw or b"{}")
        except ValueError:
            return e.code, {}, {"error": raw[:300].decode(errors="replace")}


def sign_authorization(account, req: dict, resource: dict) -> str:
    """The PAYMENT-SIGNATURE header value: an x402 v2 payload with an EIP-3009 authorization."""
    from eth_account.messages import encode_typed_data
    now = int(time.time())
    auth = {"from": account.address, "to": req["payTo"], "value": int(req["amount"]), "validAfter": now - 60,
            "validBefore": now + int(req.get("maxTimeoutSeconds", 300)), "nonce": "0x" + secrets.token_hex(32)}
    typed = {
        "types": {"EIP712Domain": [{"name": "name", "type": "string"}, {"name": "version", "type": "string"},
                                   {"name": "chainId", "type": "uint256"}, {"name": "verifyingContract", "type": "address"}],
                  "TransferWithAuthorization": [{"name": "from", "type": "address"}, {"name": "to", "type": "address"},
                                                {"name": "value", "type": "uint256"}, {"name": "validAfter", "type": "uint256"},
                                                {"name": "validBefore", "type": "uint256"}, {"name": "nonce", "type": "bytes32"}]},
        "primaryType": "TransferWithAuthorization",
        "domain": {"name": req["extra"]["name"], "version": req["extra"]["version"], "chainId": CHAIN_ID,
                   "verifyingContract": req["asset"]},
        "message": auth}
    sig = account.sign_message(encode_typed_data(full_message=typed)).signature.hex()
    payload = {"x402Version": 2, "resource": resource, "accepted": req,
               "payload": {"signature": sig if sig.startswith("0x") else "0x" + sig,
                           "authorization": {k: str(v) for k, v in auth.items()}}}
    return base64.b64encode(json.dumps(payload, separators=(",", ":")).encode()).decode()


class MonadGatewayClient:
    def __init__(self, key_file: str, gateway: str = GATEWAY, max_usd_per_call: float = 0.05,
                 max_usd_total: float = 0.50, client: str | None = None, post=_post):
        from eth_account import Account
        self.account = Account.from_key(Path(key_file).expanduser().read_text().strip())
        self.gateway, self.cap_call, self.cap_total = gateway, max_usd_per_call, max_usd_total
        self.client, self.post, self.spent = client, post, 0.0

    @property
    def address(self) -> str:
        return self.account.address

    def acceptable(self, req: dict) -> str | None:
        if req.get("scheme") != "exact" or req.get("network") != NETWORK or str(req.get("asset", "")).lower() != USDC.lower():
            return "terms are not exact USDC on Monad testnet"
        price = int(req.get("amount", 0)) / 1e6
        if price > self.cap_call + 1e-9:
            return f"price ${price} is above the per-call cap ${self.cap_call}"
        if self.spent + price > self.cap_total + 1e-9:
            return f"the total cap ${self.cap_total} would be passed"
        return None

    def check(self, target: str, miner: str | None = None) -> dict:
        body = {"target": target, **({"miner": miner} if miner else {})}
        extra = {"X-Client": self.client} if self.client else {}
        status, _, terms = self.post(self.gateway, body, extra)
        if status != 402:
            raise GatewayRefused(f"expected 402 terms, got {status}: {terms.get('error')}")
        req = (terms.get("accepts") or [{}])[0]
        why = self.acceptable(req)
        if why:
            raise GatewayRefused(f"not signed: {why}")
        sig = sign_authorization(self.account, req, terms.get("resource") or {})
        t0 = time.time()
        status, headers, reply = self.post(self.gateway, body, {**extra, "PAYMENT-SIGNATURE": sig})
        if reply.get("charged"):
            self.spent += int(req["amount"]) / 1e6
        if "payment-response" in headers:
            reply["payment_response"] = json.loads(base64.b64decode(headers["payment-response"]))
        return {"http": status, "seconds": round(time.time() - t0, 1), **reply}


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("targets", nargs="+")
    ap.add_argument("--key-file", required=True)
    ap.add_argument("--gateway", default=GATEWAY)
    ap.add_argument("--miner")
    ap.add_argument("--max-usd", type=float, default=0.05, help="cap per call (default 0.05)")
    ap.add_argument("--max-total", type=float, default=0.50, help="cap for this run (default 0.50)")
    ap.add_argument("--client", help="a name for the app, sent as X-Client")
    a = ap.parse_args()
    c = MonadGatewayClient(a.key_file, a.gateway, a.max_usd, a.max_total, a.client)
    for t in a.targets:
        try:
            out = c.check(t, a.miner)
        except (GatewayRefused, OSError, ValueError) as e:
            out = {"target": t, "decision": None, "charged": False, "error": str(e)[:300]}
        print(json.dumps(out), flush=True)


if __name__ == "__main__":
    main()
