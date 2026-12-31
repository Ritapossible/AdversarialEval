# Submission text: Season II Part 2 (draft, 31 Dec 2026)

Ready to paste into the submission form at https://anjoman.ai/dashboard/submit, one entry per track.
Fit the sections to the form's real fields. All numbers were read from the node API on 31 Dec 2026 and
link to committed reports. Owner: fill in the parts marked `[owner]` before submitting.

---

## Shared fields (every entry)

- **Entrant / team:** Rita (RitaCryptoTips on Discord, GitHub `Ritapossible`). Built with substantial AI assistance; see `NOTICE.md`.
- **Wallet (registrations and uploads):** `0x31cf659edcdd1a6bf98302cba5e7cea8dc143095`
- **Network:** Telegraph testnet (`devnode.telegraphprotocol.com`, Sepolia Diamond `0x72a70e949362670Bf8bceAd24eFC5b8f950aa08b`)
- **Repository:** https://github.com/Ritapossible/AdversarialEval (MIT). Part 2 summary: README → Part 2
- **Website:** https://adversarialeval.vercel.app (Part 2 section on the home page)
- **Demo video (3:35):** https://adversarialeval.vercel.app/videos#part2-demo (file: `site/videos/part2-demo.mp4`). Real answers from the live Miners, error cases, costs, limits, evaluator results, pool status. The answers shown are saved in `site/videos/part2-live/`.
- **Mission references:** bounties #198 (Mission 10, Model Economy), #195 (Mission 07), #202 (Mission 14, Web3 and DeFi): claimed, progress posted.
- **MCP evidence:** official `@telegraphprotocol/telegraph-protocol-mcp` 2.4.4. Paid asks with the result, signal and receipt, checked on the node: `eval/reports/2026-12-19-telegraph-mcp-evidence.md`, `eval/reports/2026-12-22-telegraph-mcp-evidence.md` (11 paid asks under a $0.25 client-side limit, $0.09 spent). Account limit $5 a day; 847 asks, $8.44 in total. Survey of 21 intents, 30 calls, 0 errors: `eval/reports/mcp-survey-2026-12-30.json`. From an app in Telegraph's MCP guide: **Claude Code 2.1.358** with the official server 2.4.5, $0.05 per-ask budget and $5 daily limit, a `VULNERABILITY_TRIAGE_GENERAL` ask answered by Miner 4470 ($0.01, receipt `0x1821910c…bf0fe0`) and checked against NVD and CISA KEV; full transcript in `eval/reports/2026-12-31-telegraph-mcp-claude-code.md`. (A second ask was routed by the node to our own Miner 6677; disclosed there and not used as evidence.)
- **Showcase consent:** **Yes.** Telegraph may feature this entry publicly (showcase posts, recaps, demo calls), using the public repository, website and demo video. Private pool rows and the smart contract report stay private.

---

## Track: Miners

**One line.** Fifteen new Miners on one shared provider kit, each answering a canonical Telegraph
intent from public primary sources, with its sources on every answer and null instead of a guess.

**Contribution inventory (15 Miners, 21 Miner-intent pairs; all active on 31 Dec).**

