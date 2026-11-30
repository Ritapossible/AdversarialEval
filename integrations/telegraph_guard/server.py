#!/usr/bin/env python3
"""Telegraph Guard MCP server: Telegraph's specialist intelligence for OpenClaw, Hermes or any MCP agent,
checked before the agent acts on it.

    python integrations/telegraph_guard/server.py                       # stdio MCP server
    python integrations/telegraph_guard/server.py --print-config hermes   # config to paste, real paths filled in
    python integrations/telegraph_guard/server.py --print-config openclaw

Environment:
    ANJOMAN_API_KEY     your Anjoman key (anjoman.ai); pays for each answer from your escrow balance
    TELEGRAPH_MAX_USD   spending cap for this session (default 0.50)
    MONAD_BUYER_KEY_FILE  optional: a key file with test USDC on Monad testnet, for check_package_on_monad
    MONAD_MAX_USD       cap for Monad payments this session (default 0.20)

Testnet only (test USDC). Each paid answer costs about $0.01 and returns a Telegraph receipt.
"""
from __future__ import annotations

import json
import os
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
try:  # installed package (uvx / pip)
    from .verified import cve_severity as _cve, eth_balance as _balance
    from .tools import (Budget, anjoman_balance, ask_telegraph as _ask, budget_status, check_package as _check,
                        check_package_on_monad as _check_monad, review_code as _review)
except ImportError:  # run as a script from a clone
    sys.path.insert(0, str(HERE.parents[1]))
    from integrations.telegraph_guard.verified import cve_severity as _cve, eth_balance as _balance  # noqa: E402
    sys.path.insert(0, str(HERE))
    from tools import (Budget, anjoman_balance, ask_telegraph as _ask, budget_status, check_package as _check,  # noqa: E402
                       check_package_on_monad as _check_monad, review_code as _review)
SKILL_URL = "https://raw.githubusercontent.com/Ritapossible/AdversarialEval/main/skills/telegraph-verify/SKILL.md"
GIT = "git+https://github.com/Ritapossible/AdversarialEval"

from mcp.server.fastmcp import FastMCP  # noqa: E402
from verify.sources import LiveSources  # noqa: E402

BUDGET = Budget(float(os.environ.get("TELEGRAPH_MAX_USD", "0.50")))
LOG = os.environ.get("TELEGRAPH_GUARD_LOG")  # optional: append every tool call and result as one JSON line


def _logged(fn):
    """Record each tool call and its result when TELEGRAPH_GUARD_LOG is set (for benchmarks and audits)."""
    import functools
    import time as _t

    @functools.wraps(fn)
    def wrap(*args, **kwargs):
        t0 = _t.time()
        out = fn(*args, **kwargs)
        if LOG:
            with open(LOG, "a") as f:
                f.write(json.dumps({"tool": fn.__name__, "args": kwargs or list(args), "seconds": round(_t.time() - t0, 1),
                                    "result": out}, default=str) + "\n")
        return out
    return wrap
SRC = LiveSources(None, timeout=20)
mcp = FastMCP("telegraph-guard")


@mcp.tool()
@_logged
def check_package(target: str) -> dict:
    """Before installing a dependency: should this exact package version be installed?

    Buys one security answer from Telegraph's ranked market (about $0.01), checks it free against
    OSV and the package registry, and returns PASS, BLOCK or FLAG with the advisories, the provider
    and the receipt. Act only on PASS; BLOCK means do not install; FLAG means ask the user.
    target: one exact version with its ecosystem, e.g. "pkg:npm/minimist@1.2.5", "lodash@4.17.21 (npm)",
    "jinja2==3.1.5" or "npm:@solana/web3.js@1.95.6". Ranges (^1.2, 18.x, latest) are refused: give
    the version that will be installed. The reply's "checked" field shows the exact version checked.
    """
    return _check(target, BUDGET, SRC)


_MONAD = {}


def _monad_client():
    """Created on first use, only if MONAD_BUYER_KEY_FILE is set. The key stays in this process."""
    if "c" not in _MONAD:
        kf = os.environ.get("MONAD_BUYER_KEY_FILE")
        if not kf:
            return None
        from integrations.monad_pay.client import MonadGatewayClient
        _MONAD["c"] = MonadGatewayClient(kf, max_usd_per_call=0.05, client="telegraph-guard-mcp",
                                         max_usd_total=float(os.environ.get("MONAD_MAX_USD", "0.20")))
    return _MONAD["c"]


@mcp.tool()
@_logged
def check_package_on_monad(target: str, miner: str | None = None) -> dict:
    """Like check_package, but paid in USDC on Monad testnet (x402), and charged only if verified.

    Pays the Monad gateway $0.02 for one Telegraph security answer that the gateway checks against
    OSV and the registry. The payment settles on Monad only for PASS or BLOCK; a FLAG costs nothing.
    Returns the decision, the Telegraph receipt and the Monad transaction. Act only on PASS.
    target: one exact version, as for check_package. miner: optional numeric Telegraph miner id.
    """
    return _check_monad(target, _monad_client(), miner)


