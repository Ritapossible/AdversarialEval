# ASX Company Facts (market cap, volume, P/E, dividends, from the ASX) by AdversarialEval

**Telegraph Miner registration 7055** · slug `asx-company-facts` · Season II Part 2 · Ethereum Sepolia testnet

Market cap, volume, P/E, EPS, dividends with franking and the 52-week range for an ASX company, from the ASX.

| | |
|---|---|
| Canonical intent(s) | FINANCIAL_DATA_GENERAL |
| Node validation (31 Dec 2026) | FINANCIAL_DATA_GENERAL: routed by the node without graded questions (inconclusive) |
| Node rank | rank 12 of 21 (epoch 320); 2 of 16 in epoch 319 |
| Status | active |
| Sources | The ASX's public research service (terms in [`NOTICE.md`](../../NOTICE.md#part-2-miners-data-sources-and-terms-31-dec-2026)) |
| Price | free when called directly; $0.01 per answer through Telegraph |
| Network | Telegraph testnet node `devnode.telegraphprotocol.com`, Sepolia |

## Files

- Registered Miner YAML: [`miner/asx-company-facts.yaml`](../../miner/asx-company-facts.yaml)
- Code: [`providers/services/asxfacts.py`](../../providers/services/asxfacts.py) on the shared kit [`providers/`](../../providers/README.md)
- Truth cases: [`providers/cases/asx-company-facts.jsonl`](../../providers/cases/asx-company-facts.jsonl)

## Try it (free, direct)

```bash
# FINANCIAL_DATA_GENERAL
curl -s -X POST https://adversarialeval.vercel.app/p/asx-company-facts/facts \
  -H 'content-type: application/json' \
  -d '{"asset": "BHP"}'
```
Answer on 31 Dec 2026: "BHP GROUP LIMITED (ASX:BHP): market cap 192.23 billion USD, traded 326.28 million USD today."

Every answer leads with a plain sentence, then the intent's fields, `verified`, `evidence` (source URL and fetch time) and `limitations`.
When a source can't settle the question, the scored field is null and `verified` is false, never a guess.

## Test it

```bash
git clone https://github.com/Ritapossible/AdversarialEval && cd AdversarialEval
pip install -r requirements-ci.txt
python -m providers.kit.selftest asx-company-facts --url https://adversarialeval.vercel.app/p/asx-company-facts
```

Result against the live endpoint on 31 Dec 2026: **1/1 truth cases passed**, p50 1465 ms median latency.
The same truth cases run on every push (`scripts/ci_local.sh`) and on a schedule against the live endpoint
([`miner-health.yml`](../../.github/workflows/miner-health.yml)).

## Limits

Testnet only; no real paid production use is claimed. Ranks change every scoring round, because each round asks one
question per intent. Answers reflect the sources at fetch time (cached up to 300 s).
Demo of all Part 2 Miners: https://adversarialeval.vercel.app/videos#part2-demo
