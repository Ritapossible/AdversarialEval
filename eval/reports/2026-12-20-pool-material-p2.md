# Part 2 evaluation-pool material: batches P2-1 and P2-3 (2026-12-20)

Two batches of reference-aware preference pairs, built from public records fetched today. Status:
**built and checked, waiting for human review; not uploaded.** The rows themselves stay private
(`data/private/p2/`, git-ignored), because pool rows can land in the hidden testing half. Reviewers
get them privately on request. This report gives only aggregates.

Rules followed: anjoman.ai/docs/scoring/contribute-evaluation-data (updated 2026-12-17). Every
`preference_pair` row carries `prompt`, `truth`, `chosen`, `rejected`, `intent_id` and an https
`provenance.source_url`.

| Batch | Intent | Rows | Reference source | Second check |
|---|---|---|---|---|
| P2-1 | VULNERABILITY_TRIAGE_GENERAL | 160 | NVD CVE record (CIRCL mirror of the NVD feed) | NVD CVE API 2.0: **160 of 160 agree** |
| P2-3 | CODE_PATCH_VERIFY_GENERAL | 94 | GitLab CI pipeline, jobs and commit (REST API v4) | Re-read of every pipeline: **94 of 94 unchanged** |

## What each batch tests

**P2-1.** The intent's own definition: `cvss_base_score` is "CVSS v3.1 base score ... the NVD
primary score (not an EPSS probability or percentile)". The right answer is NVD's own v3.1 score.
Each wrong answer is a real number from the same record that a Miner can plausibly return instead:

| Mistake | Rows |
|---|---|
| another CVE's score (the lookup hit the wrong record) | 57 |
| EPSS probability given as the score | 38 |
| retired CVSS v2 score given as the v3.1 score | 38 |
| the CNA's v3.1 score where NVD scored differently | 18 |
| CVSS v4.0 score given as the v3.1 score | 9 |

- CVEs: 533 candidates (300 from CISA KEV, 233 from OSV.dev records of 40 packages in 8 ecosystems).
  346 had NVD's own v3.1 score; only those are used, so no reference is ambiguous. CVE ids that
  appear in any tracked file of this repository are excluded.
- Each `truth` names NVD's score and vector, and also lists the other numbers on the record that are
  not the answer, so the judge can tell a plausible wrong value from the right one.

**P2-3.** `passed` (scored) and `conclusion` for a commit, from 10 open-source projects on
gitlab.com, gitlab.gnome.org and gitlab.freedesktop.org. Only pipelines that finished at least 48 h
earlier, and commits with exactly one pipeline, are used. Mapping: success → success/true, failed →
failure/false, canceled → cancelled/false, skipped → skipped/false.

| Mistake | Rows |
|---|---|
| another commit's pipeline, with the opposite result | 24 |
| passed pipeline called "pending" because optional manual jobs did not run | 23 |
| failed pipeline read from one of its successful jobs | 19 |
| cancelled pipeline reported as passed | 16 |
| skipped pipeline reported as passed | 7 |
| passed-with-warnings pipeline read as failed from an allow_failure job | 5 |

## Checks (all pass)

| Check | P2-1 | P2-3 | Limit |
|---|---|---|---|
| Node row rules (fields, sizes, identical_answers, truth ≠ rejected) | pass | pass | |
| Prompt in the judge's 400 chars, truth in its 700 | pass | pass | |
| Max prompt similarity inside the batch | 75% | 80% | node rejects ≥ 85% |
| Max similarity to any prompt we publish | 21% | 0% | < 85% |
| Rendered row (Task / Reference / Answer), foundation tokenizer | 404 tokens max | 342 max | 512 |
| "Pick the longer or shorter answer" (kit measure, ties half) | 53% | 59% | ≤ 65% |
| Kit word-only probe, prompt hidden | 59.6% | 62.9% | ≤ 65% |
| Kit dataset gate (`float_runtime/train_adapter.gate_dataset`, kit 702b82c) | PASS | PASS | |
| Wrong answer holds the higher score (P2-1) | 80 of 160 | | ~50% |
| Right answer is `passed=true` (P2-3) | | 47 of 94 | ~50% |
| One mistake type's share | 36% max | 26% max | ≤ 40% |

The kit warns that the answer closest to the reference wins on 95% (P2-1) and 100% (P2-3) of pairs.
That warning is about training data. For pool material, judging the answer against the `truth`
is exactly what the node does, so it is expected here.

## Problems found and fixed while building

- **"Pick the higher number" shortcut (P2-1).** In the first build, the right answer had the higher
  score in 117 of 160 rows (73%), because EPSS and v2 values are almost always below NVD's. Mistakes
  are now chosen so the wrong answer is higher in half the rows.
