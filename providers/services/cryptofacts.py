"""Crypto asset market data from CoinGecko's public API, for FINANCIAL_DATA_GENERAL questions the ASX cannot answer.

Used by asx-company-facts when the asset is not an ASX-listed company. A coin is chosen only when the
question names it exactly, by its name or ticker symbol ("Bitcoin", "BTC", "ethereum", "Solana (SOL)"),
and only among coins CoinGecko ranks in the top MAX_RANK by market cap, so a look-alike token never stands
in for a company or a well-known coin. A name that matches several ranked coins takes the highest-ranked
one, and the answer names it. Anything else is not found, never guessed.

Data provided by CoinGecko (https://www.coingecko.com), public API, used with attribution.
"""
from __future__ import annotations

import re
import urllib.parse

from ..kit.answer import Answer, Evidence
from ..kit.http import Fetcher, SourceError

CG = "https://api.coingecko.com/api/v3"
SEARCH = CG + "/search?query={q}"
MARKETS = CG + "/coins/markets?vs_currency=usd&ids={ids}&price_change_percentage=24h"
PAGE = "https://www.coingecko.com/en/coins/{id}"
MAX_RANK = 300
CRYPTO_WORDS = re.compile(r"\b(crypto(?:currency)?|token|coin|stablecoin|blockchain|on[\s-]?chain)\b", re.I)
NOISE = re.compile(r"\b(the|a|an|crypto(?:currency)?|tokens?|coins?|price|market\s*cap(?:italisation|italization)?|of|"
                   r"usd|in|us|dollars?|network|protocol|what|what's|whats|is|are|was|how|much|current|currently|now|"
                   r"today|today's|latest|worth|total|volume|24h|24-hour|trading|value|give|me|tell|and|its|"
                   r"right|for|please)\b|'s\b|\?", re.I)


def wants_crypto(text: str) -> bool:
    """The question says it is about a crypto asset, so the ASX is not asked first."""
    return bool(CRYPTO_WORDS.search(text))


def _clean(text: str) -> tuple[str, str | None]:
    """(name, symbol in brackets if given): 'Solana (SOL)' -> ('Solana', 'SOL')."""
    sym = None
    m = re.search(r"\(([A-Za-z0-9]{2,10})\)", text)
    if m:
        sym, text = m.group(1), text[:m.start()] + text[m.end():]
    text = re.sub(r"[^\w\s.-]", " ", NOISE.sub(" ", text))
    return re.sub(r"\s+", " ", text).strip(), sym


def find(text: str, f: Fetcher) -> tuple[dict | None, str]:
    """(CoinGecko search hit, how it matched) or (None, why not)."""
    name, sym = _clean(text)
    if not name and not sym:
        return None, "no name left after removing generic words"
    r = f.get(SEARCH.format(q=urllib.parse.quote(sym or name)), ttl=3600)
    if r.status == 429:
        raise SourceError("CoinGecko rate-limited the request (HTTP 429)")
    if r.status != 200:
        raise SourceError(f"CoinGecko search answered HTTP {r.status}")
    coins = [c for c in (r.json().get("coins") or []) if isinstance(c.get("market_cap_rank"), int)
             and c["market_cap_rank"] <= MAX_RANK]
    low = name.lower()
    by_name = [c for c in coins if str(c.get("name", "")).lower() == low or str(c.get("id", "")).lower() == low]
    by_sym = [c for c in coins if str(c.get("symbol", "")).lower() == (sym or name).lower()]
    for hits, how in ((by_name, "exact name"), (by_sym, "ticker symbol")):
        if hits:
            hits.sort(key=lambda c: c["market_cap_rank"])
            return hits[0], how
    return None, f"no coin in CoinGecko's top {MAX_RANK} is named or tickered {sym or name!r}"


def answer(hit: dict, how: str, f: Fetcher, metrics_wanted: list[str]) -> Answer | None:
    r = f.get(MARKETS.format(ids=urllib.parse.quote(hit["id"])), ttl=120)
    if r.status == 429:
        raise SourceError("CoinGecko rate-limited the request (HTTP 429)")
    if r.status != 200:
        raise SourceError(f"CoinGecko markets answered HTTP {r.status}")
    rows = r.json() if isinstance(r.json(), list) else []
    m = next((x for x in rows if x.get("id") == hit["id"]), None)
    if not m:
        return None
    cap, vol, price = m.get("market_cap"), m.get("total_volume"), m.get("current_price")
    cap = round(cap) if isinstance(cap, (int, float)) and cap > 0 else None
    vol = round(vol) if isinstance(vol, (int, float)) and vol >= 0 else None
    bits = []
    if isinstance(price, (int, float)):
        bits.append(f"price {price:,.6g} USD")
    if isinstance(m.get("price_change_percentage_24h"), (int, float)):
        bits.append(f"24h change {m['price_change_percentage_24h']:+.2f}%")
    if m.get("market_cap_rank"):
        bits.append(f"market cap rank {m['market_cap_rank']}")
    for k, label in (("circulating_supply", "circulating supply"), ("total_supply", "total supply"),
                     ("max_supply", "max supply")):
        if isinstance(m.get(k), (int, float)):
            bits.append(f"{label} {m[k]:,.0f} {str(m.get('symbol', '')).upper()}")
    if isinstance(m.get("fully_diluted_valuation"), (int, float)):
        bits.append(f"fully diluted valuation {m['fully_diluted_valuation']:,.0f} USD")
    if isinstance(m.get("ath"), (int, float)):
        bits.append(f"all-time high {m['ath']:,.6g} USD ({str(m.get('ath_date', ''))[:10]})")
    if "range" in metrics_wanted and isinstance(m.get("high_24h"), (int, float)) and isinstance(m.get("low_24h"), (int, float)):
        bits.insert(0, f"24h range {m['low_24h']:,.6g} to {m['high_24h']:,.6g} USD")
    who = f"{m.get('name')} ({str(m.get('symbol', '')).upper()})"
    as_of = m.get("last_updated")
    sent = f"{who}: market cap {_bn(cap)} USD" if cap else f"{who}: market cap not reported"
    if vol is not None:
        sent += f", 24h trading volume {_bn(vol)} USD"
    sent += f" (CoinGecko, {str(as_of or '')[:16].replace('T', ' ')} UTC)."
    page = PAGE.format(id=hit["id"])
    return Answer(fields={"asset": who, "market_cap_usd": cap, "volume_24h_usd": vol, "metrics": "; ".join(bits) or None,
                          "as_of": as_of},
                  verified=cap is not None, label="crypto-market-data", confidence=0.95 if cap else 0.5, answer=sent,
                  reason=f"{who} matched by {how} in CoinGecko's coin list and read from its markets data.",
                  evidence=[Evidence("CoinGecko markets data", page, f"market cap {cap} USD, 24h volume {vol} USD, as of {as_of}")],
                  limitations=["Crypto figures are CoinGecko's aggregate across exchanges, refreshed every few minutes; "
                               "other aggregators can differ by a few percent.",
                               "Data provided by CoinGecko."],
                  extra={"coingecko_id": hit["id"], "matched_by": how})


def _bn(x: float | None) -> str:
    if x is None:
        return "unknown"
    for div, word in ((1e12, "trillion"), (1e9, "billion"), (1e6, "million")):
        if x >= div:
            return f"{x / div:.2f} {word}"
    return f"{x:,.0f}"