| Reg. | Miner | Canonical intent(s) | Node validation |
|---|---|---|---|
| 6493 | cve-facts-nvd | VULNERABILITY_TRIAGE_GENERAL | approved 2/3 |
| 6494 | dns-tls-facts | DNS_RECORD_LOOKUP_GENERAL, SSL_VERIFICATION_CERT, EMAIL_SECURITY_GENERAL | approved 4/4, 3/3, 2/3 |
| 6499 | ci-check-verifier | CODE_PATCH_VERIFY_GENERAL | approved 3/5 |
| 6677 | sanctions-list-screen | SANCTIONS_SCREENING_MATCH_GENERAL | approved 5/5 |
| 6678 | company-register-check | CORPORATE_REGISTRY_LOOKUP_GENERAL | approved 3/3 |
| 6758 | sec-cyber-filings | REGULATORY_FILING_MONITOR_GENERAL | approved 3/3 |
| 7043 | asx-share-price | STOCK_PRICE_ASX_EQUITY (new intent we proposed and registered) | approved 5/5 |
| 7054 | asx-announcements | REGULATORY_FILING_MONITOR_GENERAL | routed, no questions asked |
| 7055 | asx-company-facts | FINANCIAL_DATA_GENERAL | routed, no questions asked |
| 7128 | cve-cvss-nvd | CVE_LOOKUP_CVSS | approved 4/4 |
| 7129 | crypto-spot-usd | CRYPTO_PRICE_USD | approved 3/3 |
| 7130 | fx-now-usd | FX_NOW_EUR, FX_NOW_SEK, FX_NOW_CAD | approved 1/1 each |
| 7384 | us-share-price | STOCK_PRICE_US_EQUITY | approved 1/1 |
| 7385 | gas-price-rpc | GAS_PRICE_GENERAL | approved 3/5 |
| 7386 | threat-intel-feeds | THREAT_INTELLIGENCE_INDICATOR, URL_SCAN_VERDICT, MALWARE_DETECTION_HASH | approved 4/4, 3/3, 2/2 |

Epoch 319 highlights: 7055 2nd of 16, 6499 2nd of 19, 6678 3rd of 21, 7043 3rd of 13, 7130 (SEK) 4th of 32.
6677 ranked 1st in epochs 287 and 308-309.

**Artifacts.** YAMLs in `miner/` (each registered at a pinned commit), code in `providers/services/`,
endpoints under `https://adversarialeval.vercel.app/p/<miner>/<path>`. Versions are in each answer's
`service_version`.

**Reproduce.** `curl -X POST https://adversarialeval.vercel.app/p/sanctions-list-screen/screen -H 'content-type: application/json' -d '{"name":"Rosneft"}'`;
each Miner's truth cases run in CI (`bash scripts/ci_local.sh` locally); a scheduled workflow
(`.github/workflows/miner-health.yml`) re-tests every live Miner.

**Costs.** Free when called directly; $0.01 per answer through Telegraph (our price floor).

**Sources and licences.** Every source and its terms, Miner by Miner: `NOTICE.md` → Part 2 Miners. Each answer names the sources it used.

**Reliability.** All 15 active on the node on 31 Dec; a scheduled workflow re-runs every Miner's truth cases against the live endpoints (`.github/workflows/miner-health.yml`). Testnet only; no real paid production use is claimed.

**Limits.** Testnet. Ranks move every round because each round asks one question per intent. The gas
Miner's numbers match the leader's to 6 digits, but it scores 0.002 (rank 9 of 36): the judge's
preference swings by chain (`eval/reports/2026-12-28-gas-judge-probe.md`). infra-footprint is live for
Cascade but not registered (no intent asks it).

---

## Track: Evaluator Adapters

**One line.** A new judgment adapter for `VULNERABILITY_TRIAGE` that scores a correct CVE answer
above a plausible wrong one: a vendor's CVSS passed off as NVD's, v2 or v4 scores, EPSS, another CVE's
record, the wrong fixed version, the wrong KEV status.

**Artifact.** `evaluator/vt-judge-r5/VULNERABILITY_TRIAGE.safetensors`, keccak256
`0xfc0bc7ee804adefde3fccb83f9db17e046b10b75ed495ff051639ad53c57ea08`, class judgment, rank 8, 512
tokens; registered as **3497** on 31 Dec (tx `0x88cb91bb76695503a447b3c3eb99596710b9d1b2cb2a2d399893999ec4391a33`).
Runnable `https://38-49-219-17.sslip.io/`, health check 15/15. Earlier versions r2 to r4 in `evaluator/`.

