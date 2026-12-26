# Telegraph Cascade audit: AdversarialEval's contribution (26 Dec 2026)

Asked for by Ahmed (Discord, Cascade thread): audit at three levels (individual contributions,
integration, complete product) against the 13 requirements, fix what falls short, and share the
results with evidence and limitations. "Met" below means we tested it on the live site, not that
the feature exists.

- **Live app:** https://adversarialeval.vercel.app/cascade
- **Repository:** https://github.com/Ritapossible/AdversarialEval (MIT licence: derivative and
  commercial use allowed)
- **Builder docs for our Miners:** [docs/cascade/README.md](../../docs/cascade/README.md)

## Level 1: our Miners

Every service was run against its truth cases on the deployed URL (`python -m
providers.kit.selftest <slug> --url https://adversarialeval.vercel.app/p/<slug>`). Reports:
[2026-12-26-selftests/](2026-12-26-selftests/).

| Service (Miner id) | Intent | Live cases | p50 |
|---|---|---|---|
| company-register-check (6678) | CORPORATE_REGISTRY_LOOKUP_GENERAL | 17/17 | 808 ms |
| sanctions-list-screen (6677) | SANCTIONS_SCREENING_MATCH_GENERAL | 26/26 | 185 ms |
| sec-cyber-filings (6758) | REGULATORY_FILING_MONITOR_GENERAL | 8/8 | 479 ms |
| asx-announcements (7054) | REGULATORY_FILING_MONITOR_GENERAL | 2/2 | 1826 ms |
| asx-company-facts (7055) | FINANCIAL_DATA_GENERAL | 1/1 | 718 ms |
| asx-share-price (7043) | STOCK_PRICE_ASX_EQUITY | 3/3 | 579 ms |
| dns-tls-facts (6494) | DNS, EMAIL_SECURITY, SSL | 23/23 | 226 ms |
| cve-facts-nvd (6493) | VULNERABILITY_TRIAGE_GENERAL | 22/22 | 552 ms |
| cve-cvss-nvd (7128) | CVE_LOOKUP_CVSS | 3/3 | 134 ms |
| ci-check-verifier (6499) | CODE_PATCH_VERIFY_GENERAL | 18/18 | 738 ms |
| crypto-spot-usd (7129) | CRYPTO_PRICE_USD | 2/2 | 506 ms |
| fx-now-usd (7130) | FX_NOW_EUR / SEK / CAD | 3/3 | 411 ms |
| infra-footprint (not registrable: no intent yet) | proposed INFRASTRUCTURE_FOOTPRINT | 10/10 | 519 ms |

**Total: 138/138.**

Every answer carries `verified`, `evidence` (source URL and fetch time) and `limitations`. An
unknown input is answered as unknown rather than guessed: an unlisted ASX code, an unknown coin, a
CVE with no v3 score, or a dissolved company with no register record.

**Found and fixed while auditing:**
- **DNS refused valid questions.** `/dns` refused a request with no record type, and the DS, DNSKEY,
  HTTPS, SVCB and ANY types (epoch 282: rank 11, score 0). It now answers them (commit dce0f8b).
- **Six Miners skipped the live check.** The six newest Miners had no live truth cases, and two
  intents had no schema snapshot, so the gate never checked them. Both were added.

## Level 2: integration (live run, Woolworths incident, seen from Coles)

**Run:** headless Chromium on the deployed site, after the fixes (e4043dd). Inputs: Woolworths
Group, woolworths.com.au, coles.com.au as "your domain".

**What the run produced:**
- **47 linked organisations, 3 links deep.**
- **80 confirmed findings**, plus 1 needing attention and 1 unknown.
- **9 shared providers reach Coles.**
- **60 questions asked.** 24 were answered through Telegraph for $0.24 in test USDC, each with its
  Miner, rank and receipt.

**Whose intelligence it used:**
- **Routed by ranking.** Telegraph picked the Miner for company register, sanctions, regulatory
  filings and email security. These are usually other builders' Miners, never pinned to ours.