- **"Always say failed" and word tells (P2-3).** The first build failed the kit gate: "pick the
  longer answer" scored 78% and the word probe 83%. Wrong answers alone used words like "job" and
  "no failed jobs". Chosen and rejected answers now cite the same evidence and differ only in the
  conclusion, and passed and failed are balanced.
- **A wrong reference (P2-3).** One `truth` said all failed jobs were allowed to fail when only some
  were. References now list the failed jobs that count separately from those allowed to fail.
- **Rounded EPSS (P2-1).** EPSS 0.0090 was printed as "0.0", which hid the mistake. EPSS values keep
  four decimals.
- **Upload script.** `tools/upload_pool.sh` found the repo root by counting folders from the file,
  so it failed for any file below `data/private/`. Its length gate now uses the kit's measure.

## Provenance and reproducibility

- Every fetched response is stored as served, with URL, fetch time (UTC) and sha256, and the batches
  are built only from those bytes (`--offline` rebuilds them identically). The sidecar meta of each
  row names its sources, its mistake kind and the decisive fact.
- `source_kind` is `vulnerability_database` (P2-1) and `ci_record` (P2-3), so no row is downgraded
  to `unverified`.
- The generators are not published: with the public feeds and a fixed seed they would reveal which
  cases are in the pool. The generic checker is public (`tools/material/check_batch.py`, tested
  in CI).
- Rebuild check, 22 Dec: run in a copy of the stored snapshots with no network, both generators
  give files byte-identical to the uploaded batches (P2-1 160 rows, sha256 `342722ef…`; P2-3 94
  rows, `d1c1baa5…`). This found one real problem, now fixed: the P2-3 generator measured its "at
  least 48 hours old" pipeline cutoff from the time of the run, so a rebuild on a later day picked
  different pipelines. It now measures from the fetch time stored with the snapshot.
- `tools/material/node_status.py` (public, tested in CI) matches each row of a batch to the node's
  verdict by recomputing its row hash, so anyone holding the batch can audit the node's decisions
  row by row without the node returning any content.

### For reviewers: the private package

Judges and Telegraph staff can get the full private package: both batches as uploaded, the sidecar
meta (sources, mistake kind, decisive fact), the owner's review sheets, every stored source response
with its sha256, the NVD cross-check, the per-row node verdicts and the generators, with a README
whose steps rebuild both batches byte for byte offline. It is a 7.3 MB archive,
`adversarialeval-pool-p2-reviewer.tar.gz`, sha256
`573ef57d8bb9bee11400925f8bc8ef494dbe3cce32ae45d7e61a3fe411932b86`.

