# FX Now USD/EUR, USD/SEK, USD/CAD (live mid-market) by AdversarialEval

**Telegraph Miner registration 7130** · slug `fx-now-usd` · Season II Part 2 · Ethereum Sepolia testnet

Live USD to EUR, SEK and CAD mid-market rates: the median of five feeds including the ECB.

| | |
|---|---|
| Canonical intent(s) | FX_NOW_EUR, FX_NOW_SEK, FX_NOW_CAD |
| Node validation (31 Dec 2026) | FX_NOW_EUR, FX_NOW_SEK, FX_NOW_CAD approved 1/1 each |
| Node rank | SEK rank 4 of 32 (epoch 318); EUR and CAD not scored recently |
| Status | active |
| Sources | ECB via Frankfurter, Coinbase, Kraken, ExchangeRate-API, FloatRates (terms in [`NOTICE.md`](../../NOTICE.md#part-2-miners-data-sources-and-terms-31-dec-2026)) |
| Price | free when called directly; $0.01 per answer through Telegraph |
| Network | Telegraph testnet node `devnode.telegraphprotocol.com`, Sepolia |

## Files

- Registered Miner YAML: [`miner/fx-now-usd.yaml`](../../miner/fx-now-usd.yaml)
- Code: [`providers/services/fxnow.py`](../../providers/services/fxnow.py) on the shared kit [`providers/`](../../providers/README.md)
- Truth cases: [`providers/cases/fx-now-usd.jsonl`](../../providers/cases/fx-now-usd.jsonl)

## Try it (free, direct)

```bash
# FX_NOW_EUR
curl -s -X POST https://adversarialeval.vercel.app/p/fx-now-usd/eur \
  -H 'content-type: application/json' \
  -d '{}'
```
Answer on 31 Dec 2026: "One US dollar buys 0.94473 EUR at the mid-market rate."

```bash
# FX_NOW_SEK
curl -s -X POST https://adversarialeval.vercel.app/p/fx-now-usd/sek \
  -H 'content-type: application/json' \
  -d '{}'
```
Answer on 31 Dec 2026: "One US dollar buys 10.604417 SEK at the mid-market rate."

```bash
# FX_NOW_CAD
curl -s -X POST https://adversarialeval.vercel.app/p/fx-now-usd/cad \
  -H 'content-type: application/json' \
  -d '{}'
```
Answer on 31 Dec 2026: "One US dollar buys 1.4434 CAD at the mid-market rate."

Every answer leads with a plain sentence, then the intent's fields, `verified`, `evidence` (source URL and fetch time) and `limitations`.
When a source can't settle the question, the scored field is null and `verified` is false, never a guess.

## Test it

```bash
git clone https://github.com/Ritapossible/AdversarialEval && cd AdversarialEval
pip install -r requirements-ci.txt
python -m providers.kit.selftest fx-now-usd --url https://adversarialeval.vercel.app/p/fx-now-usd
```

Result against the live endpoint on 31 Dec 2026: **3/3 truth cases passed**, p50 580 ms median latency.
The same truth cases run on every push (`scripts/ci_local.sh`) and on a schedule against the live endpoint
([`miner-health.yml`](../../.github/workflows/miner-health.yml)).

## Limits

Testnet only; no real paid production use is claimed. Ranks change every scoring round, because each round asks one
question per intent. Answers reflect the sources at fetch time (cached up to 30 s).
Demo of all Part 2 Miners: https://adversarialeval.vercel.app/videos#part2-demo
