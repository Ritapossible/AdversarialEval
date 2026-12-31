# ASX Share Price (exchange quote, Yahoo cross-check) by AdversarialEval

**Telegraph Miner registration 7043** · slug `asx-share-price` · Season II Part 2 · Ethereum Sepolia testnet

The last price of an ASX share from the exchange's own quote, cross-checked with Yahoo. STOCK_PRICE_ASX_EQUITY is a new intent we proposed and the owner registered.

| | |
|---|---|
| Canonical intent(s) | STOCK_PRICE_ASX_EQUITY |
| Node validation (31 Dec 2026) | STOCK_PRICE_ASX_EQUITY approved 5/5 |
| Node rank | rank 3 of 14, score 1.0 (epoch 320) |
| Status | active |
| Sources | The ASX's public delayed quote, cross-checked with Yahoo Finance (terms in [`NOTICE.md`](../../NOTICE.md#part-2-miners-data-sources-and-terms-31-dec-2026)) |
| Price | free when called directly; $0.01 per answer through Telegraph |
| Network | Telegraph testnet node `devnode.telegraphprotocol.com`, Sepolia |

## Files

- Registered Miner YAML: [`miner/asx-share-price.yaml`](../../miner/asx-share-price.yaml)
- Code: [`providers/services/asxquote.py`](../../providers/services/asxquote.py) on the shared kit [`providers/`](../../providers/README.md)
- Truth cases: [`providers/cases/asx-share-price.jsonl`](../../providers/cases/asx-share-price.jsonl)

## Try it (free, direct)

```bash
# STOCK_PRICE_ASX_EQUITY
curl -s -X POST https://adversarialeval.vercel.app/p/asx-share-price/price \
  -H 'content-type: application/json' \
  -d '{"ticker": "CBA"}'
```
Answer on 31 Dec 2026: "The last traded price of COMMONWEALTH BANK OF AUSTRALIA. (CBA) on the ASX is 160.59 Australian dollars."

Every answer leads with a plain sentence, then the intent's fields, `verified`, `evidence` (source URL and fetch time) and `limitations`.
When a source can't settle the question, the scored field is null and `verified` is false, never a guess.

## Test it

```bash
git clone https://github.com/Ritapossible/AdversarialEval && cd AdversarialEval
pip install -r requirements-ci.txt
python -m providers.kit.selftest asx-share-price --url https://adversarialeval.vercel.app/p/asx-share-price
```

Result against the live endpoint on 31 Dec 2026: **3/3 truth cases passed**, p50 469 ms median latency.
The same truth cases run on every push (`scripts/ci_local.sh`) and on a schedule against the live endpoint
([`miner-health.yml`](../../.github/workflows/miner-health.yml)).

## Limits

Testnet only; no real paid production use is claimed. Ranks change every scoring round, because each round asks one
question per intent. Answers reflect the sources at fetch time (cached up to 300 s).
Demo of all Part 2 Miners: https://adversarialeval.vercel.app/videos#part2-demo
