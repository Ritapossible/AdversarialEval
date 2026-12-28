"""Gas price: the current gas price on a named EVM chain, in gwei, read from the chain itself.

Intent: /gas GAS_PRICE_GENERAL   gas_price_gwei (scored), chain, transfer_fee_usd, as_of

The rule: `eth_gasPrice` asked of two or more independent public RPC nodes for the chain at once
(the node operator's own endpoint where there is one, plus PublicNode or Cloudflare). The answer is
their median; nodes more than 25% from it are named and left out. The block it reflects is the
latest one each node had. transfer_fee_usd is gas price x 21,000 gas x the native coin's spot price
(Coinbase). A chain we do not know, or no node answering, gives null, never a guess.
"""
from __future__ import annotations

import re
import statistics
import time
from concurrent.futures import ThreadPoolExecutor

from ..kit.answer import Answer, Evidence, unverified
from ..kit.http import Fetcher, SourceError
from ..kit.service import Endpoint, Param, Service, Source

CHAINS = {  # name: (native coin, RPC nodes, explorer)
    "ethereum": ("ETH", ("https://ethereum-rpc.publicnode.com", "https://cloudflare-eth.com"), "https://etherscan.io/gastracker"),
    "base": ("ETH", ("https://mainnet.base.org", "https://base-rpc.publicnode.com"), "https://basescan.org"),
    "arbitrum": ("ETH", ("https://arb1.arbitrum.io/rpc", "https://arbitrum-one-rpc.publicnode.com"), "https://arbiscan.io"),
    "optimism": ("ETH", ("https://mainnet.optimism.io", "https://optimism-rpc.publicnode.com"), "https://optimistic.etherscan.io"),
    "polygon": ("POL", ("https://polygon-bor-rpc.publicnode.com",), "https://polygonscan.com/gastracker"),
    "bsc": ("BNB", ("https://bsc-dataseed.bnbchain.org", "https://bsc-rpc.publicnode.com"), "https://bscscan.com/gastracker"),
    "avalanche": ("AVAX", ("https://api.avax.network/ext/bc/C/rpc", "https://avalanche-c-chain-rpc.publicnode.com"), "https://snowtrace.io"),
}
ALIASES = {"eth": "ethereum", "mainnet": "ethereum", "ethereum mainnet": "ethereum", "arbitrum one": "arbitrum",
           "arb": "arbitrum", "op": "optimism", "op mainnet": "optimism", "matic": "polygon", "polygon pos": "polygon",
           "bnb": "bsc", "bnb chain": "bsc", "bnb smart chain": "bsc", "binance smart chain": "bsc",
           "avax": "avalanche", "avalanche c-chain": "avalanche", "base mainnet": "base"}
SPOT = "https://api.coinbase.com/v2/prices/{}-USD/spot"
OUTLIER = 0.25
TRANSFER_GAS = 21_000


def chain(body: dict) -> str | None:
    for k in ("chain", "network", "blockchain", "key"):
        v = body.get(k)
        if isinstance(v, str) and v.strip():
            n = v.strip().lower()
            n = ALIASES.get(n, n)
            if n in CHAINS:
                return n
    text = " ".join(str(v) for v in body.values() if isinstance(v, str)).lower()
    for name in sorted(list(CHAINS) + list(ALIASES), key=len, reverse=True):
        if re.search(rf"\b{re.escape(name)}\b", text):
            return ALIASES.get(name, name)
    return None


NAMES = {"ethereum": "Ethereum mainnet", "base": "Base", "arbitrum": "Arbitrum One", "optimism": "Optimism",
         "polygon": "Polygon PoS", "bsc": "BNB Chain", "avalanche": "Avalanche C-Chain"}
_OTHER = re.compile(r"\b(solana|bitcoin|btc|tron|sui|aptos|near|cosmos|ton|cardano|zksync|linea|scroll|starknet|"
                    r"mantle|blast|fantom|gnosis|celo|sepolia|holesky|goerli)\b", re.I)


def _names_other_chain(body: dict) -> bool:
    """A chain we do not serve is named: answer unknown, never Ethereum instead."""
    return bool(_OTHER.search(" ".join(str(v) for v in body.values() if isinstance(v, (str, int, float)))))


def _g(x: float) -> str:
    if x == 0:
        return "0"
    if x < 0.0001:
        return "under 0.0001"
    return f"{x:.4g}" if x < 1000 else f"{x:,.0f}"


