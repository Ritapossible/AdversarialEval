# Rule: VULNERABILITY_TRIAGE adapter r3 (frozen 2026-12-28, before training)

Committed with its data before the adapter is trained. Nothing here changes after training starts.

## Why

Registration 2065 (the r2 adapter, `eval/reports/2026-12-22-vt-adapter.md`) was judged on 28 Dec 03:44 UTC:
it won **25 of 30** node pairs against champion 1439's **24 of 30** on the same sample, and lost because a
challenger must win at least 2 more pairs than the incumbent. r2 scored 98.9% on our own test, so our test
was too close to our training: one family of mistakes (a wrong number in the same style) and few styles.
The node's pairs come from many pool contributors. r3 widens the data, not the method.

## Data (`tools/adapters/vt_pairs_r3.py`, seed 20261228; records from `tools/adapters/nvd_fetch.py`)

- Public NVD API 2.0 only: 11 publication windows 2016 to 2025, 10,981 CVEs NVD scored itself and 1,546
  it has not (CNA score only). No hidden node rows, no node-sent questions, no unpublished weights.
  CVEs in our private pool batches (534) and in r2's test set (90) are excluded.
- 960 train / 120 validation / 150 test pairs, disjoint by CVE. Test CVEs are from 2025 only; train and
  validation never see 2025. One pair in eight is a CVE NVD has not scored (null is right).
- Added over r2: 7 prompt styles (bare id, lower-case id, the raw request object, SOC and "not EPSS"
  questions), 4 reference styles (bare number, vector line, severity first, markdown), 4 answer styles
  (long analyst write-up with the score in the middle and an EPSS number beside it, bullets, "x/10", YAML),
  6 mistakes (vague answer with no number, an answer about the wrong CVE, a rounded or approximate score,
  a range, a percentage, NVD and CNA scores swapped in the same sentence as a right answer), and right
  answers that also quote the CNA and v2 numbers.
- The test alone has 2 prompt, 2 reference (YAML, analyst note) and 2 answer styles (table, markdown
  report) that training never sees.

## The candidate (one run, kit defaults)

Kit `third_party/minicheck/kit` @ `702b82c`, unmodified, as r2: LoRA rank 8, alpha 16, query/value,
lr 1e-4, 3 epochs, batch 1 x 16, seed 42, 512 tokens, CPU, `--base-checkpoint ../foundation-ref/training-base`.
One run; a crash for a technical reason is repeated with the same settings and reported.

## Baselines (reference executor, `scripts/rehearse.sh`, on the 150 test pairs)

Champion 1439 (package keccak `bd292b05…231e`, downloaded from its registered URL and hash-checked) and our
r2 (keccak `121786cd…1ebb`). They are measured alongside training because time is short; the conditions
below are written relative to them now, so their values cannot move the bar after the fact.

## When to register

Register if, and only if, all hold:

1. the kit's data gate passes on train, and its held-out gate passes;
2. on the 150 test pairs, r3 is right on at least 85% (128 pairs);
3. r3 wins at least 12 more test pairs than champion 1439 (the node's 2-of-30 margin is 6.7%; 12 of 150
   is 8%);
4. r3 wins at least 5 more test pairs than r2, and on r2's own 90-pair test (`data/test/vulnerability_triage.test.jsonl`)
   r3 loses no more than 2 pairs against r2's 89, so the widening costs nothing on what r2 did well;
5. the exported package passes the kit's checks and our executor answers a full batch bit-identically twice.

Otherwise, no registration, and the result is reported either way in `eval/reports/2026-12-28-vt-adapter-r3.md`.
Passing this rule does not mean the node accepts r3: it judges on its own hidden pairs.

## Hosting

One VPS serves one package. If r3 is registered, the VPS switches to it (`deploy/README.md`, "Switching the VM
to a new package"); 2065 is already rejected, so nothing needs deregistering first.

## Amendment before training (28 Dec, 08:40 to 09:10 UTC)

The first build (`e059e89`) failed the kit's dataset gate: a bag-of-words probe told right from wrong at
70.4% (limit 65%), because the new non-number mistakes used words only wrong answers had ("somewhere
between", "roughly") and only right answers quoted the old v2 score. The generator now writes those
mistakes in the score slot of the same answer style, adds severity-band context to right and wrong answers
alike, lets wrong answers quote the other scores too, and balances terse layouts both ways. Gate after the
fix: PASS, surface probe 63.0%, length shortcut 60.4%. Pair counts, splits, test-only styles and the
conditions above are unchanged; no model had been trained when this was changed.
