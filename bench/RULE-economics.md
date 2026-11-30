# Rule: AI provider performance and economics, reassessed (round 5, frozen 2026-11-30, before any round-5 call)

The question for NVIDIA use case 22: for one real business workload, what does a correctly fulfilled
task cost from each competing provider, how reliable and fast is each, and does a small NVIDIA model
match larger ones? Does the answer change as the market changes?

## Workload and grading (unchanged from rule v2)

- **Cases:** `bench/cases-v2.json`, the same 46 security-review cases as rounds 2 to 4 (22 Nov). This
  round uses the 38 answerable and unknown cases: 24 package, 12 code, 2 unknown. The 8 format
  probes are skipped, to save spend.
- **Grading:** the v2 grader, unchanged (`bench/benchlib.py`: `grade`, `charged_onchain`).
- **Scoring:** `bench/score_v2.py` scores round 5 exactly as it scored rounds 2 to 4.

## Round 5 targets (fixed now, from the node's epoch-90 ranking)

| Target | Why |
|---|---|
| `9002` txlens | the node's rank 1 for `SECURITY_REVIEW_GENERAL` (score 0.2196) |
| `20260828` a1-preflight | rank 2 (0.1352), and the most accurate miner in rounds 2 to 4 |
| `29112026` Nemotron Security Reviewer | our NVIDIA Nemotron miner (registration 6231), rank 10 in epoch 89. Disclosed as ours |
| auto-routed | Anjoman's ranked route (`/engine/ask`), the default a buyer gets |

- **The rail:** every call goes through Anjoman (`/engine/ask/<miner>`, or `/engine/ask` when
  auto-routed), paid from our escrow. The escrow receipt is the charge.
- **One attempt per case and target.** Each target runs its cases one at a time; the four targets
  run in parallel.
- **Cap:** $2.00.

## Reported (the economics view)

Per target, round 5:
- correct of answerable, with a 95% Wilson interval;
- wrong and no answer;
- **reliability:** a valid verdict delivered, out of calls;
- charged USDC, and **cost per correct task**;
- median latency.

**Over time:** each provider's rounds 2 to 5, to show whether the ranking and the economics move.

**Ranking:** whether the node's rank orders providers the way measured correctness does.

**NVIDIA small against large,** from the 29 Nov runs (unchanged, cited): Nemotron 3.5 Bolt against
Nemotron 3 Ultra 550B on the same 46 cases.

**Raw records:** `bench/out/round-5/`.

## Limits stated in advance

- **One workload** (security review), testnet USDC, one round of 38 cases. The intervals are wide.
- **Model token costs** on NVIDIA's hosted API were free here, so the small-against-large comparison
  is reported in accuracy and latency, not dollars.