def rpc_gas(url: str, f: Fetcher) -> tuple[float | None, Evidence]:
    r = f.post_json(url, [{"jsonrpc": "2.0", "id": 1, "method": "eth_gasPrice", "params": []},
                          {"jsonrpc": "2.0", "id": 2, "method": "eth_blockNumber", "params": []},
                          {"jsonrpc": "2.0", "id": 3, "method": "eth_getBlockByNumber", "params": ["latest", False]},
                          {"jsonrpc": "2.0", "id": 4, "method": "eth_maxPriorityFeePerGas", "params": []}], ttl=10)
    if r.status != 200:
        raise SourceError(f"HTTP {r.status}")
    d = r.json()
    if isinstance(d, dict):  # a node that refuses batches answers with one error object
        raise SourceError(str((d.get("error") or {}).get("message", d))[:80])
    by = {x.get("id"): x.get("result") for x in d}
    if not by.get(1):
        raise SourceError("no eth_gasPrice result")
    gwei = int(by[1], 16) / 1e9
    blk = int(by[2], 16) if by.get(2) else None
    base = tip = None
    try:
        b = by.get(3) or {}
        base = int(b["baseFeePerGas"], 16) / 1e9 if isinstance(b, dict) and b.get("baseFeePerGas") else None
        tip = int(by[4], 16) / 1e9 if isinstance(by.get(4), str) else None
    except (ValueError, TypeError, KeyError):
        pass
    _FEES[url] = (base, tip, blk)
    return gwei, Evidence(f"eth_gasPrice from {url.split('/')[2]}", url,
                          f"{gwei:.9g} gwei at block {blk}" + (f"; base fee {base:.9g} gwei" if base is not None else "")
                          + (f"; suggested tip {tip:.9g} gwei" if tip is not None else ""))


_FEES: dict = {}  # url -> (base fee gwei, suggested tip gwei, block) from the last read


def _try(url, f):
    try:
        return rpc_gas(url, f)
    except (SourceError, ValueError, KeyError, TypeError, AttributeError) as e:
        return None, Evidence(f"eth_gasPrice from {url.split('/')[2]}", url, f"unavailable: {e}")


def spot(coin: str, f: Fetcher) -> tuple[float | None, Evidence | None]:
    try:
        r = f.get(SPOT.format(coin), ttl=60)
        v = float(((r.json() or {}).get("data") or {}).get("amount"))
        return v, Evidence(f"Coinbase {coin}-USD spot", "https://www.coinbase.com/price", f"1 {coin} = {v} USD")
    except (SourceError, ValueError, TypeError, AttributeError):
        return None, None


def answer(body: dict, f: Fetcher) -> Answer:
    c = chain(body)
    empty = {"gas_price_gwei": None}
    assumed = False
    if not c and not _names_other_chain(body):
        c, assumed = "ethereum", True  # "the gas price" with no chain named means Ethereum mainnet
    if not c:
        a = unverified(empty, "No supported chain found in the request. Supported: " + ", ".join(CHAINS) + ".")
        a.extra = {"supported_chains": list(CHAINS)}
        return a
    coin, nodes, explorer = CHAINS[c]
    with ThreadPoolExecutor(len(nodes) + 1) as ex:
        fut_spot = ex.submit(spot, coin, f)
        got = list(ex.map(lambda u: _try(u, f), nodes))
        px, pev = fut_spot.result()
    ev = [e for _, e in got]
    vals = {e.url: g for g, e in got if g is not None and g >= 0}
    lim = ["The price a node suggests for the next block (base fee plus a typical tip); busy blocks can cost more.",
           "Read live, cached up to 10 s."]
    now = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
    if not vals:
        a = unverified(empty, f"No {c} RPC node answered just now. Nothing was guessed.", evidence=ev, limitations=lim)
        a.extra = {"chain": c, "as_of": now}
        return a
    med = statistics.median(vals.values())
    kept = {u: g for u, g in vals.items() if med == 0 or abs(g - med) <= OUTLIER * med}
    out = sorted(set(vals) - set(kept))
    if out:
        lim.append("Left out as more than 25% from the median: " + ", ".join(u.split('/')[2] for u in out) + ".")
    gwei = round(statistics.median(kept.values()), 9)
    fee = round(gwei * TRANSFER_GAS * 1e-9 * px, 6) if px else None
    if pev:
        ev.append(pev)
    conf = 1.0 if len(kept) >= 2 and max(kept.values()) - min(kept.values()) <= 0.05 * max(gwei, 1e-9) else 0.9 if len(kept) >= 2 else 0.75
    fees = [_FEES.get(u) for u in kept if _FEES.get(u)]
    bases = [x[0] for x in fees if x[0] is not None]
    tips = [x[1] for x in fees if x[1] is not None]
    blocks = [x[2] for x in fees if x[2]]
    base = round(statistics.median(bases), 9) if bases else None
    tip = round(statistics.median(tips), 9) if tips else None
    name = NAMES.get(c, c.title())
    parts = [f"The current gas price on {name} is {_g(gwei)} gwei ({gwei * 1e9:,.0f} wei)"]
    if base is not None and tip is not None:
        parts.append(f"; the latest block's base fee is {_g(base)} gwei and the suggested priority tip {_g(tip)} gwei")
    elif base is not None:
        parts.append(f"; the latest block's base fee is {_g(base)} gwei")
    sent = "".join(parts) + "."
    if fee is not None:
        sent += f" A standard 21,000-gas {coin} transfer costs about ${fee:.4g} at {coin} = ${px:,.2f}."
    sent += (f" Median of eth_gasPrice from {len(kept)} independent RPC node{'s' if len(kept) > 1 else ''}"
             f"{f' at block {max(blocks):,}' if blocks else ''}, read {now}.")
    if assumed:
        sent += " No chain was named, so this is Ethereum mainnet."
        lim.append("No chain was named in the question, so Ethereum mainnet was assumed.")
    return Answer(fields={"gas_price_gwei": gwei}, verified=True, label="gas_price", confidence=conf,
                  answer=sent,
                  reason=f"{c} gas {gwei:g} gwei: median of eth_gasPrice from {len(kept)} RPC node"
                         f"{'s' if len(kept) > 1 else ''}, {now}.",
                  evidence=ev, limitations=lim,
                  extra={"chain": c, "chain_assumed": assumed, "base_fee_gwei": base, "priority_fee_gwei": tip,
                         "block": max(blocks) if blocks else None, "transfer_fee_usd": fee, "as_of": now, "native_coin": coin,
                         "native_usd": px, "node_prices_gwei": {u.split('/')[2]: v for u, v in vals.items()},
                         "explorer": explorer})


