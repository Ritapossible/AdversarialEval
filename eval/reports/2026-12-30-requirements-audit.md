# Part 2 requirements audit, 30 Dec 2026 (~09:00 UTC)

Every line below was read live today from the node API or the official Telegraph MCP.

## Official Telegraph MCP (required for Miners, Evaluator Adapters, Pool Material)

- `@telegraphprotocol/telegraph-protocol-mcp` 2.4.4 over stdio, pinned in `tools/mcp/package.json`
  (2.4.5 is on npm; we stay pinned so the earlier evidence reproduces).
- Connects as server `telegraph` 2.4.4; 8 tools (ask, ask_miner, find_intents, intent, find_miners,
  ranking, account, docs). Account through an API key: 847 asks, $8.44 lifetime, $5/day limit.
- Paid evidence for all three tracks: `2026-12-22-telegraph-mcp-evidence.md` (11 asks, $0.09,
  limit $0.25/run, $0.01/ask), plus 12-19 and the 12-23 comparison and survey.
- Today, free tools only (nothing billed): `mcp-survey-2026-12-30.json`, 10 intents, 30 calls,
  0 errors, epoch 309. Our Miners listed by the MCP: us-share-price rank 15 (1.0), crypto-spot-usd
  13 (0.995), fx-now-usd 23 on FX_NOW_SEK (0.96), cve-facts-nvd 11 on VULNERABILITY_TRIAGE (0.066).
  The others sit below the 20 entries the tool returns per intent.

## Miners: 16 active, every Miner-Intent pair tested by the node

All 16 `activation_status: active`, every intent routable. Approved: 22 of 24 Miner-Intent pairs.
Inconclusive (the node asked 0 questions, not a failure): 7054 REGULATORY_FILING_MONITOR,
7055 FINANCIAL_DATA.

## Evaluator Adapter

- 2833 VULNERABILITY_TRIAGE (r4): `registered_eligible`, activation pending, registered
  2026-12-30T08:01:37Z, runnable https://38-49-219-17.sslip.io/ up (GET answers 405 "POST a batch
  request", as designed). Our own checks: 15/15 public pairs twice, 146/150 held-out test.
- 2323 (r3): rejected 12-29 at the entry check, 10/15 (66.7%) below the 70% floor.

## Pool material (submitter 0x31cf…3095, 696 rows)

| Intent | Eligible | Needs review | Off intent |
|---|---|---|---|
| SECURITY_REVIEW_GENERAL | 164 | 0 | 0 |
| SANCTIONS_SCREENING_MATCH_GENERAL | 61 | 74 | 0 |
| VULNERABILITY_TRIAGE_GENERAL | 15 | 167 | 118 |
| CODE_PATCH_VERIFY_GENERAL | 0 | 87 | 7 |
| WEATHER / CVE_LOOKUP_CVSS / ASX truth rows | 1 each | 0 | 0 |

## Smart contract security

One private report filed by the owner through the repository's GitHub security advisory flow
(12-23). Details stay private.

## Open items before the 1 Jan 20:00 UTC freeze

1. Demo video, 2 to 5 minutes (required by the submission form): not made yet.
2. Part 2 submission text and contribution inventory: `docs/SUBMISSION_TEXT.md` is the Part 1
   draft (28 Nov); a Part 2 version is needed.
3. `/progress` on bounties #202 and #195 by about 1 Jan 21:00 UTC, then the website form.
