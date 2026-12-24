# P2-1 pool batch: 116 of 160 rows rejected as `off_intent` (24 Dec 2026)

**Batch.** P2-1 holds 160 `VULNERABILITY_TRIAGE_GENERAL` preference pairs. They were uploaded on 22 Dec
by `0x31cf…3095`, and the node stored and attested all 160. The rows stay private (git-ignored). Only
counts are given here.

## What the node says

Read from `GET /api/evalpool/submissions/mine?submitter=0x31cf…3095&intent_id=VULNERABILITY_TRIAGE_GENERAL`
at 24 Dec, about 09:30 UTC. All 160 rows were matched to the node's `row_hash` with
[`tools/material/node_status.py`](../../tools/material/node_status.py).

| Status | Reason | Rows | Quality rules |
|---|---|---|---|
| rejected | `off_intent` | 116 | `evalpool-quality-v2` |
| quarantine | `needs_review` | 44 | `evalpool-quality-v2` |

- **How the rejections built up.** On 22 Dec at 09:35 UTC the split was 140 waiting, 8
  `needs_review` and 12 `off_intent`. The other rejections came in until 24 Dec 07:51 UTC.
- **How much of the intent's total is ours.** Intent-wide, `GET /api/evalpool/status` shows 152
  `off_intent` rows out of 7,477. Ours are 116 of the 152, from 1 of its 28 submitters.

## The rejections do not follow any property of the rows

Each split below has a rejection rate between 64% and 82%, so no single template or mistake kind is
the cause.

| Split | Rejected / total |
|---|---|
| Mistake kind: CNA score passed off as NVD's | 12 / 18 |
| Mistake kind: EPSS value | 30 / 38 |
| Mistake kind: CVSS v2 score | 29 / 38 |
| Mistake kind: CVSS v4.0 score | 6 / 9 |
| Mistake kind: another CVE's record | 39 / 57 |
| Prompt style 0 | 34 / 45 |
| Prompt style 1 | 26 / 38 |
| Prompt style 2 | 29 / 40 |
| Prompt style 3 | 27 / 37 |
| CVE source: CISA KEV | 81 / 104 |
| CVE source: OSV | 35 / 56 |

The rejected and the held rows are also the same length on average (prompt 365 against 366
characters, truth 268 against 269).

## Every row asks the intent's own question

The intent (`GET /engine/v1/intents/VULNERABILITY_TRIAGE_GENERAL`) has:
- request field `cve_id`;
- one scored response field, `cvss_base_score`, described as *"CVSS v3.1 base score (0.0 to 10.0) of
  vulnerability {key}, the NVD primary score (not an EPSS probability or percentile)"*.

Every P2-1 prompt:
- names one CVE and gives its description;
- asks for NVD's CVSS v3.1 base score.

Every truth:
- gives that score and its vector from the NVD record;
- names the scores that are on record but are not the answer (the CNA's score, v2, EPSS).

The two answers in a pair differ only in that score.

## What the docs say `off_intent` is for

From https://anjoman.ai/docs/scoring/contribute-evaluation-data (read 24 Dec):

- The check rejects when *"The question is entirely unrelated to the intent, such as a restaurant tip
  uploaded to text classification."*
- *"A narrower task, a different angle on the same subject or a borderline fit is not rejected."*
- *"Only a person's decline and an off-intent finding reject a row."*
- *"A new version of the check re-reads the material; a verdict a person decided is never replaced."*

A question asking for the exact field the intent scores is not entirely unrelated to it, so we read
these 116 verdicts as errors of the model-based check.

**Possible cause (not confirmed).** The separate intent `CVE_LOOKUP_CVSS` asks for *"CVSS v3 base
score of {key}"*. Our prompts may read to the check as belonging there rather than to the broader
"vulnerability triage". The docs say a narrower task is not rejected.

## What we will and won't do

- **Ask the Telegraph team to re-review.** The request covers the 116 rows (and the 4 in P2-3) with
  the row hashes, which we can give them on request. A new version of the check, or a person, can
  re-read them.
- **No re-upload yet.**
  - The same prompts would be marked as duplicates (*"The first valid upload of a question keeps
    it"*).
  - Reworded copies written to slip past the check would be gaming it.
  - We wait for the team's answer first.
- **The 44 `needs_review` rows wait for a person**, as the docs describe.
