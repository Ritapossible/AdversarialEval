#!/usr/bin/env python3
"""Probe Ethereum RPC providers, judge them by quorum, and use Telegraph as an independent attester.

    python -m integrations.rpc_assurance.probe --out bench/out/rpc/run1 [--rounds 6 --interval 20] [--telegraph]
    python -m integrations.rpc_assurance.probe --score bench/out/rpc/run1

Each round reads every provider's head, picks a common recent block H (the lowest head seen minus
3), and asks every provider the same queries at H, plus the same historical queries at a fixed old
block. Every answer is written to observations.ndjson as it arrives. With --telegraph, each round
also buys balances from Telegraph (ONCHAIN_METRIC_VERIFY_GENERAL) through Anjoman, with receipts,
for one address at H and for the historical addresses. Telegraph's answers are compared with the
providers, and they count toward a quorum only where providers agree with them.
"""
from __future__ import annotations

import argparse
import json
import os
import time
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from .core import classify_error, head_lags, judge, scorecard, strategies, telegraph_matches

PROVIDERS = {  # public, keyless Ethereum mainnet endpoints (fixed in the rule)
    "publicnode": "https://ethereum-rpc.publicnode.com",
    "drpc": "https://eth.drpc.org",
    "flashbots": "https://rpc.flashbots.net",
    "blastapi": "https://eth-mainnet.public.blastapi.io",
    "mevblocker": "https://rpc.mevblocker.io",
    "tenderly": "https://mainnet.gateway.tenderly.co",
    "cloudflare": "https://cloudflare-eth.com",
    "llamarpc": "https://eth.llamarpc.com",
    "merkle": "https://eth.merkle.io",
    "onfinality": "https://eth.api.onfinality.io/public",
    "1rpc": "https://1rpc.io/eth",
}
ADDRESSES = {  # balances read at H
    "beacon_deposit": "0x00000000219ab540356cBB839Cbe05303d7705Fa",
    "weth": "0xC02aaA39b223FE8D0A0e5C4F27eAD9083C756Cc2",
    "vitalik": "0xd8dA6BF26964aF9D7eEd9e03E53415D37aA96045",
}
OLD_BLOCK = 24_000_000  # 12 Dec 2025: beyond most public nodes' recent state
OLD_ADDRESSES = {"vitalik": ADDRESSES["vitalik"], "weth": ADDRESSES["weth"]}
OLD_TX = "0xa94e96a83d0c8ec8726d5393b832f2973bdb16249f8c84b01672b5a150010836"  # public-constant: first tx of block 24,000,000
USDC = "0xA0b86991c6218b36c1d19D4a2e9Eb0cE3606eB48"
TOTAL_SUPPLY = "0x18160ddd"
TELEGRAPH_ADDRESS = "vitalik"  # the address Telegraph is asked about at H each round
UA = {"Content-Type": "application/json", "User-Agent": "rpc-assurance/1.0"}


def call(url: str, method: str, params: list, timeout: int = 12) -> tuple[object | None, str | None, int]:
    """One JSON-RPC call: (result, error text, milliseconds)."""
    t0 = time.time()
    body = json.dumps({"jsonrpc": "2.0", "id": 1, "method": method, "params": params}).encode()
    try:
        with urllib.request.urlopen(urllib.request.Request(url, body, UA), timeout=timeout) as r:
            d = json.loads(r.read() or b"{}")
    except urllib.error.HTTPError as e:
        return None, f"HTTP {e.code} {e.read()[:200].decode(errors='replace')}", int((time.time() - t0) * 1000)
    except (urllib.error.URLError, TimeoutError, OSError, ValueError) as e:
        return None, str(e)[:200], int((time.time() - t0) * 1000)
    ms = int((time.time() - t0) * 1000)
    if not isinstance(d, dict):
        return None, f"unexpected reply {str(d)[:120]}", ms
    if d.get("error") or "result" not in d:
        return None, json.dumps(d.get("error") or d)[:200], ms
    if d["result"] is None:
        return None, "null result (not found)", ms
    return d["result"], None, ms


