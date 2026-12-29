# Pool batch P2-5: VULNERABILITY_TRIAGE_GENERAL, triage questions (29 Dec 2026)

P2-5 is a new batch of 150 preference pairs for `VULNERABILITY_TRIAGE_GENERAL`. It replaces nothing
and rewords nothing: P2-1 stays as uploaded, and P2-5 uses none of P2-1's CVEs. The rows stay
private (git-ignored). This report gives only counts and method.

## Why P2-1 was mostly rejected, and what P2-5 changes

The node marked 116 of P2-1's 160 rows `off_intent` (quality rules `evalpool-quality-v2`). The
other 44 are in `needs_review`. P2-1 asked one thing: a CVE's CVSS v3.1 score. We matched each row
to its node verdict by `row_hash` (`tools/material/node_status.py`) and compared the two groups:

| Word in the prompt | Admitted with it | Admitted without it |
|---|---|---|
| "triage" | 16 of 32 (50%) | 28 of 128 (22%) |
| "priorit…" | 7 of 16 (44%) | 37 of 144 (26%) |

Flaw kind, answer style and source feed made no difference (64–76% rejected in every group). A
bare score lookup reads as the node's other intent, `CVE_LOOKUP_CVSS`, whose fixed question is
"What is the CVSS v3.1 base score of {key}?". This is a measured association, not a published
rule: the node doesn't publish how `off_intent` is decided.

P2-5 therefore asks for a **triage decision**. Every prompt asks to triage or prioritise a CVE.
Every answer gives the intent's scored field, NVD's primary CVSS v3.1 base score, together with
known exploitation (CISA KEV), EPSS and the fix priority those facts give under one stated rule.

## Sources (all re-read 29 Dec 2026, url + fetch time + sha256 per row in the sidecar)

| Fact | Source |
|---|---|
| NVD's own CVSS v3.1 score, vector, other scores on record | NVD record via CIRCL's mirror of the NVD feed |
| Known exploited, date added, due date | CISA Known Exploited Vulnerabilities catalogue (JSON feed) |
| Exploit probability | FIRST EPSS API |
| Second source for every score | NVD API 2.0: **150 of 150 agree** |

Priority rule, stated in every reference: listed in KEV, fix now; else NVD 9.0 or more, fix this
cycle; 7.0 to 8.9, schedule; else routine.

## The batch

150 rows, 150 distinct CVEs, 99 of them in CISA KEV. Twelve question forms, three answer styles
(JSON fields, one triage sentence, `key: value` lines), each used equally.

Each row is a minimal pair: the correct and the wrong answer share one template and differ in one
decisive, real mistake. The wrong answer's priority follows from its own wrong fact.

| Mistake | Rows | What the wrong answer does |
|---|---|---|
| wrong_record | 38 | gives another real CVE's NVD score |
| epss_value | 25 | gives the EPSS probability as the CVSS score |
| v2_score | 24 | gives the retired CVSS v2 score as the v3.1 score |
| kev_missed | 18 | says a KEV-listed CVE is not known exploited (priority too low) |
| kev_claimed | 18 | says a CVE is KEV-listed when it isn't (date invented on purpose, recorded in the sidecar) |
| cna_score | 15 | gives the vendor's (CNA's) score as NVD's |
| v40_score | 12 | gives the CVSS v4.0 score as the v3.1 score |

## Checks

| Check | Result |
|---|---|
| `tools/material/check_batch.py` (node row rules + our gates) | PASS |
| Prompt similarity: in batch / vs everything we publish | max 76% / 38% (node rejects at 85%) |
| Prompt similarity vs P2-1 | under 80% for every row (enforced while building) |
| Rendered row in 512 tokens | max 495, mean 391 |
| "Pick the longer answer" | 55% (limit 65%); max length ratio 1.07 |
| "Pick the higher score" | wrong answer holds the higher score in 57 of 114 score-mistake rows |
| "yes"/"no" on exploitation | kev_missed and kev_claimed kept equal (18 each) |
| Kit dataset gate (`float_runtime/train_adapter.gate_dataset`, vendored kit) | PASS, no failures; surface probe 64% |
| No overlap with any tracked file (incl. the VULNERABILITY_TRIAGE adapter data of 28 Dec) | enforced at build |
| Cross-set dedup (`tools/dedup.py`, public, validation, test, all pool batches; 2,700 prompts) | **0 errors involve P2-5**; closest P2-5 prompt to any other set: 79%, to a P2-1 row (different CVE). The tool's overall FAIL comes from the adapter training files' own repeated templates (train vs train/val/test), not from pool material |

## Upload plan (owner signs; nothing is uploaded unreviewed)

1. Owner reviews all 150 pairs on the private review page.
2. Pilot P2-5a, 24 rows: each question form twice, every mistake kind, every answer style.
3. Check the pilot's verdicts on `/api/evalpool/submissions/mine`. Upload the remaining 126 (P2-5b)
   only if the pilot shows no `off_intent`. If some forms are refused, drop those forms; no
   rewording of refused rows.

Generator: `tools/material/triage_p25.py` (private, with P2-1's; shared with reviewers on request).

## Pilot result (29 Dec, about 3 minutes after upload)

P2-5a, 24 rows, uploaded by the owner: 24 stored, 0 refused. Node verdicts by `row_hash`:

| Verdict | P2-5a pilot | P2-1 (for comparison) |
|---|---|---|
| admitted | 2 | 0 |
| quarantine, needs_review | 19 | 44 |
| quarantine, material_check_pending | 2 | 0 |
| rejected, off_intent | 1 | 116 of 160 |

The one off_intent row used question form 6; the other form-6 row is in needs_review. As planned,
the 10 remaining form-6 rows are left out of the rest (not reworded). P2-5b: 116 rows.
