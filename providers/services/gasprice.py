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
    "linea": ("ETH", ("https://rpc.linea.build", "https://linea-rpc.publicnode.com"), "https://lineascan.build"),
    "scroll": ("ETH", ("https://rpc.scroll.io", "https://scroll-rpc.publicnode.com"), "https://scrollscan.com"),
    "zksync": ("ETH", ("https://mainnet.era.zksync.io",), "https://era.zksync.network"),
    "unichain": ("ETH", ("https://mainnet.unichain.org", "https://unichain-rpc.publicnode.com"), "https://uniscan.xyz"),
    "gnosis": ("DAI", ("https://rpc.gnosischain.com", "https://gnosis-rpc.publicnode.com"), "https://gnosisscan.io"),
    "celo": ("CELO", ("https://forno.celo.org", "https://celo-rpc.publicnode.com"), "https://celoscan.io"),
    "mantle": ("MNT", ("https://rpc.mantle.xyz", "https://mantle-rpc.publicnode.com"), "https://mantlescan.xyz"),
    "opbnb": ("BNB", ("https://opbnb-mainnet-rpc.bnbchain.org", "https://opbnb-rpc.publicnode.com"), "https://opbnbscan.com"),
    "cronos": ("CRO", ("https://evm.cronos.org", "https://cronos-evm-rpc.publicnode.com"), "https://cronoscan.com"),
    "sonic": ("S", ("https://rpc.soniclabs.com", "https://sonic-rpc.publicnode.com"), "https://sonicscan.org"),
    "fantom": ("FTM", ("https://rpcapi.fantom.network",), "https://ftmscan.com"),
    # testnets: their coins have no market price, so no dollar cost is given
    "sepolia": (None, ("https://ethereum-sepolia-rpc.publicnode.com", "https://sepolia.drpc.org"), "https://sepolia.etherscan.io"),
    "hoodi": (None, ("https://ethereum-hoodi-rpc.publicnode.com", "https://rpc.hoodi.ethpandaops.io"), "https://hoodi.etherscan.io"),
    "base-sepolia": (None, ("https://sepolia.base.org", "https://base-sepolia-rpc.publicnode.com"), "https://sepolia.basescan.org"),
    "arbitrum-sepolia": (None, ("https://sepolia-rollup.arbitrum.io/rpc", "https://arbitrum-sepolia-rpc.publicnode.com"), "https://sepolia.arbiscan.io"),
    "optimism-sepolia": (None, ("https://sepolia.optimism.io", "https://optimism-sepolia-rpc.publicnode.com"), "https://sepolia-optimism.etherscan.io"),
    "polygon-amoy": (None, ("https://polygon-amoy-bor-rpc.publicnode.com",), "https://amoy.polygonscan.com"),
    "avalanche-fuji": (None, ("https://api.avax-test.network/ext/bc/C/rpc", "https://avalanche-fuji-c-chain-rpc.publicnode.com"), "https://testnet.snowtrace.io"),
    "bsc-testnet": (None, ("https://bsc-testnet-rpc.publicnode.com",), "https://testnet.bscscan.com"),
    "etc": ("ETC", ("https://etc.etcdesktop.com", "https://geth-at.etc-network.info"), "https://etc.blockscout.com"),
    "arbitrum-nova": ("ETH", ("https://nova.arbitrum.io/rpc", "https://arbitrum-nova-rpc.publicnode.com"), "https://nova.arbiscan.io"),
    "polygon-zkevm": ("ETH", ("https://zkevm-rpc.com",), "https://zkevm.polygonscan.com"),
    "metis": ("METIS", ("https://andromeda.metis.io/?owner=1088", "https://metis-rpc.publicnode.com"), "https://andromeda-explorer.metis.io"),
    "kava": ("KAVA", ("https://evm.kava.io",), "https://kavascan.com"),
    "zora": ("ETH", ("https://rpc.zora.energy",), "https://explorer.zora.energy"),
    "mode": ("ETH", ("https://mainnet.mode.network",), "https://explorer.mode.network"),
    "taiko": ("ETH", ("https://rpc.mainnet.taiko.xyz",), "https://taikoscan.io"),
    "berachain": ("BERA", ("https://rpc.berachain.com",), "https://berascan.com"),
    "ink": ("ETH", ("https://rpc-gel.inkonchain.com",), "https://explorer.inkonchain.com"),
    "soneium": ("ETH", ("https://rpc.soneium.org",), "https://soneium.blockscout.com"),
    "pulsechain": ("PLS", ("https://rpc.pulsechain.com",), "https://scan.pulsechain.com"),
    "fraxtal": ("FRAX", ("https://rpc.frax.com",), "https://fraxscan.com"),
    "worldchain": ("ETH", ("https://worldchain-mainnet.g.alchemy.com/public",), "https://worldscan.org"),
    "abstract": ("ETH", ("https://api.mainnet.abs.xyz",), "https://abscan.org"),
    "core": ("CORE", ("https://rpc.coredao.org",), "https://scan.coredao.org"),
    "aurora": ("ETH", ("https://mainnet.aurora.dev",), "https://explorer.aurora.dev"),
    "harmony": ("ONE", ("https://api.harmony.one",), "https://explorer.harmony.one"),
    "kaia": ("KAIA", ("https://public-en.node.kaia.io",), "https://kaiascan.io"),
    "astar": ("ASTR", ("https://evm.astar.network",), "https://astar.blockscout.com"),
    "boba": ("ETH", ("https://mainnet.boba.network",), "https://bobascan.com"),
    "manta": ("ETH", ("https://pacific-rpc.manta.network/http",), "https://pacific-explorer.manta.network"),
    "linea-sepolia": (None, ("https://rpc.sepolia.linea.build", "https://linea-sepolia-rpc.publicnode.com"), "https://sepolia.lineascan.build"),
    "mantle-sepolia": (None, ("https://rpc.sepolia.mantle.xyz",), "https://sepolia.mantlescan.xyz"),
    "unichain-sepolia": (None, ("https://sepolia.unichain.org",), "https://sepolia.uniscan.xyz"),
    "monad-testnet": (None, ("https://testnet-rpc.monad.xyz",), "https://testnet.monadexplorer.com"),
    "monad": ("MON", ("https://rpc.monad.xyz", "https://monad-mainnet.drpc.org"), "https://monadscan.com"),
}
NON_EVM = ("bitcoin", "solana")
# Networks that share a word with a chain we read but are a different chain, and that we cannot read: unknown, never
# the other chain's price (Ethereum Holesky is not Ethereum, zkSync Lite is not zkSync Era).
UNSERVED = ("holesky", "ethereum holesky", "goerli", "base goerli", "arbitrum goerli", "optimism goerli", "scroll sepolia",
            "zksync sepolia", "zksync lite", "bnb greenfield", "greenfield", "opbnb testnet", "celo alfajores", "alfajores",
            "blast", "moonbeam", "moonriver", "polygon mumbai", "mumbai", "arbitrum nitro testnet", "sonic blaze",
            "ethereum pow", "ethw")
