#!/usr/bin/env python3
"""App 2 of the Monad gateway rule (amendment 2): the Telegraph Guard MCP server, over stdio as an
agent would run it, calling check_package_on_monad. Writes <out>/calls.ndjson for monad_reconcile.py.

    python bench/monad_mcp_run.py --out bench/out/monad/app2-mcp
"""
import argparse
import asyncio
import json
import os
import sys
import time
from pathlib import Path

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "bench"))
from monad_buy import KEY, account, balance  # noqa: E402

TARGETS = ["pkg:npm/@solana/web3.js@1.95.6", "jinja2==3.1.5", "lodash@99.0.0 (npm)"]


async def main(out: Path) -> None:
    out.mkdir(parents=True, exist_ok=True)
    buyer = account().address
    env = {**os.environ, "MONAD_BUYER_KEY_FILE": str(KEY), "MONAD_MAX_USD": "0.10"}
    params = StdioServerParameters(command=sys.executable, args=[str(ROOT / "integrations/telegraph_guard/server.py")], env=env)
    async with stdio_client(params) as (r, w):
        async with ClientSession(r, w) as s:
            await s.initialize()
            tools = [t.name for t in (await s.list_tools()).tools]
            print("tools:", tools)
            for t in TARGETS:
                before = balance(buyer)
                t0 = time.time()
                res = await s.call_tool("check_package_on_monad", {"target": t, "miner": "20260828"})
                reply = json.loads(res.content[0].text)
                time.sleep(4)
                rec = {"app": "telegraph-guard-mcp", "tool": "check_package_on_monad", "target": t,
                       "time_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), "seconds": round(time.time() - t0, 1),
                       "terms": {"amount": "20000"}, "reply": reply, "buyer_usdc_before": before,
                       "buyer_usdc_after": balance(buyer), "tools_listed": tools}
                print(f"{t}: {reply.get('decision')} charged={reply.get('charged')} {reply.get('monad_explorer')}")
                with open(out / "calls.ndjson", "a") as f:
                    f.write(json.dumps(rec) + "\n")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", type=Path, required=True)
    asyncio.run(main(ap.parse_args().out))