- **Named Miners, through Telegraph.** Footing (Miner 7039, ace): supplier and customer links,
  each with its source quote. Sensei disruption cost (7040). NIGHTSHIFT CVSS (6227, at its
  builder's request).
- **Called directly**, as the cards say: Countersign port and what-if (Anthony) and Chrysolite's
  storm link, at its builder's request.

**Defects found and fixed:**

| Defect | Cause | Fix | Verified |
|---|---|---|---|
| Company register skipped for the affected organisation | The Country box showed "Australia" only as a placeholder | It now holds the value, and an empty box means Australia | Register asked through Telegraph in the next run |
| Sanctions question returned 502 | A 10 s rank check plus a 25 s upstream wait exceeded Vercel's 30 s limit | Function limit 60 s | 0 × 502 in the next runs |
| Investigation stopped at 24 questions and 4 links | A fixed budget | 60 questions and 5 links; every organisation Footing finds is asked the register question | 60 asked |
| Re-running an investigation was throttled | The rate limit was checked before the free 15-minute cache | Cached answers are served first (new test) | Unit test |
| Map empty on first deploy | Map code sat outside the page script | Moved inside | 8 placed, 13 abroad |

## Level 3: the product against the 13 requirements

| # | Requirement | Status | What the live app does | What is missing |
|---|---|---|---|---|
| 4.1 | Interactive intelligence map | **Partly met (new today)** | A map of Australia opens the results. Each organisation sits at its **registered office** from GLEIF (dot: city from postcode; ring: state only). It also lists organisations outside Australia and counts those not yet placed. Lines follow the links found. Clicking selects the organisation, and the map follows replay. It stays beside the panels and is never blurred. | Affected regions and infrastructure are not drawn: we have no sourced data for where an incident's impact falls. |
| 4.2 | Multi-order consequences | **Partly met** | Footing's supplier and customer links are followed up to 5 links, each with its source quote. | Most consequences are not quantified on the graph. Quantities come from partner cards (Sensei cost, Countersign what-if). |
| 4.3 | Shared infrastructure | **Met** | `infra-footprint` finds the providers two domains share (Woolworths and Coles: 9). The rule "a shared provider is a shared dependency, not evidence of a shared incident" is on the page and in every answer. | |
| 4.4 | Best, baseline and worst case | **Partly met** | The what-if card (Countersign) and the cost card (Sensei 7040) take 24 h, 7 d or 30 d. | Not wired to the map. No best or worst toggle of our own. |
| 4.5 | Follow the Money | **Partly met** | ASX share price (7043), announcements (7054) and company facts (7055). Sensei disruption cost. Sanctions on counterparties. | No displaced-demand or beneficiary model. We do not present one firm's loss as another's gain. |
| 4.6 | Continuous autonomous intelligence | **Partly met** | Each finding generates follow-up questions automatically (register, sanctions, links) within the budget, with no prompting. | No background loop between visits. |
| 4.7 | Visible questions, verification, provenance | **Met** | Every question is listed with the Miner that answered, its rank, the receipt, the signal hash, timing, evidence links, and a confirmed, modelled or unknown status. A JSON download keeps all of it. | No probabilities are shown, by design: we have none that were evaluated. |
| 4.8 | Live, Detonate, Replay | **Partly met** | Live investigation. Replay of how the cascade grew, now also on the map. The what-if card for a simulated disruption, labelled as a simulation. | Replay is the order of discovery, not point-in-time history. |
| 4.9 | Evaluation and historical accuracy | **Not met by the app** | Our Miners are scored by the network every epoch, and we built an evaluator (2065, queued) and pool material. | No prediction log or Brier scores in the app. |
| 4.10 | My Footprint | **Met for infrastructure** | Give your domain and the graph draws the path from the incident to you through shared providers. | No supply-chain path to "you" unless Footing links to you. |
| 4.11 | Humans and agents | **Partly met** | Every capability is a public HTTPS Miner, and the registered ones are reachable through Telegraph and the Telegraph MCP. JSON export of each run. | No webhooks. No Cascade-level API of its own. |
| 12 | Complete lifecycle | **Partly met** | Name an incident, and it is investigated through Telegraph, expanded, verified, drawn and exported. | Incident discovery is manual, with no automatic re-check later. |
| 13 | Powered by Telegraph | **Met** | Questions with a registered intent go `POST /engine/ask` routed by ranking. Footing is asked by name through Telegraph. If Telegraph refuses, the app asks the Miner directly and says so on the card. | |

## Known limitations

- **Burst throttling.** During a burst of 40 or more new questions, a few get the per-minute limit
  (6 in the last run). Those are asked from the Miner directly and labelled; none is lost.
- **Partial locations.** 29 of 47 organisations had no registered office in their answers. Either
  the question budget ran out, or Telegraph's register Miner returned no address.
- **Register answers can name another country's entity.** For example, "Google Cloud" asked in
  Australia was answered with a French entity. The map shows the country that answer gave, and
  says so.
- **Partner coverage.** Footing knows links for a limited set of organisations: many lookups return
  0 new organisations.