ALIASES = {"eth": "ethereum", "mainnet": "ethereum", "ethereum mainnet": "ethereum", "arbitrum one": "arbitrum",
           "arb": "arbitrum", "op": "optimism", "op mainnet": "optimism", "matic": "polygon", "polygon pos": "polygon",
           "bnb": "bsc", "bnb chain": "bsc", "bnb smart chain": "bsc", "binance smart chain": "bsc",
           "avax": "avalanche", "avalanche c-chain": "avalanche", "base mainnet": "base",
           "linea mainnet": "linea", "scroll mainnet": "scroll", "zksync era": "zksync", "zk sync": "zksync", "zksync-era": "zksync",
           "gnosis chain": "gnosis", "xdai": "gnosis", "celo mainnet": "celo", "mantle network": "mantle", "op bnb": "opbnb",
           "cronos evm": "cronos", "fantom opera": "fantom", "ftm": "fantom", "sonic mainnet": "sonic",
           "sepolia testnet": "sepolia", "ethereum sepolia": "sepolia", "eth sepolia": "sepolia", "hoodi testnet": "hoodi",
           "ethereum hoodi": "hoodi", "base sepolia": "base-sepolia", "arbitrum sepolia": "arbitrum-sepolia",
           "optimism sepolia": "optimism-sepolia", "op sepolia": "optimism-sepolia", "polygon amoy": "polygon-amoy",
           "amoy": "polygon-amoy", "avalanche fuji": "avalanche-fuji", "fuji": "avalanche-fuji", "bsc testnet": "bsc-testnet",
           "bnb testnet": "bsc-testnet", "bnb smart chain testnet": "bsc-testnet",
           "btc": "bitcoin", "bitcoin mainnet": "bitcoin", "sol": "solana", "solana mainnet": "solana",
           "ethereum classic": "etc", "eth classic": "etc", "arbitrum nova": "arbitrum-nova", "nova": "arbitrum-nova",
           "polygon zkevm": "polygon-zkevm", "zkevm": "polygon-zkevm", "metis andromeda": "metis", "kava evm": "kava",
           "zora network": "zora", "mode network": "mode", "taiko alethia": "taiko", "bera": "berachain",
           "ink mainnet": "ink", "pulse chain": "pulsechain", "pls": "pulsechain", "frax": "fraxtal", "world chain": "worldchain",
           "abstract chain": "abstract", "core dao": "core", "coredao": "core", "harmony one": "harmony", "klaytn": "kaia",
           "boba network": "boba", "manta pacific": "manta", "linea sepolia": "linea-sepolia", "mantle sepolia": "mantle-sepolia",
           "unichain sepolia": "unichain-sepolia", "monad testnet": "monad-testnet",
           "monad mainnet": "monad"}
