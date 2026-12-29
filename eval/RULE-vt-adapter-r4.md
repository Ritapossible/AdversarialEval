# Rule: VULNERABILITY_TRIAGE adapter r4 (frozen 2026-12-29, before training)

Committed with its data before the adapter is trained. Nothing here changes after training starts.

## Why

Registration 2323 (r3) was rejected on 29 Dec 12:19 UTC at the node's remote entry check: "the adapter
ordered 10 of 15 public pairs correctly (66.7%), below the 70% floor". The public pairs are other
contributors' rows and are not published, so the misses cannot be inspected. What we measured instead
(float scorer that reproduces the reference executor exactly: r3 150/150, champion 1439 123/150 on the r3
test):

| Pairs (never trained on) | r2 | r3 | champion 1439 |
|---|---|---|---|
| 60 P2-1 pool rows (our private batch, other formats) | 60 | 60 | 58 |
| 60 P2-5 pool rows (triage framing, KEV, EPSS) | 55 | 56 | 53 |
| 45 ranking pairs (this rule's test generator) | 43 | 44 | 37 |
| 65 pairs shown with no reference | 37 | 37 | 37 |

r3 is not weaker than r2 or the champion on anything we can build, so 10 of 15 may be a hard or noisy
sample. One gap is real, though: the node defines VULNERABILITY_TRIAGE_GENERAL as ranking "a set of
already-detected vulnerabilities ... by CVSS, known exploitation in the wild, and how critical the affected
asset is" (GET /engine/v1/intents), and r2 and r3 never trained on a ranking. r4 adds that.

## Data (`tools/adapters/vt_rank_r4.py`, seed 20261229)

- Public NVD records (the r3 fetch) and the public CISA KEV catalog. CVEs in our private pool batches (544)
  are excluded. No hidden node rows, no node-sent questions, no unpublished weights.
- 760 ranking pairs + 300 of r3's single-CVE train pairs = 1060 train; 100 + 30 = 130 validation;
  150 ranking test pairs. Ranking CVEs are split by hash, so test CVEs never appear in train or validation.
- 3 to 6 findings per prompt, each with an exposure (internet-facing, internal, isolated). The reference
  states the order and the rule (KEV first, then exposure, then NVD CVSS v3.1). Prompts stay within the
  node's 400-character question cut and references within its 700-character reference cut.
- 10 mistakes: CVSS-only order, KEV finding demoted, exposure ignored, adjacent swap, reversed order,
  misstated score, non-KEV called exploited, top finding dropped, invented CVE on top, no ranking at all.
  Chosen and rejected answers share one style and one wording for exploitation status.
- The test alone has 2 answer styles (table, Now/Next/Later tiers), 3 prompt headings and 4 asset names
  that training never sees.
- Kit data gate: PASS (surface probe 57.5%, length shortcut 54.5%, held-out leak 0.0%).

## The candidate (one run)

Kit `third_party/minicheck/kit` @ `702b82c`, unmodified. Kit defaults (LoRA rank 8, alpha 16, query/value,
lr 1e-4, batch 1 x 16, seed 42, 512 tokens, CPU, `--base-checkpoint ../foundation-ref/training-base`)
except **2 epochs** instead of 3, for time: r3's validation accuracy was already 1.000 after epoch 1.
One run; a crash for a technical reason is repeated with the same settings and reported.

## Conditions (all must hold to register r4; otherwise r3 is re-registered unchanged under a new hash)

1. Kit gate on the held-out test: PASS.
2. r4 ranking test (150): >= 140, and at least champion 1439 + 10 on the same pairs.
3. r3 single-CVE test (150): >= 145 (r3: 150).
4. The 120 pool rows above (P2-1 60 + P2-5 60): >= 114 (r3: 116).
5. Export twice: identical bytes. Reference executor twice on 15 pairs: identical scores, and its order
   agrees with the float scorer on those pairs.

Scores in 2 to 4 come from the float scorer (`/tmp` analysis script, kit render functions, package deltas
merged into the training base); condition 5 ties it to the executor.
