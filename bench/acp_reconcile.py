#!/usr/bin/env python3
"""List every USDC transfer in or out of the two ACP agent wallets on Base, from the chain itself.

    python bench/acp_reconcile.py bench/out/acp/run2 [--blocks 6000]

Writes <run>/onchain-transfers.json: each transfer (block, tx, from, to, amount) and the net movement
per wallet, so the run's payments, refunds and ACP fees can be checked against the job records.
"""
import argparse
import json
import time
import urllib.request
from pathlib import Path

RPCS = ["https://base-rpc.publicnode.com", "https://base.llamarpc.com", "https://mainnet.base.org"]
USDC = "0x833589fcd6edb6e08f4c7c32d4f71b54bda02913"
TRANSFER = "0xddf252ad1be2c89b69c2b068fc378daa952ba7f163c4a11628f55a4df523b3ef"  # public-constant: keccak("Transfer(address,address,uint256)")
WALLETS = {"0x9bb3b685ab51bad2bba2cb17271ba5b0f44a0e8a": "buyer", "0x21256f9beba0d6ff2d8d763b75bcec7e46a07eab": "seller"}


def rpc(method, params):
    last = None
    for url in RPCS:
        for attempt in range(3):
            try:
                req = urllib.request.Request(url, data=json.dumps({"jsonrpc": "2.0", "id": 1, "method": method,
                                                                   "params": params}).encode(),
                                             headers={"content-type": "application/json", "User-Agent": "acp-reconcile"})
                body = json.loads(urllib.request.urlopen(req, timeout=40).read())
                if "error" in body:
                    raise RuntimeError(body["error"])
                return body["result"], url
            except Exception as e:  # noqa: BLE001  try the next attempt or endpoint
                last = e
                time.sleep(2 + attempt * 3)
    raise RuntimeError(f"all RPCs failed: {last}")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("run", type=Path)
    ap.add_argument("--blocks", type=int, default=6000)
    a = ap.parse_args()
    head_hex, _ = rpc("eth_blockNumber", [])
    head = int(head_hex, 16)
    found, used = {}, set()
    for wallet in WALLETS:
        pad = "0x" + "0" * 24 + wallet[2:]
        for topics in ([TRANSFER, pad], [TRANSFER, None, pad]):
            start = head - a.blocks
            while start <= head:
                end = min(start + 1999, head)
                logs, url = rpc("eth_getLogs", [{"address": USDC, "fromBlock": hex(start), "toBlock": hex(end),
                                                 "topics": topics}])
                used.add(url)
                for lg in logs:
                    found[(lg["transactionHash"], lg["logIndex"])] = lg
                start = end + 1
                time.sleep(0.5)
    rows, net = [], {name: 0 for name in WALLETS.values()}
    for lg in sorted(found.values(), key=lambda x: (int(x["blockNumber"], 16), int(x["logIndex"], 16))):
        f, t, v = "0x" + lg["topics"][1][-40:], "0x" + lg["topics"][2][-40:], int(lg["data"], 16)
        rows.append({"block": int(lg["blockNumber"], 16), "tx": lg["transactionHash"], "from": WALLETS.get(f, f),
                     "to": WALLETS.get(t, t), "usdc": v / 1e6})
        if f in WALLETS:
            net[WALLETS[f]] -= v
        if t in WALLETS:
            net[WALLETS[t]] += v
    out = {"rpc": sorted(used), "usdc_contract": USDC, "from_block": head - a.blocks, "to_block": head,
           "transfers": rows, "net_usdc": {k: v / 1e6 for k, v in net.items()}}
    (a.run / "onchain-transfers.json").write_text(json.dumps(out, indent=1) + "\n")
    for r in rows:
        print(r["block"], r["tx"][:12], f"{r['from'][:12]:>12} -> {r['to'][:12]:<12}", r["usdc"])
    print("net:", out["net_usdc"])


if __name__ == "__main__":
    main()
