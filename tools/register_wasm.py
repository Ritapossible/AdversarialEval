#!/usr/bin/env python3
"""Register an evaluator adapter on Telegraph (Sepolia), signed locally with the burner key.

    python tools/register_wasm.py --package P.safetensors --url <wasmUrl> --runnable <wasmRunnableUrl>
    python tools/register_wasm.py ... --send      # really send: mint/approve the bond if needed, then register

Without --send nothing is signed or sent: it prints the plan and dry-runs registerWasm with
eth_call. The key is read from /root/.adversarialeval/burner.key (or BURNER_KEY_FILE) and is never
printed. Needs eth-account (which brings eth-abi and eth-utils).
"""
from __future__ import annotations

import argparse
import json
import os
import time
import urllib.request

from eth_abi import decode, encode
from eth_account import Account
from eth_utils import keccak

RPC = "https://ethereum-sepolia-rpc.publicnode.com"
CHAIN_ID = 11155111
DIAMOND = "0x72a70e949362670Bf8bceAd24eFC5b8f950aa08b"
BOND_TOKEN = "0xcc194e1a843B658526D0D5C431f670028582Ae17"  # open-mint test USDC, 6 decimals
BOND = 5_000_000  # $5


def rpc(method: str, params: list):
    req = urllib.request.Request(RPC, json.dumps({"jsonrpc": "2.0", "id": 1, "method": method, "params": params}).encode(),
                                 {"Content-Type": "application/json"})
    body = json.load(urllib.request.urlopen(req, timeout=60))
    if "error" in body:
        raise RuntimeError(f"{method}: {body['error']}")
    return body["result"]


def calldata(sig: str, types: list[str], args: list) -> str:
    return "0x" + (keccak(text=sig)[:4] + encode(types, args)).hex()


def call(to: str, data: str, sender: str | None = None) -> bytes:
    return bytes.fromhex(rpc("eth_call", [{"to": to, "data": data, **({"from": sender} if sender else {})}, "latest"])[2:])


def send(acct, to: str, data: str) -> dict:
    tx = {"to": to, "data": data, "from": acct.address, "chainId": CHAIN_ID, "value": 0,
          "nonce": int(rpc("eth_getTransactionCount", [acct.address, "pending"]), 16)}
    tx["gas"] = int(int(rpc("eth_estimateGas", [{k: (hex(v) if isinstance(v, int) else v) for k, v in tx.items() if k != "chainId"}]), 16) * 1.3)
    base = int(rpc("eth_getBlockByNumber", ["latest", False])["baseFeePerGas"], 16)
    tip = max(int(rpc("eth_maxPriorityFeePerGas", []), 16), 10**6)
    tx.update(maxPriorityFeePerGas=tip, maxFeePerGas=2 * base + tip, type=2)
    tx.pop("from")
    raw = acct.sign_transaction(tx).raw_transaction
    h = rpc("eth_sendRawTransaction", ["0x" + raw.hex()])
    print("  sent", h)
    for _ in range(120):
        r = rpc("eth_getTransactionReceipt", [h])
        if r:
            if r["status"] != "0x1":
                raise SystemExit(f"transaction {h} reverted")
            return r
        time.sleep(5)
    raise SystemExit(f"no receipt for {h} after 10 minutes")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--package", required=True)
    ap.add_argument("--url", required=True, help="immutable HTTPS URL of the package bytes (wasmUrl)")
    ap.add_argument("--runnable", required=True, help="public executor URL (wasmRunnableUrl)")
    ap.add_argument("--intent", default="SECURITY_REVIEW")
    ap.add_argument("--fee-address", help="payout address (default: the burner)")
    ap.add_argument("--send", action="store_true")
    a = ap.parse_args()

    key_file = os.environ.get("BURNER_KEY_FILE", "/root/.adversarialeval/burner.key")
    acct = Account.from_key(open(key_file).read().strip())
    fee = a.fee_address or acct.address
    data = open(a.package, "rb").read()
    wasm_hash = keccak(data)
    remote = urllib.request.urlopen(a.url, timeout=120).read()
    if keccak(remote) != wasm_hash:
        raise SystemExit("the bytes at --url differ from --package: refusing to register")

    bal = decode(["uint256"], call(BOND_TOKEN, calldata("balanceOf(address)", ["address"], [acct.address])))[0]
    allowance = decode(["uint256"], call(BOND_TOKEN, calldata("allowance(address,address)", ["address", "address"], [acct.address, DIAMOND])))[0]
    eth = int(rpc("eth_getBalance", [acct.address, "latest"]), 16) / 1e18
    print(f"author {acct.address} · ETH {eth:.6f} · bond token {bal / 1e6} · allowance {allowance / 1e6}")
    print(f"package {a.package} · {len(data)} bytes · keccak256 0x{wasm_hash.hex()} (matches --url)")
    print(f"intent {a.intent} · fee address {fee}\n  wasmUrl {a.url}\n  runnable {a.runnable}")

    reg = calldata("registerWasm(bytes32,string,string,address,string)", ["bytes32", "string", "string", "address", "string"],
                   [wasm_hash, a.url, a.intent, fee, a.runnable])
    if not a.send:
        print("\ndry run only (no --send): mint" if bal < BOND else "\ndry run only (no --send)",
              "· approve" if allowance < BOND else "", "· registerWasm")
        if allowance >= BOND:
            rid = decode(["uint256"], call(DIAMOND, reg, acct.address))[0]
            print("registerWasm eth_call OK: registration id would be", rid)
        else:
            print("registerWasm dry run needs the approval first; it runs with --send before the real call")
        return

    if bal < BOND:
        print("minting", (BOND - bal) / 1e6, "test USDC")
        send(acct, BOND_TOKEN, calldata("mint(address,uint256)", ["address", "uint256"], [acct.address, BOND - bal]))
    if allowance < BOND:
        print("approving the Diamond for", BOND / 1e6)
        send(acct, BOND_TOKEN, calldata("approve(address,uint256)", ["address", "uint256"], [DIAMOND, BOND]))
    rid = decode(["uint256"], call(DIAMOND, reg, acct.address))[0]
    print("dry run OK, registration id", rid, "· registering")
    r = send(acct, DIAMOND, reg)
    print(json.dumps({"registration_id": rid, "tx": r["transactionHash"], "block": int(r["blockNumber"], 16),
                      "wasm_hash": "0x" + wasm_hash.hex(), "wasm_url": a.url, "runnable": a.runnable,
                      "intent": a.intent, "fee_address": fee, "author": acct.address}, indent=1))


if __name__ == "__main__":
    main()