SERVICE = Service(
    slug="gas-price-rpc",
    name="Gas Price from the chain (multi-node RPC) by AdversarialEval",
    version="1.1.0",
    description=("The current gas price on Ethereum, Base, Arbitrum, Optimism, Polygon, BNB Chain or Avalanche, "
                 "read straight from the chain: eth_gasPrice asked of two independent public RPC nodes at once, "
                 "median taken, with the latest block's base fee and the suggested priority tip, each node's reading "
                 "and the block number. Also gives the US dollar cost of a standard 21,000-gas transfer. With no "
                 "chain named, Ethereum mainnet is answered and the answer says so. A chain it does not read, or "
                 "silent nodes, give null, never a guess."),
    endpoints=[Endpoint(path="/gas", intent="GAS_PRICE_GENERAL",
                        description="Current gas price in gwei (Ethereum mainnet unless another EVM chain is named), with base fee and tip, from two RPC nodes, plus transfer cost in USD.",
                        params=[Param("chain", "string", "Blockchain network, e.g. ethereum, base, arbitrum, optimism, polygon, bsc, avalanche")],
                        handler=answer, output={"gas_price_gwei": "gas_price_gwei"}, units={"gas_price_gwei": "gwei"},
                        empty={"gas_price_gwei": None})],
    sources=[Source("Chain JSON-RPC (eth_gasPrice) from operator and PublicNode/Cloudflare public endpoints",
                    "https://ethereum.org/en/developers/docs/apis/json-rpc/", "public JSON-RPC endpoints"),
             Source("Coinbase spot prices API", "https://docs.cdp.coinbase.com/coinbase-app/docs/api-prices", "public API")],
    limitations=["Suggested price for the next block; actual inclusion cost varies with demand. Cached up to 10 s."],
    output_schema={"type": "object", "required": ["gas_price_gwei", "verified"],
                   "properties": {**{"gas_price_gwei": {"type": ["number", "null"], "minimum": 0, "description": "Current gas price in gwei; null when unknown"},
                    "chain": {"type": "string"}, "transfer_fee_usd": {"type": ["number", "null"]}, "as_of": {"type": "string"},
                    "native_coin": {"type": "string"}, "native_usd": {"type": ["number", "null"]}, "node_prices_gwei": {"type": "object"}},
                                  **{"verified": {"type": "boolean"}, "label": {"type": "string"}, "confidence": {"type": "number", "minimum": 0, "maximum": 1},
                    "answer": {"type": "string"}, "reason": {"type": "string"},
                    "evidence": {"type": "array", "items": {"type": "object"}},
                    "limitations": {"type": "array", "items": {"type": "string"}}}}},
    cache_ttl_sec=15,
)