def queries(h: int) -> list[tuple[str, str, list, callable]]:
    """(query id, method, params, normalise) for one round at block H."""
    hx, old = hex(h), hex(OLD_BLOCK)
    q = [(f"block_hash@{h}", "eth_getBlockByNumber", [hx, False], lambda r: r.get("hash")),
         (f"usdc_total_supply@{h}", "eth_call", [{"to": USDC, "data": TOTAL_SUPPLY}, hx], lambda r: str(int(r, 16)))]
    q += [(f"balance:{n}@{h}", "eth_getBalance", [a, hx], lambda r: str(int(r, 16))) for n, a in ADDRESSES.items()]
    q += [(f"balance:{n}@{OLD_BLOCK}", "eth_getBalance", [a, old], lambda r: str(int(r, 16)))
          for n, a in OLD_ADDRESSES.items()]
    q += [(f"receipt:{OLD_TX[:10]}", "eth_getTransactionReceipt", [OLD_TX],
           lambda r: f"{int(r['blockNumber'], 16)}:{r['status']}:{int(r['gasUsed'], 16)}")]
    return q


def ask_telegraph(address: str, block: int) -> dict:
    """One paid Telegraph answer for a balance at a block, through Anjoman (key from ANJOMAN_API_KEY or a proxy)."""
    from integrations.telegraph_guard.tools import anjoman_ask
    a = anjoman_ask("ONCHAIN_METRIC_VERIFY_GENERAL",
                    {"address": address, "block": block, "chain": "ethereum", "metric": "balance"})
    r = a.get("result") if isinstance(a.get("result"), dict) else {}
    g = r.get("balance_gwei")
    try:
        g = float(g) if g is not None and not isinstance(g, bool) else None
    except (TypeError, ValueError):
        g = None
    return {"gwei": g, "ok": a.get("ok"), "error": a.get("error"), "miner_id": a.get("miner_id"),
            "cost_usd": a.get("cost_usd"), "receipt": a.get("receipt"), "ms": a.get("ms")}


def run(out: Path, rounds: int, interval: int, telegraph: bool, max_usd: float) -> None:
    out.mkdir(parents=True, exist_ok=True)
    spent = 0.0
    for rnd in range(rounds):
        with ThreadPoolExecutor(len(PROVIDERS)) as ex:
            heads_raw = dict(zip(PROVIDERS, ex.map(lambda u: call(u, "eth_blockNumber", []), PROVIDERS.values())))
        heads = {p: (int(v, 16) if isinstance(v, str) else None) for p, (v, e, ms) in heads_raw.items()}
        live = [h for h in heads.values() if h is not None]
        if not live:
            time.sleep(interval)
            continue
        h = min(live) - 3
        lag = head_lags(heads)
        with open(out / "rounds.ndjson", "a") as f:
            f.write(json.dumps({"round": rnd, "time_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), "block": h,
                                "heads": heads, "lags": lag,
                                "head_errors": {p: e for p, (v, e, ms) in heads_raw.items() if e}}) + "\n")
        qs = queries(h)

        def provider_round(item):
            """One provider's queries in sequence, as an application would send them; providers run in parallel."""
            p, u = item
            rows = []
            for qid, m, params, norm in qs:
                v, e, ms = call(u, m, params)
                try:
                    value = norm(v) if v is not None else None
                except (TypeError, ValueError, KeyError, AttributeError):
                    value, e = None, f"malformed result {str(v)[:120]}"
                rows.append({"round": rnd, "provider": p, "query": qid, "value": value, "ms": ms,
                             "error": e, "error_class": classify_error(e) if e else None})
            return rows
        with ThreadPoolExecutor(len(PROVIDERS)) as ex:
            obs = [o for rows in ex.map(provider_round, PROVIDERS.items()) for o in rows]
        with open(out / "observations.ndjson", "a") as f:
            for o in obs:
                f.write(json.dumps(o) + "\n")
        if telegraph:
            asks = [(f"balance:{TELEGRAPH_ADDRESS}@{h}", ADDRESSES[TELEGRAPH_ADDRESS], h)]
            if rnd == 0:
                asks += [(f"balance:{n}@{OLD_BLOCK}", a, OLD_BLOCK) for n, a in OLD_ADDRESSES.items()]
            for qid, addr, blk in asks:
                if spent + 0.02 > max_usd + 1e-9:
                    break
                t = ask_telegraph(addr, blk)
                spent += t["cost_usd"] if t["cost_usd"] is not None else 0.02
                with open(out / "telegraph.ndjson", "a") as f:
                    f.write(json.dumps({"round": rnd, "query": qid, **t}) + "\n")
        print(f"round {rnd}: block {h}, {sum(o['value'] is not None for o in obs)}/{len(obs)} answered", flush=True)
        if rnd < rounds - 1:
            time.sleep(interval)


