#!/usr/bin/env python3
"""Register the Nemotron Security Reviewer miner on Telegraph (Sepolia), signed locally with the burner.

    python tools/register_miner.py --yaml-url <raw URL pinned to a commit>            # dry run
    python tools/register_miner.py --yaml-url <...> --send                            # approve the bond, register

registerMiner(yamlUrl, yamlHash, feeAddress, minPriceUsdc, supportedIntents) on the Diamond. The
YAML hash is SHA-256 of the hosted bytes (not keccak256), checked against the local file first.
The bond is $1 test USDC for one intent, returned on deregistration. Without --send nothing is
signed or sent. Needs eth-account.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
import urllib.request
from pathlib import Path

from eth_abi import decode
from eth_account import Account

sys.path.insert(0, str(Path(__file__).resolve().parent))
from register_wasm import BOND_TOKEN, DIAMOND, calldata, call, rpc, send  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
LOCAL = ROOT / "miner" / "nemotron-security-reviewer.yaml"
INTENTS = ["SECURITY_REVIEW_GENERAL"]
MIN_PRICE = 10_000  # $0.01, the protocol floor
BOND = 1_000_000    # $1 for the first intent


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--yaml-url", required=True, help="raw.githubusercontent.com URL pinned to a commit")
    ap.add_argument("--fee-address", help="payout address (default: the burner)")
    ap.add_argument("--send", action="store_true")
    a = ap.parse_args()
    if "raw.githubusercontent.com" in a.yaml_url and not any(len(p) == 40 for p in a.yaml_url.split("/")):
        raise SystemExit("pin the YAML URL to a full commit sha so the bytes behind the hash can't change")

    acct = Account.from_key(open("/root/.adversarialeval/burner.key").read().strip())
    fee = a.fee_address or acct.address
    hosted = urllib.request.urlopen(a.yaml_url, timeout=60).read()
    h = hashlib.sha256(hosted).digest()
    if h != hashlib.sha256(LOCAL.read_bytes()).digest():
        raise SystemExit("the hosted YAML differs from miner/nemotron-security-reviewer.yaml: refusing")
    with urllib.request.urlopen("https://adversarialeval.vercel.app/api/miner", timeout=30) as r:
        health = json.loads(r.read())
    if not health.get("model_configured"):
        raise SystemExit("the live miner has no model configured: set NVIDIA_API_KEY in Vercel first")

    bal = decode(["uint256"], call(BOND_TOKEN, calldata("balanceOf(address)", ["address"], [acct.address])))[0]
    allowance = decode(["uint256"], call(BOND_TOKEN, calldata("allowance(address,address)", ["address", "address"], [acct.address, DIAMOND])))[0]
    print(f"author {acct.address} · bond token {bal / 1e6} · allowance {allowance / 1e6}")
    print(f"yaml {a.yaml_url}\nsha256 0x{h.hex()} (matches the local file) · fee address {fee} · intents {INTENTS}")
    reg = calldata("registerMiner(string,bytes32,address,uint256,string[])", ["string", "bytes32", "address", "uint256", "string[]"],
                   [a.yaml_url, h, fee, MIN_PRICE, INTENTS])
    if allowance >= BOND:
        rid = decode(["uint256"], call(DIAMOND, reg, acct.address))[0]
        print("registerMiner simulated OK: registration id would be", rid)
    if not a.send:
        print("dry run only (no --send)" + ("; the bond approval comes first with --send" if allowance < BOND else ""))
        return
    if bal < BOND:
        print("minting", (BOND - bal) / 1e6, "test USDC")
        send(acct, BOND_TOKEN, calldata("mint(address,uint256)", ["address", "uint256"], [acct.address, BOND - bal]))
    if allowance < BOND:
        print("approving the Diamond for", BOND / 1e6)
        send(acct, BOND_TOKEN, calldata("approve(address,uint256)", ["address", "uint256"], [DIAMOND, BOND]))
    rid = decode(["uint256"], call(DIAMOND, reg, acct.address))[0]
    print("simulated OK, registration id", rid, "· registering")
    r = send(acct, DIAMOND, reg)
    print(json.dumps({"registration_id": rid, "tx": r["transactionHash"], "block": int(r["blockNumber"], 16),
                      "yaml_url": a.yaml_url, "yaml_sha256": "0x" + h.hex(), "fee_address": fee,
                      "intents": INTENTS, "min_price_usdc": MIN_PRICE}, indent=1))
    print(f"check: curl -s https://devnode.telegraphprotocol.com/api/miners/{rid}")


if __name__ == "__main__":
    main()
