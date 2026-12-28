# VULNERABILITY_TRIAGE adapter r3: result (2026-12-28)

Rule frozen before training: `eval/RULE-vt-adapter-r3.md` (commit e059e89, amended 84af847 for the data gate,
before any training). **All five conditions hold; the adapter is to be registered.**

## Config

- Kit `telegraph-wasm-baseline` @ `702b82c` (`third_party/minicheck/kit`), unmodified; foundation `ec915083…b726`
  (MiniCheck-DeBERTa-v3-Large), base `--base-checkpoint ../foundation-ref/training-base`.
- Kit defaults: LoRA rank 8, alpha 16, query/value, lr 1e-4, 3 epochs, batch 1 x 16, seed 42, 512 tokens, CPU.
  torch 2.8.0 (CPU), transformers 4.56.0, peft 0.18.0.
- Data: `tools/adapters/nvd_fetch.py` (public NVD API 2.0, 11 windows 2016-2025) -> `tools/adapters/vt_pairs_r3.py`
  (seed 20261228): 960 train / 120 validation / 150 test, disjoint by CVE, test from 2025 only with 2 prompt,
  2 reference and 2 answer styles unseen in training. 534 private-pool CVEs and r2's 90 test CVEs excluded.
- Run: 09:35 to 13:56 UTC. Earlier starts that trained nothing or were cut off are kept in the run folder:
  `train-attempt0-no-torch.log`, `train-attempt1-torch-api.log` (environment), `train-attempt2-container-restart.log`
  (the container restarted 44 min in, before the first epoch ended; same settings relaunched).

## Results

| Measure | Result | Needed |
|---|---|---|
| Kit data gate (train) | PASS: surface probe 63.0%, length 60.4% | PASS |
| Validation accuracy, epochs 0/1/2 | 0.983 / 1.000 / 1.000 (loss 0.080 / 0.014 / 0.011) | |
| 1. Kit gate on the held-out test | **PASS**: 150/150, length baseline 61.3%, negative memorisation 2.7% | PASS |
| 2. r3 test, reference executor (`scripts/rehearse.sh`) | **150 / 150**, 10 requests, identity echoed each | >= 128 |
| 3. Champion 1439 on the same pairs (measured before r3 was scored) | 123 / 150 -> margin **+27** | >= +12 |
| 4a. r2 on the same pairs | 142 / 150 -> margin **+8** | >= +5 |
| 4b. r2's 90-pair test | r3 **90 / 90**, r2 89 / 90 | loses <= 2 |
| 5a. Export twice | identical bytes (sha256 `bbe0dc98…fa69` both) | identical |
| 5b. Executor twice, first 15 pairs | scores identical (runs `…135658Z`, `…144644Z`) | identical |

Baseline logs: `runs/baselines-r3-test.log`. The champion's package was downloaded from its registered URL and
its keccak checked (`bd292b05…231e`).

## Package

`evaluator/vt-judge-r3/VULNERABILITY_TRIAGE.safetensors`: keccak256
`0xf6b02024ec49eac254786d8ca9295a30c91b01e175c821576df95a8d41690a23`, 3,162,928 bytes, class judgment.
The kit's offline `adapterbuild lora` reports `class_mismatch` (its catalog says hybrid); the live node says
judgment, as for r2, which the node accepted and judged.

## Limits

- Our test is ours. r2 was +19 over 1439 on this test but only +1 on the node's 30 hidden pairs (25 vs 24), so
  a large margin here does not mean the node will rank r3 first. The node's pool for this intent has 119 rows
  from 2 contributors; we never saw or used them.
- Judging waits for the node's seed-epoch queue: challengers registered since 24 Dec were still waiting on 28 Dec.
