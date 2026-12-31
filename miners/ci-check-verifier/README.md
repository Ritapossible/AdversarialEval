# CI Check Verifier (GitHub checks, GitLab pipelines) by AdversarialEval

**Telegraph Miner registration 6499** · slug `ci-check-verifier` · Season II Part 2 · Ethereum Sepolia testnet

Answers whether a commit's CI really passed, from the GitHub check runs, commit statuses and Actions runs or the GitLab pipeline, and says so when there is no CI at all.

| | |
|---|---|
| Canonical intent(s) | CODE_PATCH_VERIFY_GENERAL |
| Node validation (31 Dec 2026) | CODE_PATCH_VERIFY_GENERAL approved 3/5 |
| Node rank | rank 6 of 21 (epoch 320); 2 of 19 in epoch 319 |
| Status | active |
| Sources | GitHub REST API (check runs, statuses, Actions), GitLab pipelines API (terms in [`NOTICE.md`](../../NOTICE.md#part-2-miners-data-sources-and-terms-31-dec-2026)) |
| Price | free when called directly; $0.01 per answer through Telegraph |
| Network | Telegraph testnet node `devnode.telegraphprotocol.com`, Sepolia |

## Files

- Registered Miner YAML: [`miner/ci-check-verifier.yaml`](../../miner/ci-check-verifier.yaml)
- Code: [`providers/services/cicheck.py`](../../providers/services/cicheck.py) on the shared kit [`providers/`](../../providers/README.md)
- Truth cases: [`providers/cases/ci-check-verifier.jsonl`](../../providers/cases/ci-check-verifier.jsonl)

## Try it (free, direct)

```bash
# CODE_PATCH_VERIFY_GENERAL
curl -s -X POST https://adversarialeval.vercel.app/p/ci-check-verifier/patch \
  -H 'content-type: application/json' \
  -d '{"patch": "https://github.com/Ritapossible/AdversarialEval/commit/ce117c05dd4c68ae29213b5f4cf41fd847568566"}'
```
Answer on 31 Dec 2026: "Ritapossible/AdversarialEval ce117c05dd4c: CI success."

Every answer leads with a plain sentence, then the intent's fields, `verified`, `evidence` (source URL and fetch time) and `limitations`.
When a source can't settle the question, the scored field is null and `verified` is false, never a guess.

## Test it

```bash
git clone https://github.com/Ritapossible/AdversarialEval && cd AdversarialEval
pip install -r requirements-ci.txt
python -m providers.kit.selftest ci-check-verifier --url https://adversarialeval.vercel.app/p/ci-check-verifier
```

Result against the live endpoint on 31 Dec 2026: **18/18 truth cases passed**, p50 699 ms median latency.
The same truth cases run on every push (`scripts/ci_local.sh`) and on a schedule against the live endpoint
([`miner-health.yml`](../../.github/workflows/miner-health.yml)).

## Limits

Testnet only; no real paid production use is claimed. Ranks change every scoring round, because each round asks one
question per intent. Answers reflect the sources at fetch time (cached up to 300 s).
Demo of all Part 2 Miners: https://adversarialeval.vercel.app/videos#part2-demo