**Method.** Kit `telegraph-wasm-baseline` at its pinned commit, unmodified. Training data generated
from public GHSA (via OSV), NVD and CISA KEV records (`tools/adapters/vt_r5.py`, seed 20261230): 2,013
train, 208 validation, 267 held-out test pairs. Kit data gate passed (surface probe 62.5%, held-out leak
4.3%). Rule frozen before training: `eval/RULE-vt-adapter-r5.md`.

**Baseline (same conditions, float scorer that reproduces the executor):**

| Test set | r5 | champion 2851 | previous 2388 | r4 |
|---|---|---|---|---|
| r5 held-out test (267) | **265** | 223 | 263 | 249 |
| champion's public hand set (40, never trained on) | **40** | 34 | 39 | 40 |
| champion's public later-dated set (300, never trained on) | **263** | 220 | 292 | 242 |
| r4 ranking test (150) | **144** | 139 | 130 | 146 |

Exports twice: identical bytes. Executor twice on 15 pairs: 15/15, identical, matching the float scorer.
Report: `eval/reports/2026-12-31-vt-adapter-r5.md`.

**Integrity.** Test CVEs asserted absent from train and validation; private pool CVEs excluded;
the competitor's public files used for evaluation only; every network result reported, including
losses: 2065 (r2) lost 25 vs 24, needing +2; 2323 (r3) failed the entry check 10/15; 2833 (r4) lost
22 vs 23. r5 failed one condition of its own rule against 2388 (needed +10 on our test, got +2); 2388
was then replaced by 2851 and the owner chose to register r5. Offline leads have not always held on
the node's hidden sample.

---

## Track: Evaluation Pool Material

**One line.** 532 items with public provenance for four intents, built around mistakes we saw live
Miners make. Rows are private (they can become hidden test questions); counts and methods are public.

| Batch | Intent | Items | Node status, 31 Dec | Report |
|---|---|---|---|---|
| P2-4 | SANCTIONS_SCREENING_MATCH_GENERAL | 135 | 61 eligible, 74 in review, 0 rejected | (rows private) |
| Truth sources | STOCK_PRICE_ASX_EQUITY, CVE_LOOKUP_CVSS, WEATHER_CHECK_TEMPERATURE | 3 | 3 eligible | `truth-sources/`, `site/api/truth_cvss.py` |
| P2-3 | CODE_PATCH_VERIFY_GENERAL | 94 | 87 in review, 7 off-intent | `eval/reports/2026-12-20-pool-material-p2.md` |
| P2-1 + P2-5 | VULNERABILITY_TRIAGE_GENERAL | 300 | 15 eligible, 167 in review, 118 off-intent | `eval/reports/2026-12-24-pool-p2-1-off-intent.md`, `eval/reports/2026-12-29-pool-p2-5-triage.md` |

Provenance: every pair cites a public source (NVD, GHSA, OSV, CISA KEV, FIRST EPSS, the sanctions
publishers, GLEIF, GitLab CI). Owner-reviewed (recorded in each batch's meta); `tools/dedup.py` across
public, validation and private sets; generic checker `tools/material/check_batch.py`. We asked for a
re-review of the off-intent calls rather than re-uploading the same questions. `[owner]` protected
rows can be shared with reviewers privately on request.

---

## Track: Smart Contract Security

Reported on 23 Dec 2026 through a private GitHub Security Advisory on
`telegraphprotocol/telegraph-contracts`, in the authorised scope (`contracts/evm/**` and the Sepolia diamond), per
the rules. No details are published. `[owner]` add the advisory reference from GitHub.

---

## Also built (context, not a separate track)

Telegraph Cascade (https://adversarialeval.vercel.app/cascade): who else is exposed when a company is
hit, asked through Telegraph Miners, with a map, a money trail, a 6-hourly watcher and a scored
forecast log (`eval/reports/2026-12-26-cascade-audit.md`). We also tested the community Cascade's
final release on desktop and phone and contributed fixes by pull request.
