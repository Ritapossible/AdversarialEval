# Company Register Check (Brønnøysund, Sirene, GLEIF) by AdversarialEval

**Telegraph Miner registration 6678** · slug `company-register-check` · Season II Part 2 · Ethereum Sepolia testnet

Is this company registered, active and where: from the official Norwegian and French registers and GLEIF, flagging when a company is registered somewhere other than where it was asked.

| | |
|---|---|
| Canonical intent(s) | CORPORATE_REGISTRY_LOOKUP_GENERAL |
| Node validation (31 Dec 2026) | CORPORATE_REGISTRY_LOOKUP_GENERAL approved 3/3 |
| Node rank | rank 2 of 41 (epoch 320) |
| Status | active |
| Sources | Brønnøysund Register Centre (Norway), INSEE Sirene (France), GLEIF (terms in [`NOTICE.md`](../../NOTICE.md#part-2-miners-data-sources-and-terms-31-dec-2026)) |
| Price | free when called directly; $0.01 per answer through Telegraph |
| Network | Telegraph testnet node `devnode.telegraphprotocol.com`, Sepolia |

## Files

- Registered Miner YAML: [`miner/company-register-check.yaml`](../../miner/company-register-check.yaml)
- Code: [`providers/services/registry.py`](../../providers/services/registry.py) on the shared kit [`providers/`](../../providers/README.md)
- Truth cases: [`providers/cases/company-register-check.jsonl`](../../providers/cases/company-register-check.jsonl)

## Try it (free, direct)

```bash
# CORPORATE_REGISTRY_LOOKUP_GENERAL
curl -s -X POST https://adversarialeval.vercel.app/p/company-register-check/company \
  -H 'content-type: application/json' \
  -d '{"company": "Equinor ASA", "jurisdiction": "NO"}'
```
Answer on 31 Dec 2026: "EQUINOR ASA (923609016, NO) is active in Brønnøysund Register Centre: registered; matched by exact legal name."

Every answer leads with a plain sentence, then the intent's fields, `verified`, `evidence` (source URL and fetch time) and `limitations`.
When a source can't settle the question, the scored field is null and `verified` is false, never a guess.

## Test it

```bash
git clone https://github.com/Ritapossible/AdversarialEval && cd AdversarialEval
pip install -r requirements-ci.txt
python -m providers.kit.selftest company-register-check --url https://adversarialeval.vercel.app/p/company-register-check
```

Result against the live endpoint on 31 Dec 2026: **17/17 truth cases passed**, p50 761 ms median latency.
The same truth cases run on every push (`scripts/ci_local.sh`) and on a schedule against the live endpoint
([`miner-health.yml`](../../.github/workflows/miner-health.yml)).

## Limits

Testnet only; no real paid production use is claimed. Ranks change every scoring round, because each round asks one
question per intent. Answers reflect the sources at fetch time (cached up to 300 s).
Demo of all Part 2 Miners: https://adversarialeval.vercel.app/videos#part2-demo
