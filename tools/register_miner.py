#!/usr/bin/env python3
"""Register a miner on Telegraph (Sepolia), signed locally. Defaults: the Nemotron Security Reviewer.

    python tools/register_miner.py --yaml-url <pinned raw URL> --local my-miner.yaml --intents MY_INTENT \
        --health-url https://my-host/health --key-file ~/.my.key            # any NIM-backed miner, dry run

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
    # reusable for any NIM-backed (or other) miner; the defaults register the Nemotron Security Reviewer
    ap.add_argument("--local", type=Path, default=LOCAL, help="the local copy of the hosted YAML, checked byte for byte")
    ap.add_argument("--intents", default=",".join(INTENTS), help="comma-separated intent ids the miner serves")
    ap.add_argument("--health-url", default="https://adversarialeval.vercel.app/api/miner",
                    help="GET endpoint that must report model_configured: true; empty to skip")
    ap.add_argument("--key-file", default="/root/.adversarialeval/burner.key", help="the registering key, read locally")
    a = ap.parse_args()
    if "raw.githubusercontent.com" in a.yaml_url and not any(len(p) == 40 for p in a.yaml_url.split("/")):
        raise SystemExit("pin the YAML URL to a full commit sha so the bytes behind the hash can't change")

    intents = [i.strip() for i in a.intents.split(",") if i.strip()]
    acct = Account.from_key(open(a.key_file).read().strip())
    fee = a.fee_address or acct.address
    hosted = urllib.request.urlopen(a.yaml_url, timeout=60).read()
    h = hashlib.sha256(hosted).digest()
    if h != hashlib.sha256(a.local.read_bytes()).digest():
        raise SystemExit(f"the hosted YAML differs from {a.local}: refusing")
    if a.health_url:
        with urllib.request.urlopen(a.health_url, timeout=30) as r:
            health = json.loads(r.read())
        if not health.get("model_configured"):
            raise SystemExit("the live miner has no model configured (e.g. set NVIDIA_API_KEY for its NIM) first")

    bal = decode(["uint256"], call(BOND_TOKEN, calldata("balanceOf(address)", ["address"], [acct.address])))[0]
    allowance = decode(["uint256"], call(BOND_TOKEN, calldata("allowance(address,address)", ["address", "address"], [acct.address, DIAMOND])))[0]
    print(f"author {acct.address} · bond token {bal / 1e6} · allowance {allowance / 1e6}")
    print(f"yaml {a.yaml_url}\nsha256 0x{h.hex()} (matches the local file) · fee address {fee} · intents {intents}")
    reg = calldata("registerMiner(string,bytes32,address,uint256,string[])", ["string", "bytes32", "address", "uint256", "string[]"],
                   [a.yaml_url, h, fee, MIN_PRICE, intents])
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
                      "intents": intents, "min_price_usdc": MIN_PRICE}, indent=1))
    print(f"check: curl -s https://devnode.telegraphprotocol.com/api/miners/{rid}")


if __name__ == "__main__":
    main()
