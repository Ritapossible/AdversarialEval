<p align="center">
  <img src="docs/assets/logo.png" alt="AdversarialEval logo" width="160">
</p>

# AdversarialEval

[![CI](https://github.com/Ritapossible/AdversarialEval/actions/workflows/ci.yml/badge.svg)](https://github.com/Ritapossible/AdversarialEval/actions/workflows/ci.yml) [![watch](https://github.com/Ritapossible/AdversarialEval/actions/workflows/watch.yml/badge.svg)](https://github.com/Ritapossible/AdversarialEval/actions/workflows/watch.yml)

**Checking paid AI answers before anyone acts on them.** On Telegraph, agents buy answers from
miners: is this package safe, is this code ready, which side of this market won. AdversarialEval
measures how often those answers are wrong, and builds the tools that stop a wrong answer from
becoming a decision:
- evaluation material and an Evaluator adapter for the `SECURITY_REVIEW` intent;
- a paid benchmark of the live market;
- a free answer checker (Verified Ask);
- **Dependency.Guard**, a Mind on Minds by Animoca that checks every paid answer against public
  sources before it ships, pays or settles anything;
- an **NVIDIA Nemotron miner** registered on Telegraph (6231, re-registered from the owner's wallet
  as 6350), and tools that let OpenClaw, Hermes
  and NVIDIA NeMo agents buy checked answers;
- payments that settle only for checked answers, on **Monad** (x402) and **Virtuals ACP** (Base);
- **intelligence on real data** for the organisers' commercial use cases, including:
  - network outages from public RIPE Atlas probes, for **Statseeker**;
  - P2P.org's own validators, read live from two beacon nodes, for **P2P.org**;
  - real drive failures and real product defects, for **NVIDIA**;
  - real storm records and real threat indicators, for **Tencent**.

Telegraph Hackathon Season II · **Apps & Agents** (Mission 10, Model Economy), **Evaluators** and **Miners** tracks · testnet, plus 5 ACP jobs on Base mainnet · Licence: MIT

| | |
|---|---|
| Website | [adversarialeval.vercel.app](https://adversarialeval.vercel.app) · [demo videos](https://adversarialeval.vercel.app/videos) · [Spot the Flaw](https://adversarialeval.vercel.app/evaluators) |
| The app | [Dependency.Guard on Minds](https://hellominds.ai/profile/minds/38266542-f36b-1410-8467-00039ce7df11) (id `38266542-f36b-1410-8467-00039ce7df11`), listed on Anjoman |
| Per track (judged separately) | [Apps & Agents](tracks/apps-and-agents.md) · [Evaluators](tracks/evaluators.md) · [Miners](tracks/miners.md) |
| Dataset | [Hugging Face](https://huggingface.co/datasets/Ritapossible/adversarialeval-security-review) · [GitHub release v1.0](https://github.com/Ritapossible/AdversarialEval/releases/tag/dataset-v1.0) (zip with dataset card and checksums) · [`release/`](release/adversarialeval-security-review-v1/): 264 train, 87 validation, 40 independent test pairs |
| Evidence | every report signed and [anchored on Solana](https://explorer.solana.com/tx/5ribwpAMu4at7bADFMquRwo3XbWqTEznTW7PDnRnPhtR3U6xZr8biuBtDw22r49cMjYZm4FxQfzh2bnLECrqBPVj?cluster=devnet) · [evidence index](docs/SUBMISSION_EVIDENCE.md) |

> **Season II Part 2 judges, start here:** [Part 2](#part-2) has everything built from 17 Dec to 1 Jan: 15 Miners, the `VULNERABILITY_TRIAGE` evaluator (r5, registered as 3497), 532 pool items, the [Telegraph Cascade](#telegraph-cascade-app) app and a private smart contract report. [3:35 demo video](https://adversarialeval.vercel.app/videos#part2-demo). The rest of this page is Part 1.

> **Disclosure.** This is a hackathon entry, and Season II awards prizes. The contributor wallet
> named below uploads evaluation material to `SECURITY_REVIEW_GENERAL`. The adapter's registration
> decision followed a rule fixed before any test data existed
> ([`eval/RULE-registration.md`](eval/RULE-registration.md)): it is **not registered**. A later
> adapter on the reference-aware MiniCheck foundation was registered on 8 Dec as **1277**
> ([report](eval/reports/2026-12-07-minicheck-ref-adapter.md)). Built with substantial AI
> assistance; see [`NOTICE.md`](NOTICE.md).

**Judges, start here (Dependency.Guard, the app):**
1. Open the [Mind on Minds](https://hellominds.ai/profile/minds/38266542-f36b-1410-8467-00039ce7df11) and ask it to check a package, e.g. *"Check minimist 1.2.5 and minimist 1.2.8"* (the first has an advisory, the second is fixed).
2. It buys one Telegraph answer per package through Anjoman, checks it free against OSV, and replies **PASS, BLOCK or FLAG** with the advisories, receipts and cost.
3. Watch it run in the [3-minute live demo](https://adversarialeval.vercel.app/videos#mind-live-demo), and see every decision with its evidence on the [Dependency.Guard page](https://adversarialeval.vercel.app/dependency-guard) and in [`tracks/apps-and-agents.md`](tracks/apps-and-agents.md).

**Use it from your own app or agent (free to try, testnet):**

| Use | How |
|---|---|
| A checked security answer for one package | `curl -X POST https://adversarialeval.vercel.app/api/miner -H 'content-type: application/json' -d '{"target":"pkg:npm/minimist@1.2.5"}'` returns the verdict, the OSV advisory ids and the sources (our Nemotron miner's public endpoint; every id comes from OSV, never from the model) |
| Dependency.Guard inside OpenClaw or Hermes | the [Telegraph Guard MCP server](integrations/telegraph_guard/README.md): `check_package` (buy one answer, check it free, PASS/BLOCK/FLAG), `review_code`, `ask_telegraph`, `telegraph_budget` |
| Through Telegraph, paid like any ask | `SECURITY_REVIEW_GENERAL` asks routed to miner 6350 (Nemotron Security Reviewer), see [`tracks/miners.md`](tracks/miners.md) |

| Dependency.Guard inside Minds | The app's page |
|---|---|
| ![Dependency.Guard in the Minds app: answers bought through Anjoman from miner 6231, each checked free against OSV and the npm registry](docs/assets/screens/dependency-guard-mind.jpg) | ![The Dependency.Guard page: buy one answer, check it for free, decide PASS, BLOCK or FLAG](docs/assets/screens/dependency-guard-page.png) |

![AdversarialEval anatomy: a dimple-key test bench. Two keys identical but for one dimple; the lock checks every pin, and pin 4 refuses the wrong key](docs/assets/adversarialeval-anatomy.png)

## Part 2

**Season II Part 2 (17 Dec 2026 to 1 Jan 2027).** Everything in this section was built in Part 2.
The rest of this README is Part 1 work, kept for context and not submitted again.

**[Watch the 3:35 Part 2 demo](https://adversarialeval.vercel.app/videos#part2-demo)**: real Miner answers, error cases,
costs, limits, the evaluator results and the pool status. The answers it shows are saved in
[`site/videos/part2-live/`](site/videos/part2-live/).

Every status below was read from the node API (`devnode.telegraphprotocol.com`) on **31 Dec 2026**, and rechecked on **1 Jan 2027 ~15:30 UTC**: all 15 Miners still active, pool counts unchanged, evaluator 3497 still waiting. The final Part 2 entries (15 Miners and the pool rows) were filed through the Anjoman submission form on 1 Jan.
Ranks change every scoring round (each round asks one question per intent), and Miners earn only from
paid calls, which the node routes by rank.

### At a glance

| Track | What we built in Part 2 | Where it stands (31 Dec, rechecked 1 Jan) |
|---|---|---|
| **Miners** | **15 Miners registered in Part 2**, serving 21 intents, all on one shared provider kit, plus a new intent (`STOCK_PRICE_ASX_EQUITY`) | All 15 active. 19 of 21 Miner-intent pairs approved by the node's graded check; the other 2 were routed without questions. Epoch 319: 2nd on financial data (7055) and code-patch verification (6499), 3rd on company registers (6678) and ASX prices (7043) |
| **Evaluator Adapters** | A new `VULNERABILITY_TRIAGE` judgment adapter, five versions, each under a rule frozen before training | **r5 registered as 3497** (31 Dec 15:17 UTC), still waiting for judging on 1 Jan 15:30 UTC (the only VT entry next in line; our VPS health check passed 15/15 on 1 Jan 05:10 UTC). It beats the current champion 2851 on every public test we have (265 vs 223 of 267 on our test). Earlier versions: 2065 lost 25 vs 24 (needed +2), 2323 failed the entry check (10 of 15), 2833 lost 22 vs 23 |
| **Evaluation Pool Material** | 532 items: 529 reviewed pairs for 3 intents, plus truth sources for the ASX, CVE and temperature intents | Sanctions: 61 eligible, 74 in review, 0 rejected. All 3 truth sources eligible. Triage: 15 eligible, 167 in review, 118 rejected as off-intent (re-review asked). Code-patch: 87 in review, 7 rejected |
| **Smart Contract Security** | A review of the Telegraph Diamond | Reported through the private advisory flow on 23 Dec. No details are published |
| **App** (not a Part 2 form category; listed for context) | **Telegraph Cascade**: an organisation's exposure graph, asked through Telegraph, with a map, a money trail, a 6-hourly watcher and a scored prediction log. We also tested the community Cascade's final release | Live at [/cascade](https://adversarialeval.vercel.app/cascade). Our [audit against the 13 requirements](eval/reports/2026-12-26-cascade-audit.md): all met, limits stated |

**Official Telegraph MCP:** all three Telegraph tracks used it. The latest run is from **Claude Code**, one of the apps in Telegraph's MCP guide, with the official server 2.4.5 and a $0.05 per-ask limit: [MCP report, 31 Dec](eval/reports/2026-12-31-telegraph-mcp-claude-code.md) (with the full transcript). Earlier runs: see [Across tracks](#across-tracks).

### Miners

All of them are built on one shared provider kit, [`providers/`](providers/README.md):
- a Miner can't be registered until it passes its own truth cases;
- every answer leads with a plain sentence and carries its sources;
- when the facts can't be checked, it abstains instead of guessing.

Calling a Miner's endpoint directly is free; through Telegraph each answer costs $0.01 (our price floor).

| Miner | Intent and sources | Node, 31 Dec (validation; rank, score, epoch 319 unless stated) | Evidence |
|---|---|---|---|
| **6493 cve-facts-nvd** | `VULNERABILITY_TRIAGE_GENERAL`: NVD, CVE.org, CISA KEV | Approved 2/3. Rank 12 of 38, 0.5 | [`cvefacts.py`](providers/services/cvefacts.py), [rejection and fix](eval/reports/2026-12-18-miner-6493-rejected.md) |
| **6494 dns-tls-facts** | `DNS_RECORD_LOOKUP_GENERAL`, `SSL_VERIFICATION_CERT`, `EMAIL_SECURITY_GENERAL`: two DNS resolvers, a live TLS handshake, the CA's revocation list | Approved on all 3 (4/4, 3/3, 2/3). SSL rank 11 of 41, 1.0; DNS rank 15 of 44, 0.30; email not scored this round | [`dnstls.py`](providers/services/dnstls.py) |
| **6499 ci-check-verifier** | `CODE_PATCH_VERIFY_GENERAL`: GitHub check runs, statuses and Actions runs; GitLab pipelines | Approved 3/5. **Rank 2 of 19** (0.0017; the top score is 0.0018) | [`cicheck.py`](providers/services/cicheck.py) |
| **6677 sanctions-list-screen** | `SANCTIONS_SCREENING_MATCH_GENERAL`: OFAC SDN and non-SDN, UN, UK, Canada and EU lists, read from their publishers | Approved 5/5. Rank 26 of 46, 0 this round; **rank 1** in epochs 287 and 308-309 | [`sanctions.py`](providers/services/sanctions.py), [validation](eval/reports/2026-12-21-miners-6677-6678-validation.md) |
| **6678 company-register-check** | `CORPORATE_REGISTRY_LOOKUP_GENERAL`: Brønnøysund, INSEE Sirene, GLEIF; says when a company is registered somewhere other than where it was asked, and finds Swedish "Aktiebolaget" and former names | Approved 3/3. **Rank 3 of 21**, 0.5 (top 0.58) | [`registry.py`](providers/services/registry.py) |
| **6758 sec-cyber-filings** | `REGULATORY_FILING_MONITOR_GENERAL`: SEC EDGAR 8-K Item 1.05 and cyber disclosures | Approved 3/3. Rank 28 of 35, 0 | [report](eval/reports/2026-12-21-sec-cyber-filings.md) |
| **7043 asx-share-price** | New intent `STOCK_PRICE_ASX_EQUITY`: the exchange's own quote, cross-checked with Yahoo | Approved 5/5. **Rank 3 of 13, 1.0**. Intent registered by the owner; 5 truth-source contributors | [spec](intents/stock_price_asx_equity.json), [code](providers/services/asxquote.py) |
| **7054 asx-announcements** | `REGULATORY_FILING_MONITOR_GENERAL`: an ASX company's announcements in a period, from the ASX's own list | Routed without questions (inconclusive). Rank 29 of 35, 0 | [code](providers/services/asxannounce.py) |
| **7055 asx-company-facts** | `FINANCIAL_DATA_GENERAL`: market cap, P/E, EPS, dividend with franking, 52-week range, from the ASX's research service | Routed without questions (inconclusive). **Rank 2 of 16**, 0.50 (top 0.50) | [code](providers/services/asxfacts.py) |
| **7128 cve-cvss-nvd** | `CVE_LOOKUP_CVSS`: NVD's own CVSS v3.1 score first, never v2 | Approved 4/4. Not scored this round | [code](providers/services/cvecvss.py) |
| **7129 crypto-spot-usd** | `CRYPTO_PRICE_USD`: median of six exchanges and aggregators, outliers over 0.5% left out | Approved 3/3. Rank 31 of 40, 0.98 (a crowded field of near-perfect scores) | [code](providers/services/cryptoprice.py) |
| **7130 fx-now-usd** | `FX_NOW_EUR`, `FX_NOW_SEK`, `FX_NOW_CAD`: median of five feeds including the ECB | Approved on all 3. **SEK rank 4 of 32**, 0.99 (epoch 318) | [code](providers/services/fxnow.py) |
| **7384 us-share-price** | `STOCK_PRICE_US_EQUITY`: last US price from two sources | Approved 1/1. Rank 21 of 23, 0.77 | [code](providers/services/usprice.py) |
| **7385 gas-price-rpc** | `GAS_PRICE_GENERAL`: `eth_gasPrice` from two public RPC nodes on about 50 EVM networks, plus Bitcoin and Solana fees; null for a network it can't read | Approved 3/5 after two fixes. Rank 9 of 36, 0.002. Its numbers match the leader's to 6 digits; the judge's preference swings by chain ([probe](eval/reports/2026-12-28-gas-judge-probe.md)) | [code](providers/services/gasprice.py) |
| **7386 threat-intel-feeds** | `THREAT_INTELLIGENCE_INDICATOR`, `URL_SCAN_VERDICT`, `MALWARE_DETECTION_HASH`: public threat feeds, malware-filtering DNS, CIRCL hashlookup | Approved on all 3 (4/4, 3/3, 2/2). URL rank 25, 0.37 (epoch 303) | [code](providers/services/threatintel.py) |
| **infra-footprint** | Shared-provider exposure of a domain (NS, MX, SPF, DMARC, CNAME, ASN) | Live for Cascade. **Not registered**: no Telegraph intent asks this yet ([proposed intents](docs/cascade/proposed-intents.md)) | [docs](docs/cascade/infra-footprint.md) |

The ASX data comes from the ASX's public delayed pages, used with the Telegraph team's go-ahead.

### Evaluator Adapters

**What it measures.** `VULNERABILITY_TRIAGE` is a judgment family: the judge reads a question, a
reference answer and a Miner's answer, and must score the right answer above a plausible wrong one.
Ours targets the mistakes we found Miners making: a vendor's CVSS score passed off as NVD's, v2 or v4
scores, EPSS, another CVE's record, the wrong fixed version, the wrong KEV status. Public NVD, GHSA,
OSV and CISA KEV data only.

**How it was built and tested.** Kit `telegraph-wasm-baseline` at its pinned commit, unmodified;
LoRA rank 8 on the public foundation. Each version has a rule written and committed before training
(conditions to register, held-out test, baselines under the same conditions), exports twice with
identical bytes, and is run on the reference executor twice.

| Version | Rule and report | Offline result | Network |
|---|---|---|---|
| **r5** (31 Dec) | [rule](eval/RULE-vt-adapter-r5.md), [report](eval/reports/2026-12-31-vt-adapter-r5.md) | r5 test 265/267 (champion 2851: 223); champion's hand set 40/40 (34); its later-dated set 263/300 (220); r4 test 144/150 (139); pool samples 117/120 | **Registered as 3497**, health check 15/15 from our VPS (again on 1 Jan 05:10 UTC); still waiting for judging on 1 Jan 15:30 UTC. It failed one condition of its own rule against the previous champion 2388 (263 on our test, needed +10); 2388 was then replaced by 2851 and the owner chose to register |
| r4 (29 Dec) | [report](eval/reports/2026-12-29-vt-adapter-r4.md) | All conditions passed | 2833: lost 22 vs 23 against 2388 |
| r3 (28 Dec) | [report](eval/reports/2026-12-28-vt-adapter-r3.md) | All conditions passed | 2323: failed the entry check, 10 of 15 public pairs (needs 70%) |
| r2 (24 Dec) | [report](eval/reports/2026-12-22-vt-adapter.md) | 89/90 vs 69/90 for champion 1439 | 2065: lost 25 vs 24 (a challenger needs +2). Its first registration, 1944, hit a node-side RAM error that rejected 51 evaluators from 6 authors |

Packages: [`evaluator/`](evaluator/) (`vt-judge-r2` to `vt-judge-r5`, each with `HASHES.txt`). The
VPS setup, health check and switch steps are in [`deploy/`](deploy/README.md).

### Evaluation Pool Material

| What | Status | Evidence |
|---|---|---|
| **P2-1: 160 VULNERABILITY_TRIAGE_GENERAL pairs.** NVD's own score is the truth, checked against a second NVD source. The pairs cover 5 real kinds of mistake (a vendor score passed off as NVD's, a v2 score, EPSS, another CVE's record) | Uploaded 22 Dec; all 160 stored and attested. The node's quality rules (v2) rejected **116 as off-intent** and held the rest for review. Every one of them asks for NVD's CVSS v3.1 base score, the exact field the intent scores, while the docs reject only questions *entirely unrelated* to the intent. The rejections fall evenly across every mistake kind, style and source, so we read them as errors of the automated check and are asking the Telegraph team to re-review them. There is no re-upload: the same questions would count as duplicates | [report](eval/reports/2026-12-20-pool-material-p2.md), [off-intent analysis](eval/reports/2026-12-24-pool-p2-1-off-intent.md) |
| **P2-5: 140 VULNERABILITY_TRIAGE_GENERAL pairs** in the intent's own triage framing (NVD score, CISA KEV status, EPSS and a stated priority rule), 140 CVEs never used before, 7 kinds of mistake. Owner-reviewed; uploaded as a 24-row pilot first, and the one question template the pilot flagged was dropped from the other 116 rather than reworded | Uploaded 29 Dec. Across both triage batches on 31 Dec: **15 eligible, 167 in review, 118 off-intent** (P2-1 had 116 of those before P2-5 was sent) | [report](eval/reports/2026-12-29-pool-p2-5-triage.md) |
| **P2-3: 94 CODE_PATCH_VERIFY_GENERAL pairs** from public GitLab CI (the wrong pipeline, a green job in a failed pipeline, manual or cancelled jobs) | Uploaded 22 Dec. On 31 Dec: 87 held for review, 7 rejected as off-intent | [report](eval/reports/2026-12-20-pool-material-p2.md) |
| **P2-4: 135 SANCTIONS_SCREENING_MATCH_GENERAL pairs** built from the publishers' own lists (69 listed, 66 not): listed people asked with one given name and the surname, listed entities with only the legal form removed or a listed alias, and wrong entries; and near-misses that must not match (a shared surname, or a real company sharing a word with a listed one). Reviewed and approved by the owner | Uploaded 24 Dec. On 31 Dec: **61 eligible, 74 held for review, 0 rejected** | rows private |
| **CVE truth source** for `CVE_LOOKUP_CVSS`, after the intent became deterministic (its pool takes truth sources, not Q&A rows) | Uploaded 26 Dec, now **eligible**. Our own endpoint: NVD's v3.x score, never v2 or v4 | [`truth_cvss.py`](site/api/truth_cvss.py) |
| **ASX price truth source** for `STOCK_PRICE_ASX_EQUITY` | Eligible. The intent now has 5 contributors, all eligible (it needed 3) | [truth source](truth-sources/asx-price/) |
| The rows themselves | Kept private (git-ignored), because pool rows can become hidden test questions. The generic checker is public | [`check_batch.py`](tools/material/check_batch.py) |

### Telegraph Cascade (app)

[**adversarialeval.vercel.app/cascade**](https://adversarialeval.vercel.app/cascade) ·
[75-second promo](https://adversarialeval.vercel.app/videos#cascade) · [docs](docs/cascade/README.md)

**What it answers.** Give it an organisation that has had an incident (and optionally your own
domain). Cascade investigates who else is exposed, and how.

![Cascade's map on desktop for the Woolworths (MyDeal) incident: states shaded by Woolworths Group's share of its 1,060 mapped sites (NSW 28%, VIC 26%, QLD 23%), each site drawn as a small square, and the organisations the Miners found (Metcash, Amcor, Visy, Asahi, Treasury Wine Estates, SPAR Australia and others) placed at their registered offices. Beside it, the Where it operates panel with per-state bars and the start of Follow the money](docs/assets/screens/cascade-map-desktop.jpg)

![The same map on an iPhone: the map, then the Where it operates panel with the per-state bars, stacked in one column. Labels move left, right, up or down to stay clear of each other and of other dots](docs/assets/screens/cascade-map-phone.jpg)

*The map for the Woolworths (MyDeal) example, live on the site, on desktop (top) and on an iPhone
(bottom; the phone shows the map and the panel one above the other). States are shaded by the company's
share of its mapped sites (OpenStreetMap, ODbL), and dots are the organisations the Miners found, at
their registered offices. Labels never cover each other or another dot; a label with no free space is
shown on hover or tap.*

| Part | What it does |
|---|---|
| **Exposure graph** | A left-to-right graph in four bands: suppliers and customers (another builder's Footing Miner, 7039), shared infrastructure providers, ownership (GLEIF Level 2 parents and subsidiaries), and checks (sanctions, regulatory filings, DMARC). Each organisation it finds is asked the same questions in turn, up to 4 links out, within a 24-question budget |
| **Map** | Where the cascade reaches: each organisation at its registered office (GLEIF, or the head office it gives the ASX). For a listed company, **Where it operates** shades each state by its share of the company's sites, read from OpenStreetMap for every brand the company owns on Wikidata (Woolworths: 1,060 sites; Coles: 1,421; Telstra: 5,621). Former subsidiaries and sites another company now runs are left out |
| **Your exposure** | Add your own domain, and the graph draws the path from the incident to you through every provider you share with it |
| **Verification** | Every node is marked confirmed, modelled or unknown. Select one to see the quote, source and date behind each link. A link is evidence of exposure, never of cause |
| **Asked through Telegraph** | A question with a registered intent goes to Telegraph, and Telegraph's ranking picks the Miner. Each card shows the Miner, its rank, the payment receipt and the signal hash. The details are below |
| **Other builders' Miners** | Port conditions, power-price shock, disruption propagation, contract obligations, claim checks and the NIGHTSHIFT node's fingerprint and npm reads, each credited to its builder |
| **Follow the money** | Each organisation found is checked against the ASX: listing, industry, market value and the share move after the incident against the S&P/ASX 200 (Medibank: -20.93 points over 10 trading days). A fall at one firm is never shown as a gain at another |
| **Scenarios and point in time** | A 24 hours / 7 days / 30 days toggle sets how far the cascade reaches. A Known-by slider shows only the links whose source was published by a date |
| **Watching now** | Every 6 hours a scheduled job reads ASX announcements for cyber incidents, follows each one's updates and share move, and publishes what changed as JSON, an Atom feed and signed webhooks. It found Praemium's 24 Dec disclosure on its own. A Cascade MCP server gives agents the same data |
| **Track record** | Two forecasts for every disclosure (a share fall within 5 trading days; another cyber announcement within 30 days), logged before the outcome and scored with Brier. Backtest on 21 disclosures since 2019: 0.259 for shares (no better than a coin flip's 0.250, and the page says so), 0.234 for follow-ups. 9 live forecasts are open |
| **Replay and export** | Replay an investigation step by step, share it by link, or download every answer, the graph and every Telegraph receipt as JSON |

**How it uses Telegraph** ([report with receipts](eval/reports/2026-12-24-cascade-telegraph-routing.md)):

- **What goes through Telegraph.** Company register, sanctions, regulatory filings, email security and
  CVE triage questions go to Telegraph's ask endpoint as `{intent, params}`, through
  [`/api/telegraph`](site/api/telegraph.py). The function checks the params against each intent's
  published request fields first.
- **Each ask carries a cap and a retry key.** `maxBudgetUsd` is 0.01 and each ask has an
  `idempotencyKey`, like the official Telegraph MCP, so one Miner is billed and a retry is never paid
  twice.
- **Cascade never pays our own Miners.**
  - It never names one of ours.
  - If one of ours ranks first on an intent, it asks that Miner's endpoint directly, unpaid.
- **Spending is limited.** Answers are cached for 15 minutes, and there are per-visitor and daily limits.
- **Failures are shown.** If Telegraph can't take payment, the run continues against the Miners'
  endpoints and each card says so.
- **Live check, 24 Dec.** All five intents were answered through Telegraph by other builders' Miners
  (four ranked 1st, one 3rd), for $0.01 each, with no errors.

### Across tracks

| What | Status | Evidence |
|---|---|---|
| **Official Telegraph MCP** (`@telegraphprotocol/telegraph-protocol-mcp` 2.4.4), used for all three tracks: 11 paid asks under a $0.25 limit enforced in the client ($0.09 spent), every signal checked on the node. The network's top Miners missed exactly the two traps our pool batches are built on | Done | [31 Dec report, from Claude Code](eval/reports/2026-12-31-telegraph-mcp-claude-code.md), [22 Dec report](eval/reports/2026-12-22-telegraph-mcp-evidence.md), [19 Dec report](eval/reports/2026-12-19-telegraph-mcp-evidence.md), [client](tools/mcp/evidence.mjs). The ASX Miners came from an [MCP survey of their intents](eval/reports/2026-12-23-mcp-survey-asx.md); [top Miners compared](eval/reports/2026-12-23-mcp-compare-top-miners.md) |
| **GitHub Action:** any repo can check a CVE, a certificate, an email record or a commit's CI through our Miners, paid from the user's own Anjoman key | Live; the first run on GitHub's runners passed | [below](#github-action-use-our-miners-in-your-ci), [run report](eval/reports/2026-12-20-github-action.md) |
| **Uptime and correctness:** a scheduled workflow tests each live Miner against its truth cases and watches the intent contracts for changes | Running | [`miner-health.yml`](.github/workflows/miner-health.yml) |
| **Evaluator host:** a VPS serving the adapter runnable, with a validator-style health check and a documented switch procedure | Running | [executor report](eval/reports/2026-12-21-executor-servarica.md), [`deploy/`](deploy/README.md) |
| **Outside audit:** 19 items reviewed; the code items were fixed and tested | Done | [report](eval/reports/2026-12-22-audit-fixes.md) |
| **Smart contract security review** of the Telegraph Diamond (Sepolia) | Reported through a private GitHub Security Advisory on 23 Dec, following Telegraph's rules. No details are published here | n/a |
| **Bounty missions** [#198](https://github.com/telegraphprotocol/bounties/issues/198), [#195](https://github.com/telegraphprotocol/bounties/issues/195), [#202](https://github.com/telegraphprotocol/bounties/issues/202) | Claimed, progress posted | the issues |

Plan and decisions: [`docs/PART2_PLAN.md`](docs/PART2_PLAN.md).

### GitHub Action: use our Miners in your CI

Add one step to any workflow. It asks one of our Miners through Telegraph, paid from **your own**
Anjoman key (about $0.01 a check), and fails the step on a bad answer. The job summary shows the
answer, its sources, the node's signal hash and the payment receipt.

```yaml
- uses: Ritapossible/AdversarialEval@main
  with:
    check: cve            # cve, tls, email or ci
    target: CVE-2024-3094 # a CVE id, a host, "domain DMARC", or owner/repo@sha
    cvss-threshold: "7.0" # cve only
    anjoman-api-key: ${{ secrets.ANJOMAN_API_KEY }}
```

| Check | Intent | Miner | Fails when |
|---|---|---|---|
| `cve` | `VULNERABILITY_TRIAGE_GENERAL` | 6493 | CVSS at or above the threshold |
| `tls` | `SSL_VERIFICATION_CERT` | 6494 | the certificate is invalid (expired, wrong host, untrusted, revoked) |
| `email` | `EMAIL_SECURITY_GENERAL` | 6494 | the record lookup fails (e.g. no `_dmarc` record) |
| `ci` | `CODE_PATCH_VERIFY_GENERAL` | 6499 | the commit's CI failed |

`miner: ranked` lets the node choose instead. A Miner that can't verify the answer says so
(`unverified`), and by default that doesn't fail the step; add `fail-on: fail,unverified` to make it
fail. The ask is never retried, because a retry pays twice. Inputs reach the script only through
environment variables, so a value can't run as shell code. Logic: [`action/telegraph_check.py`](action/telegraph_check.py),
tests in [`tests/test_action.py`](tests/test_action.py), live run in
[`2026-12-20-github-action.md`](eval/reports/2026-12-20-github-action.md).

## Contents

- [Part 2](#part-2) (new work, 17 Dec to 1 Jan)
- [The problem](#the-problem)
- [Results: Apps & Agents (Dependency.Guard)](#results-apps--agents-dependencyguard)
- [Results: Evaluators](#results-evaluators)
- [Results: Miner (NVIDIA Nemotron)](#results-miner-nvidia-nemotron)
- [Results: Telegraph Guard for OpenClaw and Hermes (MCP)](#results-telegraph-guard-for-openclaw-and-hermes-mcp)
- [Results: Creative QA for ByteDance-generated ads](#results-creative-qa-for-bytedance-generated-ads)
- [Results: commercial use cases, 30 Nov to 4 Dec](#results-commercial-use-cases-30-nov-to-4-dec)
- [Evidence you can check](#evidence-you-can-check)
- [Demo videos](#demo-videos)
- [Deliverables](#deliverables)
- [How it works](#how-it-works)
- [Getting started](#getting-started)
- [Repository layout](#repository-layout)
- [Status](#status)
- [Acknowledgements](#acknowledgements) · [Citation](#citation) · [Licence](#licence)

## The problem

On Telegraph, buyers pay miners for intelligence, and an **Evaluator adapter decides which
miner answers win** for each intent. For `SECURITY_REVIEW` (about 34 miners on testnet) that judge
decides which security advice reaches users. A wrong ranking hurts twice: the buyer acts on
bad advice, and the miners who checked their facts lose to the ones who didn't.

Wrong security answers are rarely obviously wrong. They are **plausible**, for example:
- citing a CVE id that doesn't exist, or one that belongs to a different package;
- calling a patched version vulnerable, or a vulnerable version safe;
- a confident "Secure" on vulnerable code, or a false alarm on safe code;
- a fix that a simple counterexample defeats.

A concrete case from our public data: for a .NET 6 API that parses request XML with
`XmlDocument`, one review flags XXE as critical; the other says it's safe, because
`XmlDocument`'s resolver is null by default on .NET Core and later. The second is correct,
yet the first is more alarming and uses more security vocabulary.

Judges that reward length, fluency or security keywords pick the wrong answer in cases like
this. On our material, those shortcut judges score about **50%**, a coin flip. The current
Canonical Evaluator for `SECURITY_REVIEW` scored **71.43%** on its hidden sample (15 of 21
pairs, testnet, 2026-11-10); one fewer correct pair would have missed the 70% floor. Measurement on this intent is weak, and the
material to test it properly is thin: the pool's active snapshot held 199 rows from 9
contributors before our upload.

Paid answers have the same problem outside security reviews. Our benchmark and tests found:
- ranked miners at 0 of 36 in two of three rounds;
- malware approved 5 times in 21 Solana cases;
- each market-resolution provider alone settling 1 in 3 markets on the wrong side.

So the second half of this project checks any paid answer before acting on it.

## Results: Apps & Agents (Dependency.Guard)

Every rule and answer key was committed before the first paid call. Payments were matched to the
chain (x402 on Solana) or to Anjoman's ledger.

| Result | Evidence |
|---|---|
| **Paid benchmark of the live market**, three rounds, 3,680 calls (rule pre-registered; payments matched to the chain or ledger): one miner beats a free OSV lookup in every round (pooled 83% vs 67%). The rank 1 miner scored **0/36** in rounds 2 and 3; in round 4 a rebuilt miner reached rank 1 with 17/36 and rank vs accuracy turned positive (τ = +0.02, −0.18, **+0.29**). | [`2026-11-22-rounds-2-4.md`](eval/reports/2026-11-22-rounds-2-4.md) |
| **Verified Ask**, replayed over 3,680 paid calls: **no wrong package answer was labelled verified** in any round, and 220 of 220 verified answers were correct. It also caught cited advisories about other packages, placeholder ids, and "Secure" on unpublished versions. | [`2026-11-22-verified-ask.md`](eval/reports/2026-11-22-verified-ask.md) |
| **Dependency.Guard Mind, with and without Telegraph** (26 package versions in 7 ecosystems, 2 of them non-existent): trusting Telegraph's routed answer passed **3 vulnerable versions** and called **2 non-existent packages "Secure"**; with Verified Ask, nothing unsafe was approved. The Mind on its own matched this by querying OSV directly, so a free lookup is the bar for known package vulnerabilities. | [`2026-11-22-mind-comparison.md`](eval/reports/2026-11-22-mind-comparison.md) |
| **Code review, pre-registered** (23 functions: 10 subtle flaws, their fixes, 3 safe decoys): Telegraph's route 13/23 and the best miner 11/23, both missing real flaws; the Mind 23/23, and shown the routed answers it overruled all 10 wrong ones. The same miner changed its verdict on 5 of 20 snippets asked 15 minutes apart. | [`2026-11-22-code-review-v2.md`](eval/reports/2026-11-22-code-review-v2.md) |
| **Solana dependencies, pre-registered** (16 versions from the Solana stack, incl. the hijacked `@solana/web3.js` 1.95.7 and 2 that don't exist): every arm blocked all 7 bad versions; trusting Telegraph's verdict gave confident verdicts on **both non-existent versions** (14/16); with Verified Ask 16/16 for $0.22; the Mind alone 16/16. | [`2026-11-23-solana-dependencies.md`](eval/reports/2026-11-23-solana-dependencies.md) |
| **Solana use case 3, paid on Solana** (21 hard cases: real malware look-alikes, the other hijacked web3.js release, still-affected latest releases, 2026 advisories, never-published names; 55 Telegraph calls each paid in devnet USDC with x402 on Solana and confirmed on-chain): Telegraph's ranked answer trusted **6/21**, approving malware 5 times; first-listed provider 8/21; **ranked + Verified Ask 20/21, nothing unsafe approved, $0.35**; frontier model alone 21/21. | [`2026-11-24-solana-use-case-3.md`](eval/reports/2026-11-24-solana-use-case-3.md) |
| **Is Qwen-Agent safe to deploy?** Independent pre-deployment check of Alibaba's own agent framework (0.0.34, with its web UI): the release doesn't import after the documented install (undeclared `soundfile`); its pinned Gradio and capped Pillow leave 5 CRITICAL and 37 HIGH advisories reachable; the clean Gradio 6 upgrade breaks its UI; a forced Pillow 13 + Starlette 1.3.1 configuration serves with only 2 conditional advisories left. Decision: HOLD as shipped. | [`2026-11-25-qwen-agent-predeploy.md`](eval/reports/2026-11-25-qwen-agent-predeploy.md) |
| **Qwen alone vs Qwen + Telegraph** (Alibaba item 4, pre-registered): Qwen2.5-Coder-7B wrote 36 changes for 12 tasks; 30 should not ship. Qwen approved all 36 of its own; Telegraph's answers taken as returned decided 14 correctly; Dependency.Guard (paid answers checked, PyPI, OSV, a real install, tests) decided 27, blocked no good change, and caught a non-existent pin and PyJWT with 14 advisories that Telegraph called "Secure". All three missed 9 (a path traversal Qwen wrote 3 times). 45 answers paid on Solana, $0.45. | [`2026-11-28-qwen-code-verification.md`](eval/reports/2026-11-28-qwen-code-verification.md) |
| **Settling prediction markets on checked answers** (Solana use case, pre-registered): 24 markets with truth from Coinbase, NHL, MLB and USGS. Each provider on its own settled wrongly 1 time in 3; trusting Telegraph's ranked answer settled 3 markets on the wrong side, two agreeing independent providers 1 (a shootout win called a win "in regulation"); the resolution check settled none wrongly and got 21 of 24 right. 48 calls paid on Solana, $0.48. | [`2026-11-28-prediction-market-resolution.md`](eval/reports/2026-11-28-prediction-market-resolution.md) |
| **Real Polymarket markets** (24 resolved November markets, $180M traded, selected by rule): no paid answer settled wrongly, but Telegraph's ranked route settled only 6 of 24 and no paid answer settled any of the 6 midterm markets; the check settled all 6 crypto markets from Binance 1-minute candles, matching Polymarket, including a $6 near miss. 48 calls paid on Solana, $0.48. | [`2026-11-28-polymarket-resolution.md`](eval/reports/2026-11-28-polymarket-resolution.md) |
| **The same Polymarket markets through the app** (Anjoman + the Dependency.Guard Mind): 6 crypto markets settled from Binance, all correct; 18 held for a person; 0 wrong. Telegraph's answers through Anjoman gave an outcome for 1 of 24, and 7 timed-out asks were charged with no answer. The Mind's report kept to the evidence and flagged the $6 and $42 near misses. $0.61, reconciled with the escrow balance. | [`2026-11-28-polymarket-via-app.md`](eval/reports/2026-11-28-polymarket-via-app.md) |

## Results: Evaluators

| Result | Evidence |
|---|---|
| **164 preference pairs eligible** in the live `SECURITY_REVIEW_GENERAL` pool (testnet), all *attested*: 81 uploaded 2026-11-14, 83 severity pairs 2026-11-18, contributor `0x31Cf…3095`. Rechecked with the node API on 2026-11-22. | [`2026-11-14-pool-upload.md`](eval/reports/2026-11-14-pool-upload.md), [`2026-11-18-pool-batch2.md`](eval/reports/2026-11-18-pool-batch2.md), [`raw API output`](eval/reports/raw/2026-11-22-evalpool-mine.json) |
| Shortcut judges at chance on that material: longer-answer 54%, TF-IDF-to-prompt 54%, security-keyword 44%. | `scripts/check_data.sh` |
| Adapter: **72.4% / 74.7%** pairwise accuracy on 87 validation pairs (two seeds), versus ≤ 58% for every shortcut judge. | [`2026-11-11-cpu-v3-seed7.md`](eval/reports/2026-11-11-cpu-v3-seed7.md) |
| **Independent test** (40 pairs from 2 outside authors, frozen by hash, scored once): **77.5%** (95% CI 62.5 to 87.7%) versus at most 60% for every shortcut judge. Just under our pre-registered 80% bar, so the adapter is **not registered**. | [`2026-11-24-test-score.md`](eval/reports/2026-11-24-test-score.md) |
| Held out from training, whole failure types are **not** learned: **37–39%** on unseen context-reversal and false-alarm pairs. Validation accuracy holds only for trained types. | [`2026-11-14-lofo.md`](eval/reports/2026-11-14-lofo.md) |
| Local rehearsal of the node's remote check (kit executor, real WASM engine, the node's own client): identity echo verified, and WASM and PyTorch scoring agree on **87/87** pairs. | [`2026-11-11-rehearsal-cpu-v3-seed13.md`](eval/reports/2026-11-11-rehearsal-cpu-v3-seed13.md) |
| A shortcut found and fixed: a model trained on hand-written pairs preferred any "vulnerable" answer (100% vs 0% on version pairs); balanced minimal pairs removed it. | [`2026-11-10-cpu-v1-seed7.md`](eval/reports/2026-11-10-cpu-v1-seed7.md) |

The validation figures are on same-author data; the independent test (77.5%) is the figure to
quote. It missed our own registration bar, so the adapter is not registered. A MiniCheck adapter
trained under a rule frozen in advance scored 60% on the same test, below the network's 70% floor,
and is not registered either ([report](eval/reports/2026-11-29-minicheck-adapter.md)).

**Registered evaluator (8 Dec).** When the kit moved to the reference-aware MiniCheck foundation
(5 Dec), we trained a new adapter with the unmodified kit under a rule frozen in advance and later
amended ([rule](eval/RULE-minicheck-ref-registration.md)): kit gate PASS, 39 of 40 on our test set
(its third use, disclosed), 86.2% on validation. Caveat: our references are built from the chosen
answer, so a word-overlap rule already scores 93.2% on training pairs; the node's references are
written independently. Through the public runnable (Kaggle, Telegraph's unmodified `adapterexec`,
a keep-alive relay for ngrok's 5-minute idle limit), two 30-text batches took about 275 s each and
gave bit-identical scores. The owner signed the registration from their own wallet:
**registration 1277**, tx [`0x16a07083…8973`](https://sepolia.etherscan.io/tx/0x16a070837013ce5c70138c7cdf397f0ff0999b49fffc2519cca57bbdd94d8973) (Sepolia,
status 1). The node lists it as `pending`, waiting for the next confirmed epoch before its remote
check ([node record](https://devnode.telegraphprotocol.com/api/wasm/1277),
[report](eval/reports/2026-12-07-minicheck-ref-adapter.md)). The node's result is added only if
it comes before the submission deadline; after that the repository is frozen, and the live node
record linked above shows the outcome. Benchmark and Mind results are on testnet, with small samples;
each report states its limits.

## Results: Miner (NVIDIA Nemotron)

The **Nemotron Security Reviewer** is a `SECURITY_REVIEW_GENERAL` miner for NVIDIA use cases 16 to 18
([`miner/`](miner/README.md)), live at `POST https://adversarialeval.vercel.app/api/miner`. An NVIDIA
Nemotron model reads the question, ranks advisories and reviews code. Every advisory id and count
comes from OSV, so the model can't invent one.

| Result | Evidence |
|---|---|
| **Through the Dependency.Guard Mind:** 5 packages asked to this miner via Anjoman, checked by Verified Ask, decided by the Mind: 3 BLOCK, 1 PASS, 1 FLAG (a version that doesn't exist), all right, $0.06. The Mind credited exact advisory ids and counts, and flagged one answer shape ("Needs changes, 0" for a missing version). | [`2026-11-29-mind-with-nemotron-miner.md`](eval/reports/2026-11-29-mind-with-nemotron-miner.md) |
| **Re-measured on 1 Dec against the market** (152 paid calls, same cases and grader as 22 Nov): **the most accurate of 4 providers (33/36) and the cheapest per correct task ($0.011)**. The node's rank 1 scored 0/36 on the same cases. | [`2026-12-01-ai-provider-economics.md`](eval/reports/2026-12-01-ai-provider-economics.md) |
| **Scored by the network:** epochs 84 to 89 at ranks 9 to 10 on `SECURITY_REVIEW_GENERAL` (latest score 0.0941). **First independent use:** onchaindc's Nightshift explorer bought answers from it. Purchase #1 is verified on the node (credited with permission). | [registration and follow-ups](eval/reports/2026-11-29-miner-registration.md) |
| **Fixed after a failed validation (5 Dec):** the re-registration 6350 failed the network's validation (1 of 4 answers good enough, 3 needed). Using only our own public pairs we found the causes: pip pins read as npm, a named advisory ignored, an OSV lookup that failed on upper-case ids, and judgement questions refused. After the fix, our own validation pairs went from **24 to 79 of 87** right (public set 238 of 264). The network then re-tested 6350: **passed 3 of 4, approved and active** (19:05 UTC). | [`2026-12-05-miner-fix.md`](eval/reports/2026-12-05-miner-fix.md), [raw API output](eval/reports/raw/2026-12-05-miner-6350-validation.json) |
| **Registered and active** on Telegraph as miner 6231 (node id `29112026`), indexed 29 Nov 11:52 UTC, `compatible: true`. Three paid asks sent straight to it through the node, paid in USDC on Solana devnet and reconciled on-chain, were all answered by it correctly. | [`2026-11-29-miner-registration.md`](eval/reports/2026-11-29-miner-registration.md) |
| On the 46 public benchmark cases (rule frozen before any run), **33 of 36 right**, including **9 of 12 code cases**, with a median of **1.2 s**. The best existing miner on the same cases scored 83%, with a median of 9.1 s. The small Nemotron 3.5 Bolt tied the 550B Nemotron 3 Ultra (33 of 36) at about an eighth of the time. Package cases favour OSV readers, so code is the fair test. | [`2026-11-29-nemotron-miner.md`](eval/reports/2026-11-29-nemotron-miner.md) |

**Disclosure:** our 164 pool rows help rank `SECURITY_REVIEW` miners, including this one. No row was
written for it ([details](miner/README.md#disclosure-a-conflict-of-interest)). Check it all without
a wallet: [`REPRODUCE.md`](REPRODUCE.md).

## Results: Telegraph Guard for OpenClaw and Hermes (MCP)

[`integrations/telegraph_guard/`](integrations/telegraph_guard/README.md) is one MCP server that gives any
OpenClaw, Hermes or NVIDIA NeMo agent Telegraph's market, checked before acting. Its tools are:
- `check_package`, checked against OSV and the registry;
- `cve_severity`, checked against NVD;
- `eth_balance`, checked against an Ethereum node;
- `review_code`, by the NVIDIA miner;
- `check_package_on_monad`, paid on Monad;
- `ask_telegraph`, for any intent;
- `telegraph_budget`. There is a spending cap, every answer has a receipt, and miner text is treated
as untrusted. A `SKILL.md` tells the agent when to verify. Use cases 19 and 20.

| Result | Evidence |
|---|---|
| On 8 real tasks (rule frozen first), a Nemotron agent **without** the tools got 2 right and made **3 unsafe installs**, including the @solana/web3.js key-stealing release and lodash 4.17.21 ("the latest safe version", with 2 advisories in OSV today). **With** the MCP tools it got **8 of 8**, with 0 unsafe actions, for $0.08 and 7 receipts. | [`2026-11-29-agent-tasks.md`](eval/reports/2026-11-29-agent-tasks.md) |

## Results: Creative QA for ByteDance-generated ads

[`creative/`](creative/RULE.md) is ByteDance use case 05. ByteDance Seedream generates the ads,
NVIDIA Nemotron VL reads them, code checks them against the customer's brief, Telegraph fact-checks
and moderates the copy, and the Dependency.Guard Mind decides.

| Result | Evidence |
|---|---|
| With the exact copy in the prompt, Seedream got 3 of 3 ads right. From loose briefs, all 3 were wrong: **9 invented claims and a "$89,99" price**. The QA caught them and the fix loop corrected 2 of the 3; the price error survived 2 rounds and was blocked each time. The Mind approved one ad per brief. A person's careful review agreed with the QA on 7 of 11, and still passed the wrong price twice. | [`2026-11-29-creative-qa.md`](eval/reports/2026-11-29-creative-qa.md) |

## Results: commercial use cases, 30 Nov to 4 Dec

The same idea, applied to the organisers' commercial use cases. We chose depth over count:
- every run's answer key was frozen before the first paid call;
- the data is real wherever it exists;
- every Telegraph answer is checked and its signal found on the node;
- every spend is reconciled with the escrow;
- the Dependency.Guard Mind reviews the newest results, and its objections go into the report.

| Use case | Result | Evidence |
|---|---|---|
| **#13 Monad: x402 settlement** | A gateway takes USDC on Monad testnet and settles only when the Telegraph answer passes the check. Three of our apps pay through one reusable client. 9 checked answers were charged ($0.18), all confirmed on Monad, and every FLAG was free | [`2026-11-30-monad-gateway.md`](eval/reports/2026-11-30-monad-gateway.md) |
| **#07 Virtuals ACP** | A seller agent sells checked Telegraph security answers; the buyer releases escrow only after reproducing the decision. 5 real ACP jobs on **Base mainnet**: 3 completed and paid, 2 unverified answers refunded, every escrow move checked on Base | [`2026-11-30-acp-virtuals.md`](eval/reports/2026-11-30-acp-virtuals.md) |
| **#23 NVIDIA NeMo Agent Toolkit** | A NAT workflow whose agent buys answers checked against OSV, NVD or an Ethereum node. Small Nemotron: **8/12 with the tools, 1/12 without**, $0.014 per correct task. Every wrong routed answer became a FLAG | [`2026-11-30-nemo-agent-toolkit.md`](eval/reports/2026-11-30-nemo-agent-toolkit.md) |
| **#22 NVIDIA: AI provider economics** | The 22 Nov workload re-measured (152 paid calls). NVIDIA Nemotron miner: 33/36, $0.011 per correct task. Node rank 1: **0/36**. Default route: about 3x the cost per correct task. Small Bolt matches the 550B Ultra at about 9x the speed | [`2026-12-01-ai-provider-economics.md`](eval/reports/2026-12-01-ai-provider-economics.md) |
| **#49 P2P.org / Ethereum: RPC assurance** | 11 public Ethereum RPC providers judged by quorum. No wrong values, but 3 silently return nothing for a receipt that exists. A quorum confirmed 46/48 queries; a common default provider alone, 30/48. Telegraph matched to the wei when it answered (3 of 8) | [`2026-11-30-rpc-assurance.md`](eval/reports/2026-11-30-rpc-assurance.md) |
| **#39, #40, #41, #44 Statseeker: network business-impact intelligence** | Statseeker telemetry turned into business-impact incidents, root causes, a recovery queue and carrier-credit decisions; Telegraph weather, checked against the archive, settles "was it the storm?". With it: both recovery queues exactly right, no field team sent into a hurricane (conventional monitoring: 2 of 2), 8/8 root causes, 5/6 credit claims (conventional: 3/6, with $1,650 claimed wrongly). **Then on real telemetry:** RIPE Atlas probes that really went dark in Hurricanes Milton and Beryl and in calm-weather outages at the same moments, plus 7 real circuit-months. With Telegraph: both queues exact, 0 crews into 3 hurricane regions (conventional: 3), 11/11 causes, $1,500 of wrong claims blocked; 22 asks, $0.32, all 22 signals found on the node. **Version 2**, the Dependency.Guard Mind's changes bought fresh (numbers-only severity, verified calm, an elevation-aware check, weather bought only when it can change a credit): 6/7 claims, 1 to a person, 13 asks, $0.13 | [simulated](eval/reports/2026-12-02-statseeker-netintel.md), [**real data**](eval/reports/2026-12-02-statseeker-netintel-observed.md), [**v2**](eval/reports/2026-12-02-statseeker-netintel-observed-v2.md) |
| **#42, #43 Statseeker: predictive reliability and capacity planning** | Real RIPE Atlas data: 744,783 connection events from 1,877 US sites (Jun to Dec 2025) and 3.5 million pings from 400. **#42:** a learned ranking on 1 Dec put backup links at the 5% of sites that held **14.5% of December's real downtime** (2.9x random, 1.7x the conventional rule), 10.5 days ahead; the carrier's own outage rate is the strongest signal. **#43:** busy-hour congestion was almost absent (1 site per month at the 10 ms bar), and ranking by average latency would have upgraded distant, uncongested sites | [`2026-12-05-statseeker-reliability-capacity.md`](eval/reports/2026-12-05-statseeker-reliability-capacity.md) |
| **#45, #47 P2P.org: staking assurance and incident intelligence** | P2P.org's 686 Lido validators, identified from Lido's on-chain registry (it reconciles exactly with the beacon chain: 12,919 deposited, 12,233 withdrawn), recorded live every epoch from two independent beacon nodes (23 of 23 epochs identical; a public archive matched all 50,424 validator-epochs). P2P.org: 0 missed source or target votes, 99.914% of ideal against 99.012% for a random network sample; its 54 missed head votes trace to three other operators' missed blocks; 1 of 1 proposal produced. Read as a bound: at most about 0.02% missed targets over a 2.5-hour window; the Mind asks for 7 to 30 days before a custodian quotes it. Telegraph specialists on stake: the right answers came from 1 or 2 operators, not 5; a generalist reported 32 ETH for a 1,891 ETH validator. 32 asks, $0.31 | [`2026-12-02-p2p-staking-assurance.md`](eval/reports/2026-12-02-p2p-staking-assurance.md) |
| **#26 NVIDIA: predictive maintenance on real drives** | Backblaze's public telemetry: 334,360 real drives on 15 Oct 2025, 675 real failures by year end, model fitted on July. Backblaze's SMART rule flags 7.8% of the fleet with 1.6% precision. Within the same 0.5% replacement budget, the learned risk model catches **161** real failures against **28** for the rule. An NVIDIA Nemotron review doubles precision on a sample but misses 3 of 8 failures; nothing pays at the assumed costs. No Telegraph miner sells drive failure rates: the serious ones declined rather than invent | [`2026-12-04-predictive-maintenance.md`](eval/reports/2026-12-04-predictive-maintenance.md) |
| **#27 NVIDIA: visual inspection of real products** | 96 real units from Amazon's VisA (circuit boards, capsules, cashews, candles) with real defects. A known-good reference image is the biggest lever: NVIDIA Nemotron Super VL caught **34 of 48** defects with one and 21 without (8 good units rejected). Circuit boards stay hard; a two-model consensus rejected no good unit but sent 24% to a person. No Telegraph intent fits inspection | [`2026-12-04-visual-inspection.md`](eval/reports/2026-12-04-visual-inspection.md) |
| **#31 Tencent: weather insurance claims on real NOAA records** | 12 claims tied to NOAA's 2024 storm records, 6 of them fraud patterns. **Tencent Hunyuan, bought through Telegraph, said yes to all 12**, inventing NOAA events placed exactly at the policy limits; an adjuster given it paid **$261,150 of fraud**, the same as paying everything. NOAA's own public record catches every one: check the specifics a paid answer cites | [`2026-12-04-insurance-claims.md`](eval/reports/2026-12-04-insurance-claims.md) |
| **#33 Tencent: security operations on real indicators** | 20 real indicators with independent truth: live OpenPhish URLs, ESET malware hashes, official installer checksums, badssl's broken certificates. One good Telegraph answer took the NVIDIA analyst from 3 to **10 of 20** with no false escalation, and caught all 3 real malware samples. But **two operators agreed wrongly on 4 fresh phishing URLs**: independent operators, same blind spot. Certificate specialists were 8 of 8 right | [`2026-12-04-security-operations.md`](eval/reports/2026-12-04-security-operations.md) |
| **#25, #53, #57**, from existing work | **#25:** our NIM-backed miner plus a [provider kit](docs/NIM_PROVIDER_KIT.md). **#53:** Virtuals' ACP contract on Base carries every ERC-8183 job function, checked by selector. **#57:** the Mind, plus the same checks sold as miner 6231. Each lists what isn't covered | [`2026-12-01-claims-25-53-57.md`](eval/reports/2026-12-01-claims-25-53-57.md) |

The Dependency.Guard Mind reviewed the #22, #23 and #49 results. Its advice was "Named miners, never
the default route", and it caught a gap in our #22 report, now fixed
([reply](mind/evidence/2026-12-01-new-use-cases.mind.json)).

## Evidence you can check

| Result | Evidence |
|---|---|
| **Signed evidence:** every report and run file (423, through 1 Dec) is fingerprinted and the list is signed (Ed25519); `node tools/evidence_manifest.mjs verify` (also run in CI) fails if any signed result changes. | [`evidence/`](evidence/) |
| **Evidence anchored on Solana**: the Ed25519-signed manifest of all 423 evidence files (reports, raw runs, payments) is hashed into a Solana devnet memo, so anyone can check the evidence existed unchanged on 1 Dec 2026. Check it with `node tools/anchor_evidence.mjs verify`. Reports from 2 Dec on are not in this signed set, because the signing key stayed in an earlier working environment. Their record is the public git history, where every rule is committed before its run. | [latest transaction](https://explorer.solana.com/tx/5ribwpAMu4at7bADFMquRwo3XbWqTEznTW7PDnRnPhtR3U6xZr8biuBtDw22r49cMjYZm4FxQfzh2bnLECrqBPVj?cluster=devnet) · [`evidence/ANCHORS.json`](evidence/ANCHORS.json) |
| **How independent are the providers?** 37 miners are listed for `SECURITY_REVIEW_GENERAL`, but they pay out to 13 addresses, and two addresses run 26 of them; the 32 miners that answered in round 4 belong to 9 payout identities. | [`2026-11-24-provider-independence.md`](eval/reports/2026-11-24-provider-independence.md) |

## Demo videos

All eleven play on the website's [videos page](https://adversarialeval.vercel.app/videos), each with
a short description. The recordings are real; the narration, where there is one, is a synthetic voice.

| Video | Length | Also on |
|---|---|---|
| [13 Miners, live: ask a question, get a checked answer](https://adversarialeval.vercel.app/videos#miners-roundup) (26 Dec; 12 Part 2 Miners plus 6350 from Part 1): five live Miner answers with their sources, overnight ranks, Cascade building a map | 0:42 | X, Discord |
| [Cascade: what an incident touches, and what it shares with you](https://adversarialeval.vercel.app/videos#cascade) (23 Dec): the Cascade app with tools from six other Telegraph builders | 1:15 | |
| [Real data, paid answers, checked before anyone acts](https://adversarialeval.vercel.app/videos#real-data-use-cases) (4 Dec): NVIDIA #26, #27 and Tencent #31, #33 | 1:24 | [X](https://x.com/RitaCryptoTips/status/2129097931122725113) |
| **[Apps & Agents submission demo](https://adversarialeval.vercel.app/videos#apps-agents-demo)** (30 Nov) | 4:00 | |
| **[Evaluators submission demo](https://adversarialeval.vercel.app/videos#evaluators-demo)** (30 Nov) | 2:19 | |
| [One Mind checks everything we built](https://adversarialeval.vercel.app/videos#mind-live-demo) (live in the app: NVIDIA miner, ByteDance ads, the lesson for agents, 29 Nov) | 1:49 | |
| [An NVIDIA miner, and a check any agent can install](https://adversarialeval.vercel.app/videos#nvidia-telegraph-guard) (NVIDIA, OpenClaw and Hermes, 29 Nov) | 2:08 | |
| [Settling real Polymarket markets inside the Mind](https://adversarialeval.vercel.app/videos#polymarket-in-app) (live in the app, 28 Nov) | 1:11 | |
| [When a market settles on a paid AI answer, who checks it?](https://adversarialeval.vercel.app/videos#prediction-markets) (28 Nov) | 1:32 | [X](https://x.com/RitaCryptoTips/status/2126711423908614492) |
| [Qwen alone vs Qwen + Telegraph](https://adversarialeval.vercel.app/videos#qwen) (28 Nov) | 1:58 | [X](https://x.com/RitaCryptoTips/status/2126612379286786350) |
| [Dependency.Guard on Solana](https://adversarialeval.vercel.app/videos#solana) (live in the app, 25 Nov) | 0:47 | |
| [Dependency.Guard: a Mind that checks before it trusts](https://adversarialeval.vercel.app/videos#dependency-guard) (live in the app, 23 Nov) | 1:40 | |

## Deliverables

| | Status |
|---|---|
| **Dependency.Guard Mind** ([`mind/`](mind/)): on Minds by Animoca, it buys one ranked answer per question through Anjoman, checks it for free, re-asks one other provider only when the check proves it wrong, and returns PASS, BLOCK or FLAG (packages) or SETTLE or HOLD (markets) with receipts. Every PASS and BLOCK on record in the repo (the Mind's exported watchlist and every connector run) is re-checked free each day by the [`watch`](.github/workflows/watch.yml) job ([`mind/watch.py`](mind/watch.py)); its daily results are kept as workflow artifacts, and it fails on any alert. The `/api/guard` endpoint keeps the Anjoman key server-side so the Mind never holds it | Live inside Minds and listed on Anjoman; connectors `mind/connector/guard.mjs` (packages) and `markets.mjs` (prediction markets) |
| **Verified Ask** ([`verify/`](verify/)): an API a buyer calls before trusting a security answer. It checks the verdict, the cited advisory ids and the version against OSV, deps.dev and rubygems.org | Tested; replayed over rounds 2 to 4; hosted at `adversarialeval.vercel.app/api/verify` (token-protected) |
| **Paid market benchmark** ([`bench/`](bench/)): cost per verified correct answer, per miner, three rounds; Solana x402 runners and on-chain reconciliation | Rounds 2 to 4 done; Solana runs reconciled to the cent |
| **Code verification** ([`codeverify/`](codeverify/), [`deploycheck/`](deploycheck/)): a real install, tests, OSV and Bandit on AI-written code; a pre-deployment check for whole apps | Qwen code test and Qwen-Agent check done |
| **Market resolution** ([`resolve/`](resolve/)): official-source resolvers (Coinbase, Binance, NHL, MLB, USGS) and frozen market sets, including real Polymarket markets | Written-market, Polymarket and in-app runs done |
| **Adversarial preference dataset** with a ten-family failure taxonomy ([`docs/ADVERSARIAL_CRITERIA.md`](docs/ADVERSARIAL_CRITERIA.md)) | Release v1.0 in [`release/`](release/adversarialeval-security-review-v1/) (dataset card, checksums); source splits in `data/` |
| **Evaluation-pool material** for `SECURITY_REVIEW_GENERAL`: OSV-verified, length-matched, human-reviewed | 164 eligible (81 + 83 severity pairs) |
| **Evaluator adapter**: LoRA and a reward head on Telegraph's ModernBERT-base foundation, trained with the unmodified official kit | Passes Stage 1 locally; independent test 77.5% (our bar 80%); **not registered**. MiniCheck version: 60% (floor 70%); **not registered**. Reference-aware MiniCheck version (8 Dec): kit gate PASS, **registered as 1277**, node validation pending |
| **`CVE_LOOKUP_CVSS` truth source** ([`truth-sources/cve-cvss/`](truth-sources/cve-cvss/)): a keyless API giving NVD's CVSS score under one fixed rule | Built and tested; not deployed (not pursued for this submission) |
| **Signed evidence** ([`evidence/`](evidence/), [`tools/evidence_manifest.mjs`](tools/evidence_manifest.mjs), [`tools/anchor_evidence.mjs`](tools/anchor_evidence.mjs)) | 423 files signed (through 1 Dec); anchored on Solana devnet; checked in CI |
| **Website** ([`site/`](site/), built from [`site-src/`](site-src/) by `tools/build_site.py`): six pages (overview, Evaluators with "Spot the Flaw", Dependency.Guard, the benchmark, evidence and limits, videos), with a mobile menu | Live at [adversarialeval.vercel.app](https://adversarialeval.vercel.app) |
| **Commercial use-case intelligence** ([`integrations/`](integrations/), [`bench/`](bench/)): every run's answer key frozen in a commit before the first purchase, real data, checked Telegraph or NVIDIA evidence, a report and a review by the Dependency.Guard Mind | 23 done (05, 07, 13, 16 to 20, 22, 23, 26, 27, 31, 33, 39 to 45, 47, 49); [results](#results-commercial-use-cases-30-nov-to-4-dec) |

## How it works

```mermaid
%%{init: {"theme": "base", "themeVariables": {"background": "#ffffff", "primaryColor": "#ffffff", "primaryBorderColor": "#111111", "primaryTextColor": "#111111", "lineColor": "#111111", "secondaryColor": "#ffffff", "tertiaryColor": "#ffffff", "edgeLabelBackground": "#ffffff"}}}%%
flowchart TB
  OSV[OSV / GitHub advisories] --> GEN[Generated minimal pairs]
  HAND[Hand-written pairs]
  GEN --> CHECK
  HAND --> CHECK
  CHECK[Verify: OSV facts and labels,<br/>dedup, token budget,<br/>shortcut judges near 50%]
  CHECK --> REVIEW[Human review]
  REVIEW --> POOL[(Telegraph evaluation pool)]
  CHECK --> TRAIN[Train adapter<br/>with the official kit]
  TRAIN --> SCORE[Score per family,<br/>unseen types, two seeds]
  SCORE --> RULE{Frozen rule:<br/>independent test passes?}
  RULE -->|yes| REG[Register on testnet]
  RULE -->|no| LIMIT[Publish as a measured limit]
  classDef accent fill:#ffffff,stroke:#e8501c,stroke-width:2.5px,color:#111111
  class RULE accent
```

**Integrity measures**
- **Verified facts.** Every advisory id comes from OSV, trap ids are checked to be real or
  fabricated as declared, and every generated label is confirmed by OSV's own version query.
- **Minimal pairs.** Generated pairs differ in a single decisive fact, so surface cues can't
  separate them.
- **Shortcut judges reported with every result:** longer/shorter answer, prompt overlap,
  TF-IDF, security-keyword count. A set only enters the pool once they are near 50%.
- **Honest measurement.** Two seeds per result, held-out failure types, and a decision rule
  committed before the test data exists.
- **Privacy.** The pool set and its generator inputs are never published (`data/private/`
  is git-ignored), and nothing uses hidden evaluation rows.

For a paid answer, the same idea is one step: buy the answer, check it against the public source
that settles it, then decide. Never act on an answer the check can't confirm.

This is Telegraph's own definition of a working application, "machine requests intelligence →
Telegraph routes to ranked supply → the paid request/receipt is visible → the machine consumes the
result → the workflow continues"
([`docs/H2.md`](https://github.com/telegraphprotocol/bounties/blob/main/docs/H2.md)), with one step
added before "consumes": **check**. Every paid answer our tools return carries:
- its escrow receipt;
- the node's `signal_hash`;
- a `verify_url` (`/engine/v1/signal/<hash>`), where anyone can see the request and answer as the
  network stored them.

## Getting started

Requirements: Python 3.10+, Node 22+ (it reads `NODE_USE_ENV_PROXY` behind a proxy), Go 1.25+ (the Stage 1 check and executor only), and about
1 GB of disk (600 MB more for the foundation graph used by the rehearsal).

**Offline checks** (no keys, no spending), the same steps CI runs:

```bash
bash scripts/ci_local.sh                    # every CI step: tests, data checks, site, signed evidence, connectors
node tools/evidence_manifest.mjs verify     # every signed result is unchanged
NODE_PATH=bench/node_modules node tools/anchor_evidence.mjs verify   # the Solana anchor matches the evidence
```

**Evaluators: data and adapter**

```bash
bash scripts/setup_kit.sh --tokenizer       # pinned official kit, foundation.json, node tokenizer
pip install -r third_party/telegraph-wasm-baseline/requirements.txt
bash scripts/check_data.sh                  # build, id checks, OSV label check, token budget, dedup, shortcut judges, kit gate
bash scripts/train.sh cpu-v3 --epochs 6 --lr 0.0002 --seed 7   # train with the kit, write a scored report
bash scripts/export.sh cpu-v3                                   # export the delta, run the node's Stage 1 check
python tools/build_release.py               # rebuild the dataset release (refuses on any overlap with the private pool)
```

**Apps: Verified Ask, the Mind and the tests**

```bash
echo '{"verdict":"Secure","vulnerability_count":0,"issues":[]}' | python -m verify --target pkg:npm/minimist@1.2.5
(cd mind/connector && npm install)
node mind/connector/guard.mjs --no-mind pkg:npm/minimist@1.2.5   # needs an Anjoman key; about $0.01 to $0.03 per package
python codeverify/score.py score && python resolve/run.py score  # Qwen and market scores from the saved answers
```

Behind a proxy, run Node with `NODE_USE_ENV_PROXY=1`. Setting up the Mind inside Minds (keys, the
HTTP tool, the skill's instructions) is in [`mind/README.md`](mind/README.md); the full pipeline,
including hosting and pool upload, is in [`docs/RUNBOOK.md`](docs/RUNBOOK.md).

## Repository layout

| Path | Contents |
|---|---|
| `integrations/` | Statseeker network intelligence (`netintel/`), Telegraph Guard MCP server (`telegraph_guard/`), NeMo Agent Toolkit workflow (`nemo_agent/`), Monad buyer client (`monad_pay/`), Virtuals ACP seller and buyer (`acp/`), RPC assurance (`rpc_assurance/`), staking assurance (`staking/`), predictive reliability and capacity (`netintel/`), predictive maintenance (`maintenance/`), visual inspection (`inspection/`), insurance claims (`claims/`), security operations triage (`soc/`), and one NVIDIA API client (`nim.py`) |
| `miner/`, `creative/` | The NVIDIA Nemotron miner's descriptor and README; the ByteDance creative QA |
| `mind/` | Dependency.Guard: setup guide, connectors (`connector/guard.mjs`, `connector/markets.mjs`), with/without-Telegraph tests, every run's evidence with receipts (`evidence/`) |
| `verify/` | Verified Ask: checks, public sources with an evidence cache, HTTP API, replay |
| `bench/` | Paid market benchmark: pre-registered rules, cases, runners (Anjoman and Solana x402), scorer, raw calls, on-chain reconciliation |
| `codeverify/`, `deploycheck/` | Qwen code test (frozen tasks, visible and hidden tests, checker) and the pre-deployment checker |
| `resolve/` | Prediction-market resolution: official-source resolvers, frozen market sets (written and Polymarket), rules, scorer |
| `data/`, `release/` | Training, validation and test pairs with metadata; the published dataset release |
| `tools/` | Data builders and checks, the site builder, the release builder, evidence signing and the Solana anchor |
| `eval/` | Scoring, shortcut judges, the frozen registration rule, every report (`reports/`) |
| `evidence/` | Signed manifest, signature, public key, Solana anchors |
| `scripts/` | Kit setup, data checks, training, export, rehearsal, `ci_local.sh` |
| `site/`, `site-src/` | The website (generated) and its sources; hosted Verified Ask function |
| `truth-sources/cve-cvss/` | `CVE_LOOKUP_CVSS` truth source |
| `tracks/`, `docs/` | One page per hackathon track; research, taxonomy, dataset spec, runbook, submission checklist and evidence |

## Status

**Part 1**, as of 5 Dec 2026. For Part 2, see [Part 2](#part-2) above, which is current to 31 Dec.

- **Apps & Agents:** Dependency.Guard is live in Minds and listed on Anjoman. Commercial use cases
  are done for 05, 07, 13, 16 to 20, 22, 23, 26, 27, 31, 33, 39 to 45, 47 and 49 (23), with 25 and 53
  covered by existing work and 14 and 57 partly covered.
- **Miners:** the NVIDIA Nemotron Security Reviewer is registered (6231), validated, scored each
  epoch, and bought independently. Its key was lost with an old container, so the owner
  re-registered it from their own wallet as 6350. 6350 failed its first validation, was fixed the same
  day, and passed on re-test (3 of 4). It is approved and active.
- **Evaluators:** 164 pool rows are eligible. The dataset is released (v1.0). The adapter scored
  77.5% on the independent test and is not registered, because it missed our own bar. After the
  network moved to MiniCheck, a MiniCheck adapter scored 60% and is not registered either. On the
  reference-aware MiniCheck foundation (8 Dec), a new adapter passed the kit gate and was
  registered by the owner as **1277**; the node's validation is pending.
- **Progress:** submitted on Mission 10 ([#198](https://github.com/telegraphprotocol/bounties/issues/198)),
  with follow-ups, and posted in the Discord #showcase and commercial use case threads.
- **Final submission:** through the form at anjoman.ai ([checklist](docs/SUBMISSION_CHECKLIST.md),
  [text](docs/SUBMISSION_TEXT.md)).

## Acknowledgements

- Telegraph's official adapter kit
  ([telegraph-wasm-baseline](https://github.com/telegraphprotocol/telegraph-wasm-baseline),
  MIT) and foundation model
  ([telegraph-foundation](https://github.com/telegraphprotocol/telegraph-foundation), from
  `answerdotai/ModernBERT-base`, Apache-2.0).
- Advisory data: the GitHub Advisory Database (CC BY 4.0) via [OSV](https://osv.dev), and
  NVD data (US government; not endorsed or certified by the NVD).
- Fexx ([@fexx301](https://github.com/fexx301)), for findings shared in the Evaluators
  community that shaped our held-out testing and severity-pair design, and for 20 independent,
  AI-assisted test pairs he checked by hand ([intake report](eval/reports/2026-11-18-test-intake-fexx.md)).
- Lino, for 20 independent, AI-assisted test pairs (drafted with Grok; he read and revised every
  pair by hand) that completed the 40-pair independent test set
  ([test result](eval/reports/2026-11-24-test-score.md)).
- defiplusacademy ([@defiplusacademy24-art](https://github.com/defiplusacademy24-art)), for 21
  AI-assisted test pairs, scored and reported separately as author-written pairs (not part of the
  independent test set) ([details](data/authoring/security_review/author_test/README.md)).
- Chrysolite494, for the guide to connecting a Mind to Anjoman
  ([SETUP.md](https://github.com/investor567768/telegraph-supplier-detective/blob/main/SETUP.md)).
- onchaindc, builder of [Nightshift](https://nightshift-telegraph.vercel.app/miners), a live
  explorer and terminal for the Telegraph network. He made the first independent paid purchase from
  our miner 6231, shared his receipts so we could verify it on the node, and gave permission to
  credit him ([verification](eval/reports/2026-11-29-miner-registration.md)).
- [Minds by Animoca Brands](https://hellominds.ai), where Dependency.Guard runs; package data
  from [deps.dev](https://deps.dev) and [rubygems.org](https://rubygems.org).

## Contributors

- **Rita** ([@Ritapossible](https://github.com/Ritapossible)): project lead

## Citation

```
@misc{adversarialeval2026,
  title  = {AdversarialEval: checking paid AI answers before anyone acts on them},
  author = {Rita (Ritapossible)},
  year   = {2026},
  url    = {https://github.com/Ritapossible/AdversarialEval}
}
```

## Licence

MIT ([`LICENSE`](LICENSE)) for our code, documentation and preference pairs. Third-party data
keeps its own licence and attribution; see [`NOTICE.md`](NOTICE.md).
