#!/usr/bin/env python3
"""Check every Monad payment of a gateway run against Monad testnet itself.

    python bench/monad_reconcile.py bench/out/monad/run2

For each call in <run>/calls.ndjson: a charged call must have a transaction that succeeded on Monad
testnet and moved exactly the price in USDC from the buyer to the gateway; an uncharged call must
have moved no USDC (balance before = after). Calls without per-call balances (the Mind connector)
are checked by their transactions, and the run's total balance change is checked separately. Writes <run>/onchain.json and prints the totals.
"""
from __future__ import annotations

import json
import sys
import urllib.request
from pathlib import Path

RPC = "https://testnet-rpc.monad.xyz"
USDC = "0x534b2f3a21130d7a60830c2df862319e593943a3"
TRANSFER = "0xddf252ad1be2c89b69c2b068fc378daa952ba7f163c4a11628f55a4df523b3ef"  # public-constant: keccak("Transfer(address,address,uint256)")
PAY_TO = "0xa0c8e08b6911f034b1bff4770668033097096c1c"


def rpc(method: str, params: list):
    body = json.dumps({"jsonrpc": "2.0", "id": 1, "method": method, "params": params}).encode()
    r = urllib.request.Request(RPC, data=body, headers={"Content-Type": "application/json",
                                                       "User-Agent": "adversarialeval-reconcile/1.0"})
    with urllib.request.urlopen(r, timeout=30) as resp:
        return json.loads(resp.read())["result"]


def main() -> None:
    run = Path(sys.argv[1])
    rows, ok, total = [], True, 0
    for line in open(run / "calls.ndjson"):
        c = json.loads(line)
        reply = c.get("reply") or {}
        per_call = "buyer_usdc_before" in c and "buyer_usdc_after" in c
        moved = c["buyer_usdc_before"] - c["buyer_usdc_after"] if per_call else None
        row = {"call": c.get("target") or c.get("negative"), "charged": bool(reply.get("charged")),
               "balance_moved_usdc": moved / 1e6 if per_call else None}
        tx = reply.get("monad_tx")
        if row["charged"]:
            rc = rpc("eth_getTransactionReceipt", [tx])
            transfers = [lg for lg in rc["logs"] if lg["address"].lower() == USDC and lg["topics"][0] == TRANSFER]
            amounts = [(("0x" + lg["topics"][1][-40:]), ("0x" + lg["topics"][2][-40:]), int(lg["data"], 16))
                       for lg in transfers]
            good = (rc["status"] == "0x1" and len(amounts) == 1 and amounts[0][1] == PAY_TO
                    and amounts[0][2] == int(c["terms"]["amount"]) and (not per_call or moved == int(c["terms"]["amount"])))
            row.update(tx=tx, block=int(rc["blockNumber"], 16), status=rc["status"],
                       transfer={"from": amounts[0][0], "to": amounts[0][1], "usdc": amounts[0][2] / 1e6} if amounts else None,
                       confirmed=good)
            total += amounts[0][2] if good else 0
        else:
            row["confirmed"] = moved == 0 if per_call else None  # checked by the run's total balance instead
        ok &= row["confirmed"] is not False
        rows.append(row)
    bal = run / "balance.json"  # a run-level balance, for calls without per-call balances
    if bal.exists():
        b = json.loads(bal.read_text())
        run_moved = b["buyer_usdc_before"] - b["buyer_usdc_after"]
        ok &= run_moved == total
        rows.append({"call": "run balance", "charged": None, "balance_moved_usdc": run_moved / 1e6,
                     "confirmed": run_moved == total, "note": "the run's balance change equals the charged transfers"})
    out = {"run": str(run), "rpc": RPC, "all_confirmed": ok, "charged_usdc_onchain": total / 1e6, "calls": rows}
    (run / "onchain.json").write_text(json.dumps(out, indent=2) + "\n")
    for r in rows:
        mv = "n/a" if r["balance_moved_usdc"] is None else f"{r['balance_moved_usdc']:.2f}"
        print(f"{r['call']:34} charged={r['charged']!s:5} moved={mv} confirmed={r['confirmed']}")
    if bal.exists():
        print(f"run balance moved ${run_moved / 1e6:.2f}, charged transfers ${total / 1e6:.2f}")
    print(f"all confirmed: {ok}; ${total / 1e6:.2f} moved on Monad")


if __name__ == "__main__":
    main()