SPOT = "https://api.coinbase.com/v2/prices/{}-USD/spot"
OUTLIER = 0.25
TRANSFER_GAS = 21_000


CHAIN_IDS = {1: "ethereum", 8453: "base", 42161: "arbitrum", 10: "optimism", 137: "polygon", 56: "bsc", 43114: "avalanche",
             59144: "linea", 534352: "scroll", 324: "zksync", 130: "unichain", 100: "gnosis", 42220: "celo", 5000: "mantle",
             204: "opbnb", 25: "cronos", 146: "sonic", 250: "fantom", 11155111: "sepolia", 560048: "hoodi",
             84532: "base-sepolia", 421614: "arbitrum-sepolia", 11155420: "optimism-sepolia", 80002: "polygon-amoy",
             43113: "avalanche-fuji", 97: "bsc-testnet", 61: "etc", 42170: "arbitrum-nova", 1101: "polygon-zkevm",
             1088: "metis", 2222: "kava", 7777777: "zora", 34443: "mode", 167000: "taiko", 80094: "berachain", 57073: "ink",
             1868: "soneium", 369: "pulsechain", 252: "fraxtal", 480: "worldchain", 2741: "abstract", 1116: "core",
             1313161554: "aurora", 1666600000: "harmony", 8217: "kaia", 592: "astar", 288: "boba", 169: "manta",
             59141: "linea-sepolia", 5003: "mantle-sepolia", 1301: "unichain-sepolia", 10143: "monad-testnet", 143: "monad"}
_ID_ALONE = re.compile(r"^\s*(?:eip155:)?(0x[0-9a-f]+|\d+)\s*$", re.I)
_ID_IN_TEXT = re.compile(r"(?:\beip155:|\bchain[\s_-]*id\s*[:#=]?\s*|\bchain\s*[:#]\s*|\bchain\s+(?=\d))(0x[0-9a-f]+|\d+)\b", re.I)


def _chain_id(body: dict) -> int | None:
    """A chain given by its number: "8453", "eip155:8453", "0x2105", or "chain id 8453" in a question."""
    for k in ("chain", "network", "blockchain", "key", "chain_id", "chainId"):
        v = body.get(k)
        if isinstance(v, int) and not isinstance(v, bool):
            return v
        if isinstance(v, str) and (m := _ID_ALONE.match(v)):
            return int(m.group(1), 0)
    text = " ".join(str(v) for v in body.values() if isinstance(v, str))
    m = _ID_IN_TEXT.search(text)
    return int(m.group(1), 0) if m else None


