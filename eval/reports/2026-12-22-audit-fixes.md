# Audit fixes, 22 Dec 2026

An outside review of `main` at c028cf9 listed 19 items. This report records what was changed for
the 13 code items, how each was tested, and the one change that was measured on a judge before
release. Items 14-19 are entry and licensing matters and are tracked in `MEMORY.md`.

No registered Miner YAML changed (the YAML test compares every committed file with the code), so no
on-chain Edit is needed for 6493, 6494, 6499, 6677, 6678 or 6758.

| # | Item | Change | Test |
|---|---|---|---|
| 1 | Patch review spends the NVIDIA key | Own quota for `/patch` text review: 4 a minute and 40 a day per caller, 400 a day in total (env `CICHECK_REVIEW_*`). The caller's address reaches the service through `kit.service.CLIENT`. Over quota, the answer abstains without a model call. The 24,000-character cap stays: it is part of 6499's registered YAML. | `PatchReview.test_review_quota_*`, `test_review_over_quota_abstains_without_a_model_call` |
| 2 | Sanctions short answer hides near matches | A clear answer whose best look-alike scores 0.85 or more carries `possible_match_review: true`, and `stale_lists` when a list came from an older copy. The detailed answer adds `close_calls` and a limitation naming the best score. | `CompactShape.test_clear_leaves_look_alikes_to_detail` |
| 3 | Old EU copy passes as current | The daily job now writes `providers/data/eu-sanctions.checked.json` on every run (changed or not). The Miner reads it: older than 48 h, answers say so; older than 7 days, the EU list counts as unavailable, so no name is cleared on it. | `CompactShape.test_eu_copy_age` |
| 4 | CRL download follows redirects | `HttpFetcher(follow_redirects=False)` for CRLs: a 3xx is returned, not followed. | `NoRedirect.test_redirect_is_returned_not_followed` (local server) |
| 5 | Slow long sanctions queries | A query is cut to 12 words, and the answer says so. | `test_long_query_is_capped` |
| 6 | Refresh holds up every request | Only a list's first read makes requests wait. A due list is re-read in the background while answers use the copy in hand; a failed read is not retried for 10 minutes; the index is built outside the lock. | `Outages.test_last_good_copy_is_kept_when_a_refresh_fails` (also checks no re-read within 10 min) |
| 7 | SEC rate limit not enforced; 500-hit cap silent | One shared pacer for every request to a `sec.gov` host (8 a second per server instance, `kit.http.PACER`). A count that hits the full-text search cap now says it may be low. | `Pacing.*` |
| 8 | No time limit for a whole request | `Service.handle` wraps the fetcher in `kit.http.Deadline` (25 s, env `PROVIDERS_REQUEST_BUDGET`), shared by every call and thread of the request; background refreshes use the unbounded fetcher. | `RequestDeadline.*` |
| 9 | Wrong company possible | With no place given, namesakes in different countries are not chosen between: unverified, and the answer asks for a country or number. | `test_namesakes_in_different_countries_need_a_place` |
| 10 | CI Miner reads at most 300 check runs | Unread runs are counted (`checks_unread`). A failure among the read runs still counts; a pass is not claimed. | `test_unread_check_runs_never_make_a_pass` |
| 11 | Rejected CVEs called "reserved or mistyped" | CVE.org REJECTED and RESERVED states are named in the answer. | `test_no_score_anywhere_still_abstains` |
| 12 | Two test files not in CI | `test_filings.py` and `test_footprint.py` run standalone and are in `ci.yml` and `scripts/ci_local.sh`. | CI |
| 13 | Health check misses two Miners | `miner-health.yml` now covers `sec-cyber-filings` and `infra-footprint`. | next scheduled run |

The EU check record in this commit is real: `tools/eu_sanctions.py` was run on 2026-12-22 at 05:48 UTC
against the Commission's file, which was unchanged (generated 2026-12-16T17:36:34+01:00, sha256
af6edb0865138980...). The `eu-sanctions` workflow has no recorded run on GitHub yet, so it must run
for the record to stay current.

## Item 2 was measured on the judge before release

6677 is our best-ranked Miner (rank 4, score 0.9999 in epoch 248), and on 21 Dec look-alike names in
the short answer had already pulled judge 1659's score below the pass line. So each candidate layout
was rehearsed on judge 1659 (published package, `scripts/rehearse.sh`) before choosing. Bodies are
the live answers of the new code for real names; the wrong answer is a "Listed" reply.

| Name (best look-alike score) | Old short answer | Sentence "N listed names came close..." | `close_calls: N` field | Softer sentence | `possible_match_review: true` |
|---|---|---|---|---|---|
| Maria Garcia (0.89) | 7.91 | **2.19 (below the wrong answer, 3.97)** | 8.21 | 5.91 | 6.77 |
| Apple Inc (0.89) | 7.17 | **1.75 (wrong 3.67)** | 5.45 | 5.21 | 5.77 |
| Jose Rodriguez (0.89) | 7.79 | **0.83 (wrong 4.27)** | 4.62 | 5.60 | 6.55 |

Names without a close call (John Smith, Taylor Swift, Wang Wei, Ivan Petrov, Microsoft Corporation)
are unchanged: 8.44 to 9.68 against wrong answers at 2.86 to 4.40.

Decision: the flag field. It keeps the near miss visible in every short answer and has the highest
lowest score of the safe layouts (5.77). It costs about 1 to 2 points on the rare close-call names
only. The sentence layout was rejected: it would rank a correct "No match" below a wrong "Listed".

Runs: `runs/rehearsal/SANCTIONS_SCREENING_MATCH-20261222T054844Z` (16 pairs, 13/16; all 3 misses are
the sentence layout) and `SANCTIONS_SCREENING_MATCH-20261222T055635Z` (9 pairs, 9/9).
