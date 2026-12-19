# Miner 6493 (cve-facts-nvd): rejected, cause and fix

Registered 2026-12-18 22:25:36 UTC from 0x31cf…3095 (tx 0x3bc0dc29…0edf, Sepolia block 12365531),
YAML pinned to commit 0b6156f, hash 0xf72e7863…9516.

## Node verdict (GET /api/miners/6493/validation, 22:30 UTC)

| Intent | State | Asked | Answered | Graded | Passed | Reason |
|---|---|---|---|---|---|---|
| VULNERABILITY_TRIAGE_GENERAL | approved | 3 | 3 | 3 | 2 | passed 2 of 3 graded questions; needed 2 |
| CVE_LOOKUP_CVSS | rejected | 1 | 1 | 1 | 0 | 0 of 1 graded answers matched the reference within tolerance; needs 1 |

Raw JSON: `raw/2026-12-18-miner-6493.json`, `raw/2026-12-18-miner-6493-validation.json`.
The node does not say which CVEs it asked, and we do not ask for that.

## What we found

The four public comparator keys (CVE-2021-44228, CVE-2024-3094, CVE-2014-0160, CVE-2017-0144)
all answer correctly on the deployed Miner (10.0, 10.0, 7.5, 8.8). A sweep of 12 well-known CVEs
found a real bug instead: NVD's records now list NVD's own score as type `Secondary` for some
CVEs, after the CNA's.

| CVE | Metrics in NVD (v3.1) | We returned | NVD's score |
|---|---|---|---|
| CVE-2020-1472 | secure@microsoft.com Secondary 5.5; nvd@nist.gov Secondary 10.0 | 5.5 (as CNA) | 10.0 |
| CVE-2021-26855 | secure@microsoft.com Secondary 9.1; nvd@nist.gov Secondary 9.8 | 9.1 (as CNA) | 9.8 |

Our rule picked "NVD's score" by the type label, so on these CVEs it returned the CNA's score.
That one bug fits both the triage miss and the CVSS miss.

## Fix

`providers/services/cvefacts.py`: a metric counts as NVD's when it was scored by `nvd@nist.gov`,
whatever its type label (a `Primary` metric with no source still counts). The order of versions is
unchanged. Added a regression test on a saved NVD record for CVE-2020-1472 and three live truth
cases (Zerologon on both endpoints, ProxyLogon on triage). Self-test: 22/22.

The YAML is byte-identical (same hash), so the resubmission is an Edit (updateMiner) with the YAML
URL pinned to the fix commit.

Note: `truth-sources/cve-cvss/select.js` (Part 1) uses the same type-label rule and has the same
blind spot. It is left as frozen Part 1 work.

## Second attempt (2026-12-19)

Edit tx 0x34dc5289da4d0953caf846e3087b19d9fb88ba382ff5955966625f9cc98d6465 (block 12368821), YAML at
commit c542b24 with the source fix. (An earlier Edit, tx 0x75602c4d…, failed on a mistyped URL.)

| Intent | State | Asked | Graded | Passed | Decided |
|---|---|---|---|---|---|
| VULNERABILITY_TRIAGE_GENERAL | approved | 3 | 3 | 2 | 10:14:59Z |
| CVE_LOOKUP_CVSS | rejected | 1 | 1 | 0 | 10:18:35Z |

The same counts as the first attempt, so the NVD-source bug (real, and still worth the fix) was
not what the node marked wrong. The four public comparator keys still answer correctly. The node
does not publish the question it asked or its reference, and we do not ask for hidden rows.
Approved Miners on CVE_LOOKUP_CVSS were asked 2 or 3 questions; this one was asked 1, so a single
miss rejects it. Raw JSON: `raw/2026-12-19-miner-6493*.json`.

## Why it failed again: what the public material shows

- Both intents are graded by an evaluator model, not by an exact compare. VULNERABILITY_TRIAGE is
  `judgment` (adapter 1439). CVE_LOOKUP_CVSS is `hybrid` (adapter 1424, comparator with 300 bps
  tolerance, fusion pass 7000) per `/engine/v1/intents/<INTENT>`.
- The public kit (`third_party/minicheck/kit/float_runtime/train_adapter.py`) says hybrid answers
  are the **whole Miner response body**, judged against a reference line `<question>=<value> (<date>)`
  in `### Task / ### Reference / ### Answer`, cut to 512 tokens.
- Our body put 10 reference URLs, KEV and EPSS numbers and `cvss_v2_score` (9.3 for EternalBlue,
  beside the real 8.8) ahead of the plain explanation, which sat near the end where the 512-token
  cut can drop it. The second CVSS number is the kind of thing a consistency judge reads as a
  contradiction.
- The approved Miners on CVE_LOOKUP_CVSS whose public YAMLs we read (0-zk-cve-nvd 3/3, livecert
  2/2) lead with a plain `answer` sentence ("CVE-2017-0144 has a CVSS v3.1 base score of 8.8.");
  none carries a second CVSS score. A third (aegis-guard-miner 3/3) leads with the score fields.
- Our parser also answered 400 when the CVE id sat under an unexpected key (`{"key": ...}`).

This is the best-supported explanation, not a proof: the node does not say which question it
asked.

## Changes (this commit)

- Kit: every body now starts with `answer` (one plain sentence), then the scored fields, label,
  confidence and reason; long context (evidence, lists) comes last.
- cve-facts-nvd: `cvss_v2_score` is only returned when no newer score exists; 5 references, not 10.
- Kit: a CVE id (or any identifier) is found under any key, as a last resort; GET with query
  parameters answers like POST (on Vercel and the standalone server).
- Registration: cve-facts-nvd now registers VULNERABILITY_TRIAGE_GENERAL only (`register=` on the
  Service). /cvss stays served, so CVE_LOOKUP_CVSS can be added back with one Edit once triage is
  active.