def chain(body: dict) -> str | None:
    cid = _chain_id(body)
    if cid is not None:
        return CHAIN_IDS.get(cid)  # a number we do not read is unknown, never Ethereum
    for k in ("chain", "network", "blockchain", "key"):
        v = body.get(k)
        if isinstance(v, str) and v.strip():
            n = v.strip().lower()
            n = ALIASES.get(n, n)
            if n in CHAINS or n in NON_EVM:
                return n
    text = " ".join(str(v) for v in body.values() if isinstance(v, str)).lower()
    names = list(CHAINS) + list(NON_EVM) + list(ALIASES) + list(UNSERVED)
    for name in sorted(names + [n.replace("-", " ") for n in CHAINS if "-" in n], key=len, reverse=True):
        if re.search(rf"\b{re.escape(name)}\b", text):
            if name in UNSERVED:
                return None  # a different network that we do not read
            name = ALIASES.get(name, name)
            return name if name in CHAINS or name in NON_EVM else name.replace(" ", "-")
    return None


NAMES = {"ethereum": "Ethereum mainnet", "base": "Base", "arbitrum": "Arbitrum One", "optimism": "Optimism",
         "polygon": "Polygon PoS", "bsc": "BNB Chain", "avalanche": "Avalanche C-Chain", "linea": "Linea",
         "scroll": "Scroll", "zksync": "zkSync Era", "unichain": "Unichain", "gnosis": "Gnosis Chain", "celo": "Celo",
         "mantle": "Mantle", "opbnb": "opBNB", "cronos": "Cronos", "sonic": "Sonic", "fantom": "Fantom Opera",
         "sepolia": "the Sepolia testnet", "hoodi": "the Hoodi testnet", "base-sepolia": "Base Sepolia (testnet)",
         "arbitrum-sepolia": "Arbitrum Sepolia (testnet)", "optimism-sepolia": "OP Sepolia (testnet)",
         "polygon-amoy": "Polygon Amoy (testnet)", "avalanche-fuji": "Avalanche Fuji (testnet)",
         "bsc-testnet": "BNB Chain testnet", "etc": "Ethereum Classic", "arbitrum-nova": "Arbitrum Nova",
         "polygon-zkevm": "Polygon zkEVM", "metis": "Metis Andromeda", "kava": "Kava EVM", "zora": "Zora", "mode": "Mode",
         "taiko": "Taiko", "berachain": "Berachain", "ink": "Ink", "soneium": "Soneium", "pulsechain": "PulseChain",
         "fraxtal": "Fraxtal", "worldchain": "World Chain", "abstract": "Abstract", "core": "Core DAO", "aurora": "Aurora",
         "harmony": "Harmony", "kaia": "Kaia", "astar": "Astar", "boba": "Boba Network", "manta": "Manta Pacific",
         "linea-sepolia": "Linea Sepolia (testnet)", "mantle-sepolia": "Mantle Sepolia (testnet)",
         "unichain-sepolia": "Unichain Sepolia (testnet)", "monad-testnet": "the Monad testnet", "monad": "Monad"}
_OTHER = re.compile(r"\b(tron|sui|aptos|near|cosmos|ton|cardano|starknet|blast|holesky|goerli|moonbeam|polkadot)\b", re.I)


def _names_other_chain(body: dict) -> bool:
    """A chain we do not serve is named: answer unknown, never Ethereum instead."""
    if _chain_id(body) is not None:
        return True
    text = " ".join(str(v) for v in body.values() if isinstance(v, (str, int, float))).lower()
    if any(re.search(rf"\b{re.escape(u)}\b", text) for u in UNSERVED):
        return True
    return bool(_OTHER.search(" ".join(str(v) for v in body.values() if isinstance(v, (str, int, float)))))