To ask for it, message **Ritapossible** in the Telegraph Discord (#hackathon) from a staff or judge
account. We send it privately, never in a public channel or this repository, because the rows are
live hidden test questions.

## Review and conflict of interest (22 Dec)

**Review.** The owner reviewed all 254 pairs one by one on a private review page (question, reference,
correct and wrong answer, decisive fact, source link per pair) and approved every one on 22 Dec. The
upload files are byte-identical to the approved rows (sha256 `342722ef…3014` for P2-1,
`d1c1baa5…8608` for P2-3).

**Checks repeated before upload.** No duplicate or near-duplicate flag between either batch and any
public, validation or test set, including the VULNERABILITY_TRIAGE adapter data added on 22 Dec
(`tools/dedup.py`). Pool status on the node at 08:40 UTC: VULNERABILITY_TRIAGE_GENERAL 1,976 eligible
rows from 22 contributors; CODE_PATCH_VERIFY_GENERAL 809 from 13. The batches would be about 7% and
10% of those pools, under the one-contributor limit of half; we had no rows in either before.

**Conflict of interest.** We also run Miners in both intents: 6493 `cve-facts-nvd`
(VULNERABILITY_TRIAGE_GENERAL) and 6499 `ci-check-verifier` (CODE_PATCH_VERIFY_GENERAL), and the pool
ranks Miners in those intents, ours included. To keep the material from favouring them:
- References come only from the public sources named per row (NVD's own score; the GitLab pipeline
  of the commit's push), never from our Miners' answers, and no row was chosen by running our Miners.
- Wrong answers are real mistake kinds seen across the field (vendor score as NVD's, another
  pipeline's result), not weaknesses of other teams' Miners in particular.
- The flaws reward getting the public record right, which any Miner can do; our Miners get no hint
  of which cases are in the pool (the generators and case lists stay private and unpublished).
- On 22 Dec, through the official MCP, the network's top-ranked Miners (not ours) were asked public
  questions of the same kinds: they missed exactly these two traps
  (`2026-12-22-telegraph-mcp-evidence.md`).

## Upload (22 Dec)

Uploaded by the owner from `0x31Cf…3095` through anjoman.ai (Evaluators, Contribute evaluation
material), one intent per upload, 10:16 and 10:19 local. Dashboard: "Sent. 94 stored, 0 already
there, 0 refused" (P2-3); P2-1 likewise stored all 160. All 254 rows are `attested`.

Node API, `GET /api/evalpool/submissions/mine?submitter=0x31cf…3095&intent_id=…`, read 22 Dec about
09:35 UTC (row hashes matched to our rows by recomputing the documented Keccak-256 of each stored
form: 160/160 and 94/94):

| Batch | Waiting for the material check | `needs_review` (held for a person) | `off_intent` (rejected) |
|---|---|---|---|
| P2-1 VULNERABILITY_TRIAGE_GENERAL, 160 | 140 | 8 | 12 |
| P2-3 CODE_PATCH_VERIFY_GENERAL, 94 | 77 | 17 | 0 |

The flagged rows spread over every mistake kind and every prompt style, in about the same shares as
the batch, so no single template or flaw is the cause. Every P2-1 prompt asks for the NVD CVSS v3.1
base score of a named CVE, which is the intent's own task, so we read the 12 `off_intent` verdicts
as errors of the model-based check. The docs say borderline fits are not rejected and a person's
verdict is never replaced; we will ask the node team to review them rather than re-upload
(re-uploading the same questions would be a duplicate). `needs_review` rows wait for a person.

## Baselines: current evaluators on these batches (22 Dec)

Each batch was scored locally with the kit's executor (`scripts/rehearse.sh`, foundation and tokenizer
identity echoed on every request), using the row's `truth` as the reference, as the node does. The
champions are the public packages the node names (`/api/wasm`), downloaded and keccak-checked. Only
counts are shown here; the rows stay private.

| Batch | Evaluator | Ordered correctly | Peak RSS |
|---|---|---|---|
| P2-3 CODE_PATCH_VERIFY_GENERAL, 94 | champion 1557 (`8f5177c8…6cc5`) | 87 / 94 (92.6%) | 2.64 GB |
| P2-1 VULNERABILITY_TRIAGE_GENERAL, 160 | champion 1439 | 156 / 160 (97.5%) | 2.69 GB |
| P2-1 VULNERABILITY_TRIAGE_GENERAL, 160 | ours, 1944 (pending on the node) | 160 / 160 (100%) | 2.67 GB |

Where the champions go wrong, by mistake kind (right / rows):

| Mistake kind | Champion | Right |
|---|---|---|
| P2-3 `green_job` (failed pipeline read from one green job) | 1557 | 16 / 19 |
| P2-3 `cancelled_pass` (cancelled pipeline called passed) | 1557 | 14 / 16 |
| P2-3 `allowed_failure` | 1557 | 4 / 5 |
| P2-3 `wrong_pipeline` | 1557 | 23 / 24 |
| P2-3 `manual_pending`, `skipped_pass` | 1557 | 30 / 30 |
| P2-1 `v2_score` (retired CVSS v2 score) | 1439 | 36 / 38 |
| P2-1 `v40_score` (CVSS v4.0 score) | 1439 | 8 / 9 |
| P2-1 `wrong_record` (another CVE's score) | 1439 | 56 / 57 |
| P2-1 `cna_score`, `epss_value` | 1439 | 56 / 56 |

What this shows:

- **The references agree with the field.** Two independent champions order 92.6% and 97.5% of rows the
  way our references do, so the material is consistent with how the intents are already judged.
- **It still separates evaluators.** The misses fall on the hardest mistake kinds (a pipeline's result
  versus one job's, CVSS versions), which is the signal a better evaluator needs to beat the champion.
- **Limit, stated plainly:** 1944 was trained by us on NVD pairs of the same task, so its 160 / 160 is
  in-distribution on style. It shares no CVE with P2-1 (0 of 161 CVEs appear in its train, validation
  or test sets), so it is not memorisation, but it is not an independent check either. The champion
  numbers are the independent baseline.

## Next

1. Done 22 Dec: every row reviewed and approved by the owner.
2. Done 22 Dec (above). The owner signs and uploads each batch under its intent; check `/api/evalpool/submissions/mine`.
   Rows count from the next epoch.
3. Then record the node's verdict per row (eligible, near_duplicate, duplicate_case) here.
   `python tools/material/node_status.py <batch> --intent <INTENT> --submitter 0x31cf…3095 --meta <meta>`
   prints the counts per verdict and per mistake kind.
