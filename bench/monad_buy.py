#!/usr/bin/env python3
"""Buy checked Telegraph answers through the Monad gateway, as an x402 v2 buyer on Monad testnet.

    python bench/monad_buy.py --address                       # print the buyer address (never the key)
    python bench/monad_buy.py --balance                       # the buyer's test USDC on Monad testnet
    python bench/monad_buy.py --out bench/out/monad/run1 pkg:npm/minimist@1.2.5 ...
        [--url https://adversarialeval.vercel.app/api/monad] [--max-usd 0.20]

Signs an EIP-3009 transferWithAuthorization for exactly the price the gateway asks, locally, with
the buyer burner in /root/.adversarialeval/monad-buyer.key (created on first use, never printed).
The facilitator submits it and pays the gas, so the buyer needs test USDC only. Every call is
written to <out>/calls.ndjson with the 402 terms, the reply and the buyer's balance before and after.
"""
from __future__ import annotations

import argparse
import base64
import json
import os
import secrets
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

from eth_account import Account
from eth_account.messages import encode_typed_data

KEY = Path("/root/.adversarialeval/monad-buyer.key")
RPC = "https://testnet-rpc.monad.xyz"
USDC = "0x534b2f3A21130d7a60830c2Df862319e593943A3"
CHAIN_ID = 10143
UA = {"User-Agent": "adversarialeval-monad-buyer/1.0"}


def account():
    if not KEY.exists():
        KEY.parent.mkdir(parents=True, exist_ok=True)
        KEY.write_text("0x" + secrets.token_hex(32))
        os.chmod(KEY, 0o600)
    return Account.from_key(KEY.read_text().strip())


def balance(addr: str) -> int:
    data = "0x70a08231" + addr[2:].lower().rjust(64, "0")
    body = json.dumps({"jsonrpc": "2.0", "id": 1, "method": "eth_call",
                       "params": [{"to": USDC, "data": data}, "latest"]}).encode()
    r = urllib.request.Request(RPC, data=body, headers={"Content-Type": "application/json", **UA})
    with urllib.request.urlopen(r, timeout=20) as resp:
        return int(json.loads(resp.read())["result"], 16)


def post(url: str, body: dict, headers: dict | None = None, timeout: int = 90):
    r = urllib.request.Request(url, data=json.dumps(body).encode(), method="POST",
                               headers={"Content-Type": "application/json", **UA, **(headers or {})})
    try:
        with urllib.request.urlopen(r, timeout=timeout) as resp:
            return resp.status, {k.lower(): v for k, v in resp.headers.items()}, json.loads(resp.read() or b"{}")
    except urllib.error.HTTPError as e:
        raw = e.read()
        try:
            return e.code, {k.lower(): v for k, v in e.headers.items()}, json.loads(raw or b"{}")
        except ValueError:
            return e.code, {}, {"raw": raw[:300].decode(errors="replace")}


def sign(acct, req: dict, resource: dict) -> str:
    now = int(time.time())
    auth = {"from": acct.address, "to": req["payTo"], "value": int(req["amount"]), "validAfter": now - 60,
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
    sig = acct.sign_message(encode_typed_data(full_message=typed)).signature.hex()
    payload = {"x402Version": 2, "resource": resource, "accepted": req,
               "payload": {"signature": sig if sig.startswith("0x") else "0x" + sig,
                           "authorization": {k: str(v) for k, v in auth.items()}}}
    return base64.b64encode(json.dumps(payload, separators=(",", ":")).encode()).decode()


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("targets", nargs="*")
    ap.add_argument("--url", default="https://adversarialeval.vercel.app/api/monad")
    ap.add_argument("--out")
    ap.add_argument("--miner", help="ask one named Telegraph miner instead of the ranked route")
    ap.add_argument("--negative", action="store_true",
                    help="after the targets: an underpaid payment, then a replay of the last settled payment")
    ap.add_argument("--max-usd", type=float, default=0.20)
    ap.add_argument("--address", action="store_true")
    ap.add_argument("--balance", action="store_true")
    a = ap.parse_args()
    acct = account()
    if a.address:
        return print(acct.address)
    if a.balance:
        return print(f"{acct.address} {balance(acct.address) / 1e6:.6f} USDC (Monad testnet)")
    if not a.out or not a.targets:
        sys.exit("give --out and at least one target")
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    spent = 0.0
    extra = {"miner": a.miner} if a.miner else {}
    last = None
    for t in a.targets:
        s, h, pr = post(a.url, {"target": t, **extra})
        rec = {"target": t, "first_status": s, "time_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())}
        if s != 402:
            rec["reply"] = pr
            print(t, "expected 402, got", s, pr)
        else:
            req = pr["accepts"][0]
            price = int(req["amount"]) / 1e6
            if req["network"] != f"eip155:{CHAIN_ID}" or req["asset"].lower() != USDC.lower() or spent + price > a.max_usd + 1e-9:
                sys.exit(f"refusing to pay: terms {req} or cap {a.max_usd} reached")
            before = balance(acct.address)
            t0 = time.time()
            sig = sign(acct, req, pr["resource"])
            s2, h2, body = post(a.url, {"target": t, **extra}, {"PAYMENT-SIGNATURE": sig})
            if body.get("charged"):
                last = (t, sig)
            rec.update(terms=req, status=s2, seconds=round(time.time() - t0, 1), reply=body,
                       payment_response=json.loads(base64.b64decode(h2.get("payment-response", "e30="))),
                       buyer_usdc_before=before)
            time.sleep(4)
            rec["buyer_usdc_after"] = balance(acct.address)
            if body.get("charged"):
                spent += price
            print(f"{t}: {s2} {body.get('decision')} charged={body.get('charged')} "
                  f"tx={body.get('monad_tx')} {rec['seconds']}s")
        with open(out / "calls.ndjson", "a") as f:
            f.write(json.dumps(rec) + "\n")
    if a.negative:
        t = a.targets[0]
        s, h, pr = post(a.url, {"target": t, **extra})
        cheap = dict(pr["accepts"][0], amount="10000")
        tests = [("underpaid", sign(acct, cheap, pr["resource"]))]
        if last:
            tests.append(("replay", last[1]))
        for name, sig in tests:
            before = balance(acct.address)
            s2, h2, body = post(a.url, {"target": last[0] if name == "replay" else t, **extra}, {"PAYMENT-SIGNATURE": sig})
            time.sleep(4)
            rec = {"negative": name, "status": s2, "reply": body, "buyer_usdc_before": before,
                   "buyer_usdc_after": balance(acct.address), "time_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())}
            print(name, s2, body.get("error"), "moved", rec["buyer_usdc_before"] - rec["buyer_usdc_after"])
            with open(out / "calls.ndjson", "a") as f:
                f.write(json.dumps(rec) + "\n")
    print(f"charged ${spent:.2f} in total")


if __name__ == "__main__":
    main()
