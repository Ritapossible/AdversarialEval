#!/usr/bin/env python3
"""Start the MCP server over stdio, as an agent would, list its tools and call each one once.

    python integrations/telegraph_guard/smoke.py [--out run.json]

Costs about $0.03 to $0.06 of test USDC (three paid answers).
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

HERE = Path(__file__).resolve().parent
CALLS = [
    ("check_package", {"target": "pkg:npm/minimist@1.2.5"}),
    ("review_code", {"code": "Python/Flask: cur.execute(\"SELECT * FROM users WHERE name = '\" + request.args['name'] + \"'\")"}),
    ("ask_telegraph", {"intent": "CRYPTO_PRICE_USD", "params": {"symbol": "ETH"}}),
    ("telegraph_budget", {}),
]


async def main(out: Path | None) -> None:
    params = StdioServerParameters(command=sys.executable, args=[str(HERE / "server.py")], env=dict(os.environ))  # keeps ANJOMAN_API_KEY or the proxy
    record = {"at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), "calls": []}
    async with stdio_client(params) as (r, w):
        async with ClientSession(r, w) as s:
            await s.initialize()
            tools = await s.list_tools()
            record["tools"] = [t.name for t in tools.tools]
            print("tools:", record["tools"])
            for name, args in CALLS:
                t0 = time.time()
                res = await s.call_tool(name, args)
                text = res.content[0].text if res.content else ""
                try:
                    body = json.loads(text)
                except ValueError:
                    body = text
                record["calls"].append({"tool": name, "args": args, "seconds": round(time.time() - t0, 1), "result": body})
                print(f"\n== {name} ({time.time() - t0:.1f}s)\n{json.dumps(body, indent=1)[:1200]}")
    if out:
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(json.dumps(record, indent=1) + "\n")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", type=Path)
    asyncio.run(main(ap.parse_args().out))
