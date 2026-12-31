# VULNERABILITY_TRIAGE adapter r5: result against the frozen rule

Rule: `eval/RULE-vt-adapter-r5.md` (frozen 12-30, commit 8d38cde). Verdict: **NOT REGISTERED (condition 2 fails).**

## Config
Kit 702b82c unmodified; LoRA rank 8, alpha 16, lr 1e-4, batch 1x16, seed 42, 512 tokens, 2 epochs, CPU fp32.
Data generator `tools/adapters/vt_r5.py`, seed 20261230: train 2013, val 208, test 267.
First run was killed by a container restart at 20:37 UTC before step 1 (`train.crash1.log`, `RERUN.txt`);
identical rerun 20:38 to 00:30 UTC on 31 Dec. Val after epoch 0 0.9952; final val loss 0.0169.
Package `evaluator/vt-judge-r5/`: keccak256 0xfc0bc7ee804adefde3fccb83f9db17e046b10b75ed495ff051639ad53c57ea08,
sha256 ffc84bc84e21a1895d2ecca625b65de42aa9f32e25a0a87b1f8040137a343085.

## Scores (float scorer `eval/fscore_lora.py`, reproduces the executor)

| Set | r5 | r4 (2833) | 2388 (champion) |
|---|---|---|---|
| r5 test (267) | 265 | 249 | 263 |
| incumbent hand2 (40, MIT, eval only) | 40 | 40 | 39 |
| incumbent test2 (300, MIT, eval only) | 263 | 242 | 292 |
| r4 ranking test (150) | 144 | 146 | 130 |
| r3 single-CVE test (150) | 147 | 145 | n/a |
| pool P2-1 + P2-5 (120) | 117 | 116 | n/a |

## Conditions

| # | Condition | Result |
|---|---|---|
| 1 | Kit gate PASS | PASS (test 0.9925, length baseline 0.5524, neg. memorisation 0.0449) |
| 2 | r5 test >= 92% and >= 2388 + 10 | **FAIL**: 265 >= 246, but 2388 scores 263, so r5 needs 273 |
| 3 | r4 test >= 138 | PASS 144 |
| 4 | r3 test >= 140 | PASS 147 |
| 5 | pool >= 112 | PASS 117 |
| 6 | external 340 >= r4 + 10 (292) | PASS 303 |
| 7 | export twice identical; executor twice | exports identical; executor rehearsal not run (`tools/add_reference.py` cannot parse r5's sentence-style chosen answers, so `rehearse_batch.py` exits). Moot given condition 2 |

## Reading
r5 is a large step over r4 (+21 on the champion's later-dated set, +16 on our own test), but the champion
is as strong as r5 on our new question types (263 vs 265) and well ahead on its own data (331 vs 303 of 340).
The node needs a 2-pair win on a hidden 30-pair sample; r4 lost that 22 vs 23. Nothing here shows r5 would win
it, so by the rule, set before the run, r5 is not registered. 2388 stays incumbent.

## Addendum 12-31 12:40 UTC: owner decision to register r5, new incumbent 2851

The node now lists **2851** (author 0x8b22…5287) as canonical: "won … at 26 of 30 pairs vs the incumbent
(registration 2388) at 24 of 30". 2388 is superseded, so condition 2's comparison point is gone. Its package
is public (keccak 18dac350…ea8b, matches the node), scored here for evaluation only:

| Set | r5 | 2851 (new incumbent) | 2388 | r4 |
|---|---|---|---|---|
| r5 test (267) | **265** | 223 | 263 | 249 |
| hand2 (40) | **40** | 34 | 39 | 40 |
| test2 (300) | 263 | 220 | **292** | 242 |
| r4 ranking test (150) | **144** | 139 | 130 | 146 |
| older 90-pair test | **90** | 89 | n/a | 89 |

Condition 7 completed: executor twice on 15 r5 test pairs, 15/15 both times (the rehearsal needed the
`reference` field renamed to `truth`; package unchanged). Download URL @cc22bf5: 200, no redirect, keccak matches.
Owner decided to register r5. Caveat: offline sets have not predicted node samples (r4 led 2388 offline,
lost 22 vs 23 on the node; r3 scored 90/90 on the older test but failed the entry check 10/15).