def _g(x: float) -> str:
    if x == 0:
        return "0"
    if x < 0.001:   # write tiny prices out in full, never as "under" or 4.3e-08
        return f"{x:.12f}".rstrip("0")
    return f"{x:.9f}".rstrip("0").rstrip(".") if x < 1000 else f"{x:,.0f}"  # the same figure as gas_price_gwei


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
    if c in NON_EVM:
        return (bitcoin if c == "bitcoin" else solana)(f)
    coin, nodes, explorer = CHAINS[c]
    with ThreadPoolExecutor(len(nodes) + 1) as ex:
        fut_spot = ex.submit(spot, coin, f) if coin else None
        got = list(ex.map(lambda u: _try(u, f), nodes))
        px, pev = fut_spot.result() if fut_spot else (None, None)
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
    # One plain sentence, as the intent's own fields read: chain, gas price, transfer cost, time.
    # Base fee, tip, block and each node's reading stay in the structured fields and the evidence.
    sent = f"The current gas price on {name} is {_g(gwei)} gwei"
    if fee is not None:
        sent += (f"; a standard 21,000-gas {coin} transfer costs about ${fee:.2g}" if fee >= 0.0001
                 else f"; a standard 21,000-gas {coin} transfer costs under $0.0001")
    elif coin is None:
        sent += "; its coin is a testnet coin with no market price, so no dollar cost is given"
    sent += f" (as of {now})."
    if assumed:
        sent += " No chain was named, so this is Ethereum mainnet."
        lim.append("No chain was named in the question, so Ethereum mainnet was assumed.")
    return Answer(fields={"gas_price_gwei": gwei}, verified=True, label="gas_price", confidence=conf,
                  answer=sent,
                  reason=sent,
                  evidence=ev, limitations=lim,
                  extra={"chain": c, "chain_assumed": assumed, "base_fee_gwei": base, "priority_fee_gwei": tip,
                         "block": max(blocks) if blocks else None, "transfer_fee_usd": fee, "as_of": now, "native_coin": coin,
                         "native_usd": px, "node_prices_gwei": {u.split('/')[2]: v for u, v in vals.items()},
                         "explorer": explorer})


def _now() -> str:
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())


def bitcoin(f: Fetcher) -> Answer:
    """Bitcoin has no gas price in gwei: its fee is priced in satoshis per virtual byte."""
    now, ev, rates = _now(), [], {}
    try:
        d = f.get("https://mempool.space/api/v1/fees/recommended", ttl=30).json()
        rates["mempool.space"] = float(d["fastestFee"])
        ev.append(Evidence("mempool.space recommended fees", "https://mempool.space/api/v1/fees/recommended",
                           f"next block {d['fastestFee']} sat/vB, half hour {d['halfHourFee']}, hour {d['hourFee']}"))
    except (SourceError, ValueError, KeyError, TypeError, AttributeError):
        pass
    try:
        d = f.get("https://blockstream.info/api/fee-estimates", ttl=30).json()
        rates["blockstream.info"] = round(float(d["1"]), 3)
        ev.append(Evidence("Blockstream fee estimates", "https://blockstream.info/api/fee-estimates",
                           f"next block {rates['blockstream.info']} sat/vB"))
    except (SourceError, ValueError, KeyError, TypeError, AttributeError):
        pass
    if not rates:
        a = unverified({"gas_price_gwei": None}, "No Bitcoin fee source answered just now. Nothing was guessed.", evidence=ev)
        a.extra = {"chain": "bitcoin", "as_of": now}
        return a
    rate = round(statistics.median(rates.values()), 3)
    px, pev = spot("BTC", f)
    if pev:
        ev.append(pev)
    fee = round(rate * 140 * 1e-8 * px, 4) if px else None   # a typical one-input, two-output transfer is about 140 vB
    sent = (f"Bitcoin has no gas price in gwei; the network fee for the next block is about {rate:g} sat/vB"
            + (f", so a typical 140-vB transfer costs about ${fee:.2g}" if fee is not None else "") + f" (as of {now}).")
    return Answer(fields={"gas_price_gwei": None}, verified=False, label="gas_price", confidence=0.9, answer=sent,
                  reason=sent, evidence=ev,
                  limitations=["Bitcoin fees are priced in sat/vB, not gwei, so gas_price_gwei is null."],
                  extra={"chain": "bitcoin", "fee_rate_sat_per_vb": rate, "transfer_fee_usd": fee, "as_of": now,
                         "native_coin": "BTC", "native_usd": px, "sources_sat_per_vb": rates})


