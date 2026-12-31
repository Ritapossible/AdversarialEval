# Sanctions List Screen (OFAC, UN, UK, EU, Canada) by AdversarialEval

**Telegraph Miner registration 6677** · slug `sanctions-list-screen` · Season II Part 2 · Ethereum Sepolia testnet

Screens a person, company, vessel or wallet against six official sanctions lists read from their publishers, with aliases and transliteration, and separates matches from possible matches.

| | |
|---|---|
| Canonical intent(s) | SANCTIONS_SCREENING_MATCH_GENERAL |
| Node validation (31 Dec 2026) | SANCTIONS_SCREENING_MATCH_GENERAL approved 5/5 |
| Node rank | rank 2 of 47 (epoch 320, top score 0.64 tied); rank 1 in epochs 287 and 308-309 |
| Status | active |
| Sources | OFAC SDN and non-SDN, UN Security Council, UK Sanctions List, Canada Consolidated Autonomous Sanctions List, EU financial sanctions list, read from their publishers (terms in [`NOTICE.md`](../../NOTICE.md#part-2-miners-data-sources-and-terms-31-dec-2026)) |
| Price | free when called directly; $0.01 per answer through Telegraph |
| Network | Telegraph testnet node `devnode.telegraphprotocol.com`, Sepolia |

## Files

- Registered Miner YAML: [`miner/sanctions-list-screen.yaml`](../../miner/sanctions-list-screen.yaml)
- Code: [`providers/services/sanctions.py`](../../providers/services/sanctions.py) on the shared kit [`providers/`](../../providers/README.md)
- Truth cases: [`providers/cases/sanctions-list-screen.jsonl`](../../providers/cases/sanctions-list-screen.jsonl)

## Try it (free, direct)

```bash
# SANCTIONS_SCREENING_MATCH_GENERAL
curl -s -X POST https://adversarialeval.vercel.app/p/sanctions-list-screen/screen \
  -H 'content-type: application/json' \
  -d '{"name": "Rosneft"}'
```
Answer on 31 Dec 2026: "Listed: "Rosneft" matches OPEN JOINT-STOCK COMPANY ROSNEFT OIL COMPANY (OFAC SDN; entity; UKRAINE-EO13662, RUSSIA-EO14024; id 17022; via alias) and 3 more listed entries."

Every answer leads with a plain sentence, then the intent's fields, `verified`, `evidence` (source URL and fetch time) and `limitations`.
When a source can't settle the question, the scored field is null and `verified` is false, never a guess.

## Test it

```bash
git clone https://github.com/Ritapossible/AdversarialEval && cd AdversarialEval
pip install -r requirements-ci.txt
python -m providers.kit.selftest sanctions-list-screen --url https://adversarialeval.vercel.app/p/sanctions-list-screen
```

Result against the live endpoint on 31 Dec 2026: **26/26 truth cases passed**, p50 158 ms median latency.
The same truth cases run on every push (`scripts/ci_local.sh`) and on a schedule against the live endpoint
([`miner-health.yml`](../../.github/workflows/miner-health.yml)).

## Limits

Testnet only; no real paid production use is claimed. Ranks change every scoring round, because each round asks one
question per intent. Answers reflect the sources at fetch time (cached up to 300 s).
Demo of all Part 2 Miners: https://adversarialeval.vercel.app/videos#part2-demo
