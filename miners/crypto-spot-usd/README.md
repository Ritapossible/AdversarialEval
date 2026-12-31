# Crypto Spot USD (median of exchanges and aggregates) by AdversarialEval

**Telegraph Miner registration 7129** · slug `crypto-spot-usd` · Season II Part 2 · Ethereum Sepolia testnet

The spot price of a coin in USD: the median of six exchanges and aggregators, leaving out outliers over 0.5%.

| | |
|---|---|
| Canonical intent(s) | CRYPTO_PRICE_USD |
| Node validation (31 Dec 2026) | CRYPTO_PRICE_USD approved 3/3 |
| Node rank | rank 21 of 41, score 0.97 (epoch 320) |
| Status | active |
| Sources | Coinbase, Kraken, Bitstamp, CoinGecko, Coinpaprika, DefiLlama (terms in [`NOTICE.md`](../../NOTICE.md#part-2-miners-data-sources-and-terms-31-dec-2026)) |
| Price | free when called directly; $0.01 per answer through Telegraph |
| Network | Telegraph testnet node `devnode.telegraphprotocol.com`, Sepolia |

## Files

- Registered Miner YAML: [`miner/crypto-spot-usd.yaml`](../../miner/crypto-spot-usd.yaml)
- Code: [`providers/services/cryptoprice.py`](../../providers/services/cryptoprice.py) on the shared kit [`providers/`](../../providers/README.md)
- Truth cases: [`providers/cases/crypto-spot-usd.jsonl`](../../providers/cases/crypto-spot-usd.jsonl)

## Try it (free, direct)

```bash
# CRYPTO_PRICE_USD
curl -s -X POST https://adversarialeval.vercel.app/p/crypto-spot-usd/price \
  -H 'content-type: application/json' \
  -d '{"symbol": "BTC"}'
```
Answer on 31 Dec 2026: "The current price of BTC is 49055.8 US dollars."

Every answer leads with a plain sentence, then the intent's fields, `verified`, `evidence` (source URL and fetch time) and `limitations`.
When a source can't settle the question, the scored field is null and `verified` is false, never a guess.

## Test it

```bash
git clone https://github.com/Ritapossible/AdversarialEval && cd AdversarialEval
pip install -r requirements-ci.txt
python -m providers.kit.selftest crypto-spot-usd --url https://adversarialeval.vercel.app/p/crypto-spot-usd
```

Result against the live endpoint on 31 Dec 2026: **2/2 truth cases passed**, p50 571 ms median latency.
The same truth cases run on every push (`scripts/ci_local.sh`) and on a schedule against the live endpoint
([`miner-health.yml`](../../.github/workflows/miner-health.yml)).

## Limits

Testnet only; no real paid production use is claimed. Ranks change every scoring round, because each round asks one
question per intent. Answers reflect the sources at fetch time (cached up to 10 s).
Demo of all Part 2 Miners: https://adversarialeval.vercel.app/videos#part2-demo