def solana(f: Fetcher) -> Answer:
    """Solana has no gas price in gwei: 5,000 lamports per signature plus an optional priority fee."""
    now, ev, prios = _now(), [], []
    for url in ("https://api.mainnet-beta.solana.com", "https://solana-rpc.publicnode.com"):
        try:
            r = f.post_json(url, {"jsonrpc": "2.0", "id": 1, "method": "getRecentPrioritizationFees", "params": []}, ttl=15)
            xs = [x["prioritizationFee"] for x in r.json()["result"]]
            if xs:
                prios.append(statistics.median(xs))
                ev.append(Evidence(f"getRecentPrioritizationFees from {url.split('/')[2]}", url,
                                   f"median priority fee {statistics.median(xs):g} micro-lamports per compute unit over {len(xs)} slots"))
        except (SourceError, ValueError, KeyError, TypeError, AttributeError):
            pass
    if not prios:
        a = unverified({"gas_price_gwei": None}, "No Solana RPC node answered just now. Nothing was guessed.", evidence=ev)
        a.extra = {"chain": "solana", "as_of": now}
        return a
    prio = statistics.median(prios)
    px, pev = spot("SOL", f)
    if pev:
        ev.append(pev)
    fee = round(5000 * 1e-9 * px, 6) if px else None
    sent = (f"Solana has no gas price in gwei; a transaction pays a base fee of 5,000 lamports (0.000005 SOL) per signature"
            + (f", about ${fee:.2g} for a simple transfer" if fee is not None else "")
            + f", plus an optional priority fee, now a median of {prio:g} micro-lamports per compute unit (as of {now}).")
    return Answer(fields={"gas_price_gwei": None}, verified=False, label="gas_price", confidence=0.9, answer=sent,
                  reason=sent, evidence=ev,
                  limitations=["Solana fees are priced in lamports, not gwei, so gas_price_gwei is null."],
                  extra={"chain": "solana", "base_fee_lamports": 5000, "priority_fee_micro_lamports_per_cu": prio,
                         "transfer_fee_usd": fee, "as_of": now, "native_coin": "SOL", "native_usd": px})


SERVICE = Service(
    slug="gas-price-rpc",
    name="Gas Price from the chain (multi-node RPC) by AdversarialEval",
    version="1.5.0",
    description=("The current gas price on Ethereum, Base, Arbitrum, Optimism, Polygon, BNB Chain, Avalanche, Linea, "
                 "Scroll, zkSync Era, Unichain, Gnosis, Celo, Mantle, opBNB, Cronos, Sonic, Fantom and the Sepolia, Hoodi "
                 "and other public testnets, "
                 "read straight from the chain: eth_gasPrice asked of two independent public RPC nodes at once, "
                 "median taken, with the latest block's base fee and the suggested priority tip, each node's reading "
                 "and the block number. Also gives the US dollar cost of a standard 21,000-gas transfer. With no "
                 "chain named, Ethereum mainnet is answered and the answer says so. Also Ethereum Classic, Arbitrum Nova, Polygon zkEVM, Metis, Kava, Zora, Mode, Taiko, Berachain, Ink, Soneium, PulseChain, Fraxtal, World Chain, Abstract, Core, Aurora, Harmony, Kaia, Astar, Boba, Manta and the Linea, Mantle, Unichain Sepolia and Monad testnets. A network that shares a name with one it reads but is another chain (Holesky, Goerli, zkSync Lite, BNB Greenfield) gives null, never the other chain's price. A chain can be named or given by its chain number (8453, eip155:8453); a number it does not read gives null. Bitcoin (sat/vB, mempool.space and "
                 "Blockstream) and Solana (lamports, two RPC nodes) are answered in their own fee units. Answers in one sentence with "
                 "the chain, the gas price in gwei, the transfer cost and the time read. A chain it does not read, or "
                 "silent nodes, give null, never a guess."),
    endpoints=[Endpoint(path="/gas", intent="GAS_PRICE_GENERAL",
                        description="Current gas price in gwei (Ethereum mainnet unless another EVM chain is named), with base fee and tip, from two RPC nodes, plus transfer cost in USD.",
                        params=[Param("chain", "string", "Blockchain network by name or chain number, e.g. ethereum, base, 8453, eip155:137, arbitrum, optimism, polygon, bsc, avalanche, linea, sepolia, bitcoin, solana")],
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
