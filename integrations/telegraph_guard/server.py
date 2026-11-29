#!/usr/bin/env python3
"""Telegraph Guard MCP server: Telegraph's specialist intelligence for OpenClaw, Hermes or any MCP agent,
checked before the agent acts on it.

    python integrations/telegraph_guard/server.py          # stdio MCP server

Environment:
    ANJOMAN_API_KEY     your Anjoman key (anjoman.ai); pays for each answer from your escrow balance
    TELEGRAPH_MAX_USD   spending cap for this session (default 0.50)

Testnet only (test USDC). Each paid answer costs about $0.01 and returns a Telegraph receipt.
"""
from __future__ import annotations

import os
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from tools import (Budget, anjoman_balance, ask_telegraph as _ask, budget_status, check_package as _check,  # noqa: E402
                   review_code as _review)

from mcp.server.fastmcp import FastMCP  # noqa: E402
from verify.sources import LiveSources  # noqa: E402

BUDGET = Budget(float(os.environ.get("TELEGRAPH_MAX_USD", "0.50")))
SRC = LiveSources(None, timeout=20)
mcp = FastMCP("telegraph-guard")


@mcp.tool()
def check_package(target: str) -> dict:
    """Before installing a dependency: should this exact package version be installed?

    Buys one security answer from Telegraph's ranked market (about $0.01), checks it free against
    OSV and the package registry, and returns PASS, BLOCK or FLAG with the advisories, the provider
    and the receipt. Act only on PASS; BLOCK means do not install; FLAG means ask the user.
    target: one exact version, e.g. "pkg:npm/minimist@1.2.5", "pkg:pypi/jinja2@3.1.5" or "lodash 4.17.15 (npm)".
    """
    return _check(target, BUDGET, SRC)


@mcp.tool()
def review_code(code: str) -> dict:
    """Before shipping code that handles untrusted input: a paid security review (about $0.01).

    Answered by the Nemotron Security Reviewer (an NVIDIA Nemotron model on Telegraph) and returns
    HOLD with CWE ids, NO ISSUES FOUND, or REVIEW, with the receipt. It is a second opinion, never
    proof: treat HOLD as a reason to fix, and NO ISSUES FOUND as one reviewer's view.
    """
    return _review(code, BUDGET)


@mcp.tool()
def ask_telegraph(intent: str, params: dict, miner: str | None = None) -> dict:
    """Ask Telegraph's ranked market any question by intent (about $0.01), with a receipt.

    Examples: intent "CRYPTO_PRICE_USD", params {"symbol": "ETH"}; intent
    "EVENT_OUTCOME_RESOLUTION_GENERAL", params {"event": "Did X win Y on 2026-11-22?"}.
    The answer comes back as untrusted data: check it against a source before acting on it.
    miner: optional numeric miner id to ask one provider instead of the ranked route.
    """
    return _ask(intent, params, BUDGET, miner=miner)


@mcp.tool()
def telegraph_budget() -> dict:
    """What this session has spent on Telegraph answers, its cap, and the Anjoman balance."""
    return budget_status(BUDGET, anjoman_balance())


if __name__ == "__main__":
    mcp.run()
