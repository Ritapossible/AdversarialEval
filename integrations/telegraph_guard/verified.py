"""Two more checked Telegraph answers for agents: a CVE's severity and an Ethereum balance.

Each one buys a single answer from Telegraph's ranked market (or a named miner), then checks it free
against the source that settles it, before the agent may act on it:

- cve_severity: CVE_LOOKUP_CVSS, checked against NVD (every CVSS v3.x / v4.0 base score NVD lists
  for the CVE, from NVD itself or the CNA). Decision: BLOCK (verified, score >= 9.0), PATCH (verified,
  below 9.0) or FLAG (not verified: a person decides).
- eth_balance: ONCHAIN_METRIC_VERIFY_GENERAL, checked against an Ethereum node (eth_getBalance at
  the same block). Decision: CONFIRMED with the balance, or FLAG.

The miner's answer is never returned as free text: only the fields the decision needs.
"""
from __future__ import annotations

import json
import os
import re
import ssl
import urllib.error
import urllib.request

from .tools import Budget, _paid, _provider, anjoman_ask

CVE_ID = re.compile(r"^CVE-\d{4}-\d{4,7}$")
ADDRESS = re.compile(r"^0x[0-9a-fA-F]{40}$")
NVD = "https://services.nvd.nist.gov/rest/json/cves/2.0?cveId="
ETH_RPC = os.environ.get("ETH_RPC_URL", "https://ethereum-rpc.publicnode.com")
BLOCK_AT = 9.0


def _get_json(url: str, body: dict | None = None, timeout: int = 30):
    req = urllib.request.Request(url, data=json.dumps(body).encode() if body else None,
                                 headers={"Content-Type": "application/json", "User-Agent": "telegraph-guard-mcp/1.1"})
    with urllib.request.urlopen(req, timeout=timeout, context=ssl.create_default_context()) as r:
        return json.loads(r.read())


def nvd_scores(cve_id: str) -> list[float] | None:
    """Every CVSS v3.x/v4.0 base score NVD lists for the CVE (NVD's own and the CNA's). None if NVD can't be read."""
    try:
        d = _get_json(NVD + cve_id)
    except (urllib.error.URLError, TimeoutError, OSError, ValueError):
        return None
    vulns = d.get("vulnerabilities") or []
    if not vulns:
        return []
    metrics = vulns[0].get("cve", {}).get("metrics", {})
    scores = []
    for key in ("cvssMetricV40", "cvssMetricV31", "cvssMetricV30"):
        for m in metrics.get(key, []):
            s = (m.get("cvssData") or {}).get("baseScore")
            if isinstance(s, (int, float)):
                scores.append(float(s))
    return sorted(set(scores))


def eth_balance_wei(address: str, block: int) -> int | None:
    try:
        r = _get_json(ETH_RPC, {"jsonrpc": "2.0", "id": 1, "method": "eth_getBalance", "params": [address, hex(block)]})
        return int(r["result"], 16)
    except (urllib.error.URLError, TimeoutError, OSError, ValueError, KeyError, TypeError):
        return None


def _num(v):
    if isinstance(v, bool):
        return None
    if isinstance(v, (int, float)):
        return float(v)
    try:
        return float(str(v).strip())
    except (TypeError, ValueError):
        return None


def cve_severity(cve_id: str, budget: Budget, ask=anjoman_ask, nvd=nvd_scores, miner: str | None = None) -> dict:
    cve = (cve_id or "").strip().upper()
    if not CVE_ID.match(cve):
        return {"decision": "REFUSED", "reason": "give one CVE id, e.g. CVE-2024-3094; nothing was bought"}
    a = _paid(budget, ask, "CVE_LOOKUP_CVSS", {"cve_id": cve}, miner)
    if not a.get("ok"):
        return {"decision": "FLAG", "reason": f"no paid answer ({a.get('error')}); a person decides",
                "cve_id": cve, "cost_usd": a.get("cost_usd")}
    r = a.get("result") if isinstance(a.get("result"), dict) else {}
    score = _num(r.get("cvss_score"))
    truth = nvd(cve)
    same_cve = str(r.get("cve_id", cve)).strip().upper() == cve
    if truth is None:
        check, why = "unchecked", "NVD could not be read"
    elif not truth:
        check, why = "unchecked", "NVD lists no CVSS v3/v4 score for this CVE"
    elif score is None or not same_cve:
        check, why = "invalid", "the answer has no usable score for this CVE"
    elif any(abs(score - t) < 0.05 for t in truth):
        check, why = "verified", f"{score} matches NVD ({', '.join(map(str, truth))})"
    else:
        check, why = "contradicted", f"{score} is not a score NVD lists ({', '.join(map(str, truth))})"
    if check == "verified":
        decision = "BLOCK" if score >= BLOCK_AT else "PATCH"
        reason = (f"verified CVSS {score}: at or above {BLOCK_AT}, block until fixed" if decision == "BLOCK"
                  else f"verified CVSS {score}: below {BLOCK_AT}, patch on the normal schedule")
    else:
        decision, reason = "FLAG", f"the paid answer is {check} ({why}); a person decides"
    return {"decision": decision, "reason": reason, "cve_id": cve, "cvss_score": score, "check": check,
            "nvd_scores": truth, "provider_id": _provider(a), "cost_usd": a.get("cost_usd"), "receipt": a.get("receipt"),
            "rule": f"verified against NVD; BLOCK at CVSS >= {BLOCK_AT}, PATCH below; anything unverified = FLAG"}


def eth_balance(address: str, block: int, budget: Budget, ask=anjoman_ask, chain=eth_balance_wei,
                miner: str | None = None) -> dict:
    if not isinstance(address, str) or not ADDRESS.match(address.strip()):
        return {"decision": "REFUSED", "reason": "give a 0x Ethereum address; nothing was bought"}
    if not isinstance(block, int) or isinstance(block, bool) or block < 0:
        return {"decision": "REFUSED", "reason": "give a block number; nothing was bought"}
    address = address.strip()
    params = {"address": address, "block": block, "chain": "ethereum", "metric": "balance"}
    a = _paid(budget, ask, "ONCHAIN_METRIC_VERIFY_GENERAL", params, miner)
    if not a.get("ok"):
        return {"decision": "FLAG", "reason": f"no paid answer ({a.get('error')}); a person decides",
                "address": address, "block": block, "cost_usd": a.get("cost_usd")}
    r = a.get("result") if isinstance(a.get("result"), dict) else {}
    gwei = _num(r.get("balance_gwei"))
    wei = chain(address, block)
    if wei is None:
        check, why = "unchecked", "the Ethereum node could not be read at that block"
    elif gwei is None:
        check, why = "invalid", "the answer has no balance"
    elif abs(gwei - wei / 1e9) <= max(1e-6, wei / 1e9 * 1e-9):
        check, why = "verified", "matches eth_getBalance at that block"
    else:
        check, why = "contradicted", f"the node says {wei / 1e9} Gwei"
    out = {"address": address, "block": block, "balance_gwei": gwei, "balance_eth": None, "check": check,
           "provider_id": _provider(a), "cost_usd": a.get("cost_usd"), "receipt": a.get("receipt"),
           "rule": "verified against eth_getBalance at the same block; anything unverified = FLAG"}
    if check == "verified":
        out.update(decision="CONFIRMED", balance_eth=gwei / 1e9, reason=f"verified: {gwei / 1e9} ETH at block {block}")
    else:
        out.update(decision="FLAG", reason=f"the paid answer is {check} ({why}); a person decides")
    return out
