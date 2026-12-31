# US Share Price (two-feed check) by AdversarialEval

**Telegraph Miner registration 7384** · slug `us-share-price` · Season II Part 2 · Ethereum Sepolia testnet

The last price of a US share from two independent market-data feeds.

| | |
|---|---|
| Canonical intent(s) | STOCK_PRICE_US_EQUITY |
| Node validation (31 Dec 2026) | STOCK_PRICE_US_EQUITY approved 1/1 |
| Node rank | rank 19 of 24, score 0.955 (epoch 320) |
| Status | active |
| Sources | Yahoo Finance chart quote, TradingView scanner (terms in [`NOTICE.md`](../../NOTICE.md#part-2-miners-data-sources-and-terms-31-dec-2026)) |
| Price | free when called directly; $0.01 per answer through Telegraph |
| Network | Telegraph testnet node `devnode.telegraphprotocol.com`, Sepolia |

## Files

- Registered Miner YAML: [`miner/us-share-price.yaml`](../../miner/us-share-price.yaml)
- Code: [`providers/services/usprice.py`](../../providers/services/usprice.py) on the shared kit [`providers/`](../../providers/README.md)
- Truth cases: [`providers/cases/us-share-price.jsonl`](../../providers/cases/us-share-price.jsonl)

## Try it (free, direct)

```bash
# STOCK_PRICE_US_EQUITY
curl -s -X POST https://adversarialeval.vercel.app/p/us-share-price/price \
  -H 'content-type: application/json' \
  -d '{"ticker": "AAPL"}'
```
Answer on 31 Dec 2026: "AAPL last traded at 336.5719 US dollars."

Every answer leads with a plain sentence, then the intent's fields, `verified`, `evidence` (source URL and fetch time) and `limitations`.
When a source can't settle the question, the scored field is null and `verified` is false, never a guess.

## Test it

```bash
git clone https://github.com/Ritapossible/AdversarialEval && cd AdversarialEval
pip install -r requirements-ci.txt
python -m providers.kit.selftest us-share-price --url https://adversarialeval.vercel.app/p/us-share-price
```

Result against the live endpoint on 31 Dec 2026: **8/8 truth cases passed**, p50 246 ms median latency.
The same truth cases run on every push (`scripts/ci_local.sh`) and on a schedule against the live endpoint
([`miner-health.yml`](../../.github/workflows/miner-health.yml)).

## Limits

Testnet only; no real paid production use is claimed. Ranks change every scoring round, because each round asks one
question per intent. Answers reflect the sources at fetch time (cached up to 30 s).
Demo of all Part 2 Miners: https://adversarialeval.vercel.app/videos#part2-demo
