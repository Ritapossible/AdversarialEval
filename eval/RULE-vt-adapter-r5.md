# Rule: VULNERABILITY_TRIAGE adapter r5 (frozen 2026-12-30, before training)

Committed with its data before the adapter is trained. Nothing here changes after training starts.

## Why

Registration 2833 (r4) passed the node's entry check, then lost the competition on 30 Dec 16:22 UTC:
"won 22 of 30 pairs, not at least 2 more than the incumbent (registration 2388) at 23 of 30 on the same
sample". The sample comes from the hidden half of the community evaluation pool (about 3,950 rows, 34
contributors; `GET /api/evalpool/status`), which no author sees. r4 trained on 1,060 pairs, mostly rankings
with full-sentence references. The incumbent's public README describes a wider mix: several question types
and short, checklist and full-sentence references. r5 builds that kind of breadth with our own generator
and our own data; no other team's data or weights are used for training.

## Data (`tools/adapters/vt_r5.py`, seed 20261230)

- Public sources only: GitHub Advisory Database records from the OSV bulk exports (CC BY 4.0), the r3 NVD
  fetch, and the CISA KEV catalog (CC0, fetched 30 Dec). CVEs in our private pool batches (544) are
  excluded. No hidden node rows, no node-sent questions, no unpublished weights.
- CVSS 3.1 base scores are computed from the advisory vector; the calculator matches NVD on all 10,981
  NVD records.
- Six question types: CVSS score and band, minimum safe version, is version V affected, CISA KEV status,
  CWE class, network/authentication access. Plus 200 r4 ranking and 100 r3 single-CVE train pairs (20 + 10
  in validation) so those skills are kept.
- Three reference styles in equal shares: terse, checklist ("A correct answer: ..."), full sentence.
- Mistakes change one fact: near value, far value, copy (the reference's wording with the fact changed),
  other metric (introduced version as the fix), another record's value, flipped yes/no, no answer.
- Train 2,013, validation 208, test 267. CVEs are split by the r4 hash, so test CVEs never appear in
  train or validation.
- Kit data gate: PASS (length shortcut 52.6%, surface probe 62.5%, held-out leak 4.3%).

## The candidate (one run)

Kit `third_party/minicheck/kit` @ `702b82c`, unmodified, same settings as r4: LoRA rank 8, alpha 16,
lr 1e-4, batch 1 x 16, seed 42, 512 tokens, CPU, `--base-checkpoint ../foundation-ref/training-base`,
**2 epochs**. One run; a crash for a technical reason is repeated with the same settings and reported.

## Conditions (all must hold to register r5; otherwise r5 is not registered)

1. Kit gate on the held-out test: PASS.
2. r5 test (267): >= 92%, and at least incumbent 2388 + 10 pairs on the same pairs.
3. r4 ranking test (150): >= 138 (r4: 146).
4. r3 single-CVE test (150): >= 140 (r4: 145).
5. Our 120 pool rows (P2-1 60 + P2-5 60): >= 112 (r4: 116).
6. External check, never trained on: the incumbent's public hand-written and later-dated test files
   (`hand2.jsonl` 40 + `test2.jsonl` 300, MIT). r5 >= r4 + 10 pairs on the 340. The incumbent's own score
   there is reported but not compared, since it was trained on the same generator.
7. Export twice: identical bytes. Reference executor twice on 15 pairs: identical scores, agreeing with
   the float scorer.

Scores in 2 to 6 come from `eval/fscore_lora.py` (kit render functions, package deltas merged into the
training base); condition 7 ties it to the executor.
