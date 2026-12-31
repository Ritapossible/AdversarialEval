# ASX Company Announcements (continuous disclosure, from the ASX's own list) by AdversarialEval

**Telegraph Miner registration 7054** · slug `asx-announcements` · Season II Part 2 · Ethereum Sepolia testnet

What an ASX company announced to the market in a period, with price-sensitive notices flagged, from the ASX's own list.

| | |
|---|---|
| Canonical intent(s) | REGULATORY_FILING_MONITOR_GENERAL |
| Node validation (31 Dec 2026) | REGULATORY_FILING_MONITOR_GENERAL: routed by the node without graded questions (inconclusive) |
| Node rank | not scored in epoch 320; rank 29 of 35 in epoch 319 |
| Status | active |
| Sources | The ASX's own announcements list (terms in [`NOTICE.md`](../../NOTICE.md#part-2-miners-data-sources-and-terms-31-dec-2026)) |
| Price | free when called directly; $0.01 per answer through Telegraph |
| Network | Telegraph testnet node `devnode.telegraphprotocol.com`, Sepolia |

## Files

- Registered Miner YAML: [`miner/asx-announcements.yaml`](../../miner/asx-announcements.yaml)
- Code: [`providers/services/asxannounce.py`](../../providers/services/asxannounce.py) on the shared kit [`providers/`](../../providers/README.md)
- Truth cases: [`providers/cases/asx-announcements.jsonl`](../../providers/cases/asx-announcements.jsonl)

## Try it (free, direct)

```bash
# REGULATORY_FILING_MONITOR_GENERAL
curl -s -X POST https://adversarialeval.vercel.app/p/asx-announcements/announcements \
  -H 'content-type: application/json' \
  -d '{"entity": "Qantas", "period": "last 30 days"}'
```
Answer on 31 Dec 2026: "QANTAS AIRWAYS LIMITED (ASX:QAN) made 1 announcement(s) to the ASX in the last 30 days (2026-12-01 to 2026-12-31), 0 of them marked price-sensitive. The latest: Court Approval of Qantas Flight Credits Settlement (2026-12-07)."

Every answer leads with a plain sentence, then the intent's fields, `verified`, `evidence` (source URL and fetch time) and `limitations`.
When a source can't settle the question, the scored field is null and `verified` is false, never a guess.

## Test it

```bash
git clone https://github.com/Ritapossible/AdversarialEval && cd AdversarialEval
pip install -r requirements-ci.txt
python -m providers.kit.selftest asx-announcements --url https://adversarialeval.vercel.app/p/asx-announcements
```

Result against the live endpoint on 31 Dec 2026: **2/2 truth cases passed**, p50 2152 ms median latency.
The same truth cases run on every push (`scripts/ci_local.sh`) and on a schedule against the live endpoint
([`miner-health.yml`](../../.github/workflows/miner-health.yml)).

## Limits

Testnet only; no real paid production use is claimed. Ranks change every scoring round, because each round asks one
question per intent. Answers reflect the sources at fetch time (cached up to 300 s).
Demo of all Part 2 Miners: https://adversarialeval.vercel.app/videos#part2-demo
