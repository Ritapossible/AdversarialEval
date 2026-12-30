# VULNERABILITY_TRIAGE adapter r4: result (2026-12-29)

Rule frozen before training: `eval/RULE-vt-adapter-r4.md` (commit 3ad9c2a). **All conditions hold; r4 is to be registered.**

## Config
- Kit `telegraph-wasm-baseline` @ `702b82c`, unmodified; foundation `ec915083…b726`, base `../foundation-ref/training-base`.
- Kit defaults except 2 epochs: LoRA rank 8, alpha 16, query/value, lr 1e-4, batch 1 x 16, seed 42, 512 tokens, CPU.
- Data: `tools/adapters/vt_rank_r4.py` (seed 20261229): 760 ranking + 300 r3 single-CVE train, 100 + 30 validation,
  150 ranking test (CVE-disjoint, 2 answer styles, 3 headings and 4 assets unseen in training). 544 private-pool CVEs excluded.
- Run 16:00 to 21:05 UTC, one run. Validation 0.9615 / 0.9692 (loss 0.137 / 0.117).

## Results
| Measure | Result | Needed |
|---|---|---|
| Kit data gate (train) | PASS: surface probe 57.5%, length 54.5%, held-out leak 0.0% | PASS |
| 1. Kit gate on the held-out test | **PASS** 0.9733, negative memorisation 0.0 | PASS |
| 2. r4 ranking test (float) | **146 / 150**; champion 1439 130 / 150 -> margin **+16** | >= 140, >= +10 |
| 3. r3 single-CVE test (float) | **145 / 150** (r3 150) | >= 145 |
| 4. Pool samples P2-1 60 + P2-5 60 (float) | **116 / 120** (60 + 56; r3 116) | >= 114 |
| 5a. Export twice | identical (sha256 `14b963cd…8506`) | identical |
| 5b. Executor twice, first 15 r4 test pairs | 15/15 both, scores identical, order agrees with float; peak RSS 2.68 GB | identical, agrees |

Float scorer: `eval/fscore_lora.py` (reproduces the executor on the r3 test: r3 150/150, champion 123/150).

## Package
`evaluator/vt-judge-r4/VULNERABILITY_TRIAGE.safetensors`: keccak256
`0xc538d026e3e0120b9e81c01920df317131466c668a62154da73f561a1192e74c`, 3,162,928 bytes, class judgment.

## Limits
- r3 also scored well on everything we could build, yet got 10 of 15 on the node's public pairs. Our tests
  cannot see those pairs, so r4 can fail the entry check too. r4 covers the intent's stated task (ranking) that
  r3 never trained on.
- Judging follows the node's queue (about 230 waiting, about 217 judged a day on 29 Dec).

## Node result (read 30 Dec 19:19 UTC, GET /api/wasm/2833)

```
activation_status: rejected   stage: rejected   eval_score: 0.73333335   updated_at: 2026-12-30T16:22:44Z
rejection_reason: lost the competition for VULNERABILITY_TRIAGE: won 22 of 30 pairs, not at least 2 more
than the incumbent (registration 2388) at 23 of 30 on the same sample
```

r4 passed the entry check (the 70% public-pair floor that r3 missed) and reached the competition. On
the node's 30-pair sample it scored 22/30 against the incumbent's 23/30; activation needs incumbent + 2
(25/30). On our own held-out test it led the champion 146/150 to 130/150, so the node's sample differs
from our test distribution. We do not see the node's rows and do not try to.