def score(out: Path) -> dict:
    obs = [json.loads(l) for l in open(out / "observations.ndjson")]
    rounds = [json.loads(l) for l in open(out / "rounds.ndjson")]
    tg_rows = [json.loads(l) for l in open(out / "telegraph.ndjson")] if (out / "telegraph.ndjson").exists() else []
    for o in obs:  # one query per round and id: historical queries repeat each round
        o["query"] = f"r{o['round']}:{o['query']}"
    truth = judge(obs)
    card = scorecard(obs, [r["lags"] for r in rounds])
    tg = {}
    for t in tg_rows:
        q = f"r{t['round']}:{t['query']}"
        tg[q] = t
        tq = truth.get(q, {})
        answers = [o["value"] for o in obs if o["query"] == q and o["value"] is not None]
        t["vs_quorum"] = ("no answer" if t.get("gwei") is None else
                          "no quorum" if tq.get("value") is None else
                          "agrees" if telegraph_matches(tq["value"], t["gwei"]) else "disagrees")
        t["providers_agreeing"] = sum(1 for v in answers if telegraph_matches(v, t.get("gwei")))
    # the historical queries are only asked of Telegraph in round 0; carry its answer to later rounds
    for q in list(truth):
        base = q.split(":", 1)[1]
        if q not in tg and base.endswith(f"@{OLD_BLOCK}"):
            first = tg.get(f"r0:{base}")
            if first:
                tg[q] = first
    strat = strategies(truth, obs, tg, defaults=("publicnode", "cloudflare", "drpc"))
    divergences = {p: s["divergences"] for p, s in card.items() if s["divergences"]}
    result = {"rounds": len(rounds), "providers": list(PROVIDERS), "queries": len(truth),
              "queries_with_quorum": sum(1 for t in truth.values() if t["value"] is not None),
              "scorecard": {p: {k: v for k, v in s.items() if k != "divergences"} for p, s in card.items()},
              "divergences": divergences, "strategies": strat,
              "telegraph": [{k: t.get(k) for k in ("round", "query", "gwei", "miner_id", "cost_usd", "receipt", "ms",
                                                    "vs_quorum", "providers_agreeing", "error")} for t in tg_rows],
              "telegraph_usd": round(sum((t.get("cost_usd") or 0) for t in tg_rows), 4)}
    (out / "score.json").write_text(json.dumps(result, indent=1) + "\n")
    return result


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--out", type=Path)
    ap.add_argument("--rounds", type=int, default=6)
    ap.add_argument("--interval", type=int, default=20)
    ap.add_argument("--telegraph", action="store_true")
    ap.add_argument("--max-usd", type=float, default=0.20)
    ap.add_argument("--score", type=Path)
    a = ap.parse_args()
    if a.score:
        r = score(a.score)
        print(json.dumps({k: r[k] for k in ("queries", "queries_with_quorum", "strategies", "telegraph_usd")}, indent=1))
        for p, s in r["scorecard"].items():
            print(f"{p:11} avail {s['availability']} correct {s['correct']} divergent {s['divergent']} "
                  f"p50 {s['p50_ms']}ms lag {s['max_head_lag']} errors {s['errors']}")
        return
    run(a.out, a.rounds, a.interval, a.telegraph, a.max_usd)
    score(a.out)


if __name__ == "__main__":
    main()