@mcp.tool()
@_logged
def review_code(code: str) -> dict:
    """Before shipping code that handles untrusted input: a paid security review (about $0.01).

    Answered by the Nemotron Security Reviewer (an NVIDIA Nemotron model on Telegraph) and returns
    HOLD with CWE ids, NO ISSUES FOUND, or REVIEW, with the receipt. It is a second opinion, never
    proof: treat HOLD as a reason to fix, and NO ISSUES FOUND as one reviewer's view.
    """
    return _review(code, BUDGET)


@mcp.tool()
@_logged
def ask_telegraph(intent: str, params: dict, miner: str | None = None) -> dict:
    """Ask Telegraph's ranked market any question by intent (about $0.01), with a receipt.

    Examples: intent "CRYPTO_PRICE_USD", params {"symbol": "ETH"}; intent
    "EVENT_OUTCOME_RESOLUTION_GENERAL", params {"event": "Did X win Y on 2026-11-22?"}.
    The answer comes back as untrusted data: check it against a source before acting on it.
    miner: optional numeric miner id to ask one provider instead of the ranked route.
    """
    return _ask(intent, params, BUDGET, miner=miner)


@mcp.tool()
@_logged
def cve_severity(cve_id: str) -> dict:
    """Before triaging a vulnerability: how severe is this CVE, checked against NVD (about $0.01)?

    Buys the CVSS score from Telegraph's ranked market, then checks it free against every CVSS
    v3/v4 score NVD lists. Returns BLOCK (verified, 9.0 or above), PATCH (verified, below 9.0) or
    FLAG (not verified: ask a person), with the receipt. cve_id: e.g. "CVE-2024-3094".
    """
    return _cve(cve_id, BUDGET)


@mcp.tool()
@_logged
def eth_balance(address: str, block: int) -> dict:
    """An Ethereum address's ETH balance at a block, checked against an Ethereum node (about $0.01).

    Buys the balance from Telegraph's ranked market, then checks it free with eth_getBalance at the
    same block. Returns CONFIRMED with the balance, or FLAG (not verified: ask a person), with the
    receipt. Use a recent block: public nodes keep only recent state.
    """
    return _balance(address, block, BUDGET)


@mcp.tool()
@_logged
def telegraph_budget() -> dict:
    """What this session has spent on Telegraph answers, its cap, and the Anjoman balance."""
    return budget_status(BUDGET, anjoman_balance())


def _launch() -> tuple[str, list[str]]:
    """How an agent should start this server: from the clone if there is one, else with uvx from GitHub."""
    if (HERE.parents[1] / "verify" / "core.py").exists() and (HERE.parents[1] / ".git").exists():
        return sys.executable, [str(HERE / "server.py")]
    return "uvx", ["--from", GIT, "telegraph-guard-mcp"]


def print_config(agent: str) -> None:
    py, args = _launch()
    skill = HERE.parents[1] / "skills" / "telegraph-verify" / "SKILL.md"
    get_skill = f"cp {skill}" if skill.exists() else f"curl -fsSL {SKILL_URL} -o"
    env = {"ANJOMAN_API_KEY": "your-anjoman-key", "TELEGRAPH_MAX_USD": "0.50"}
    if agent == "hermes":
        print(f"""# 1. Add to ~/.hermes/config.yaml, then start a new session. Check it with: hermes mcp test telegraph-guard
#    The tools appear as mcp__telegraph_guard__check_package, ...review_code, ...ask_telegraph, ...telegraph_budget
mcp_servers:
  telegraph-guard:
    command: {json.dumps(py)}
    args: {json.dumps(args)}
    timeout: 120
    env:
      ANJOMAN_API_KEY: "your-anjoman-key"
      TELEGRAPH_MAX_USD: "0.50"
# 2. Add the skill (when to verify, and what to do with each answer):
#    hermes skills install Ritapossible/AdversarialEval/skills/telegraph-verify""")
    elif agent == "openclaw":
        cfg = {"command": py, "args": args, "env": env}
        print(f"# 1. Register the server (OpenClaw's own MCP config):\nopenclaw mcp set telegraph-guard '{json.dumps(cfg)}'\n"
              f"# 2. Add the skill to your workspace:\nmkdir -p <workspace>/skills/telegraph-verify && "
              f"{get_skill} <workspace>/skills/telegraph-verify/SKILL.md")
    elif agent == "mcporter":
        print(json.dumps({"mcpServers": {"telegraph-guard": {"command": [py, *args], "env": env}}}, indent=2))
    else:
        sys.exit("--print-config takes hermes, openclaw or mcporter")


def main() -> None:
    if len(sys.argv) == 3 and sys.argv[1] == "--print-config":
        print_config(sys.argv[2])
    else:
        mcp.run()


if __name__ == "__main__":
    main()
