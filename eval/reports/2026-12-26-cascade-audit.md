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
| 4.1 | Interactive intelligence map | **Partly met** | A map of Australia opens the results. Each organisation sits at its **registered office** from GLEIF (dot: city from postcode; ring: state only). Organisations whose register question did not fit in the Telegraph budget are now looked up directly for the map, and labelled so: 14 of 47 placed in the Woolworths re-run (was 8). Organisations outside Australia are listed by country. Scenario reach, the Known-by date and share falls (red ring) are drawn on it. | Affected regions and infrastructure are not drawn: we have no sourced data for where an incident's impact falls. 23 of 47 still have no registered office in GLEIF. |
| 4.2 | Multi-order consequences | **Met** | Footing's supplier and customer links are followed up to 5 links, each with its source quote. Each run now counts organisations by order (Woolworths: 8 first order, 21 second, 18 third) and sums the market value of listed companies in reach (A$88.9 bn across 3 industries at 7 days). | Quantities are counts, market value and share moves, not losses: no source gives a loss per link. |
| 4.3 | Shared infrastructure | **Met** | `infra-footprint` finds the providers two domains share (Woolworths and Coles: 9). The rule "a shared provider is a shared dependency, not evidence of a shared incident" is on the page and in every answer. | |
| 4.4 | Best, baseline and worst case | **Met** | A 24 hours / 7 days / 30 days toggle on the map sets which orders of link count as reached (first order, up to second, every order), and the reach, the market value in reach and the map follow it. The what-if (Countersign) and cost (Sensei) cards take the same durations. | The reach rule is a stated assumption, not a fitted model. |
| 4.5 | Follow the Money | **Met** | Every organisation found is checked against the ASX directory (new `/reaction` endpoint): listing, industry, market value, and the share move 10 trading days from the incident against the S&P/ASX 200. Woolworths (MyDeal, 14 Oct 2022): -4.11 points against the index; Medibank: -20.93. Plus Sensei disruption cost and sanctions on counterparties. | No displaced-demand or beneficiary model, by design: a fall at one firm is never shown as a gain at another. |
| 4.6 | Continuous autonomous intelligence | **Met** | Each finding generates follow-up questions automatically. Between visits, a scheduled job (every 6 hours, GitHub Actions) reads every company's ASX announcements for cyber-incident words, follows each incident's updates and share move, and publishes what changed. Its first run found a real new disclosure on its own: Praemium (PPS), security incident for Powerwrap, 24 Dec. | It watches ASX disclosures only; unlisted organisations are found only when someone names them. |
| 4.7 | Visible questions, verification, provenance | **Met** | Every question is listed with the Miner that answered, its rank, the receipt, the signal hash, timing, evidence links, and a confirmed, modelled or unknown status. A JSON download keeps all of it. | No probabilities are shown, by design: we have none that were evaluated. |
| 4.8 | Live, Detonate, Replay | **Met** | Live investigation. Replay of how the cascade grew, on the graph and the map. A Known-by slider shows only the links whose source document was published by a date, with the incident date marked (point-in-time). The what-if card simulates a disruption, labelled as a simulation. | Undated links are hidden at past dates. |
| 4.9 | Evaluation and historical accuracy | **Not met by the app** | Our Miners are scored by the network every epoch, and we built an evaluator (2065, queued) and pool material. | No prediction log or Brier scores in the app. |
| 4.10 | My Footprint | **Met for infrastructure** | Give your domain and the graph draws the path from the incident to you through shared providers. | No supply-chain path to "you" unless Footing links to you. |
| 4.11 | Humans and agents | **Met** | Every capability is a public HTTPS Miner; the registered ones are reachable through Telegraph and the Telegraph MCP. The watcher publishes JSON (`/data/cascade/watch.json`, `feed.json`), Atom (`feed.xml`) and HMAC-signed webhooks. A Cascade MCP server (`tools/mcp/cascade-mcp.mjs`) gives agents the watch list, the changes, share reactions and register lookups. JSON export of each run. | Webhook subscribers are added as a repository secret, not self-service. |
| 12 | Complete lifecycle | **Met** | Discovery is automatic (ASX disclosures), then a one-click investigation through Telegraph with the incident date, expansion, verification, map and money, export, and a re-check every 6 hours that reports what changed since your last visit. | |
| 13 | Powered by Telegraph | **Met** | Questions with a registered intent go `POST /engine/ask` routed by ranking. Footing is asked by name through Telegraph. If Telegraph refuses, the app asks the Miner directly and says so on the card. | |

## Update, 27 Dec: the partly met requirements

Fixed and verified live (commits 88c3f20, a3149d4, b95706b, d15ebc7):

| Requirement | Before | After | Evidence |
|---|---|---|---|
| 4.2 Multi-order | Partly | Met | Order counts and market value in reach on every run |
| 4.4 Scenarios | Partly | Met | 24h / 7d / 30d toggle drives the map and reach (Woolworths: 8, 29 and 47 of 47 reached) |
| 4.5 Follow the Money | Partly | Met | `/reaction`: Medibank -20.93 and Woolworths -4.11 points against the ASX 200 over 10 trading days |
| 4.6 Continuous | Partly | Met | `cascade-watch` run 52021140504 succeeded on GitHub; the first local run found Praemium's 24 Dec disclosure on its own |
| 4.8 Replay | Partly | Met | Known-by slider: point-in-time view by source document date |
| 4.11 Agents | Partly | Met | JSON and Atom feed, signed webhooks, Cascade MCP server (4 tools, tested over stdio) |
| 12 Lifecycle | Partly | Met | Discover, investigate in one click, re-check and report changes |
| 4.1 Map | Partly | Partly | 14 of 47 placed (was 8); impact regions still need sourced data |
| 4.9 Accuracy | Not met | Not met | No prediction log in the app |

**Now: 11 met, 1 partly met (4.1), 1 not met (4.9).**

Defects found while testing, and fixed:
- "Medibank" from Footing was drawn as a second organisation beside "Medibank Private Limited".
  Short names are now merged with the origin.
- `/reaction` read "VersaCold Holdings LLC" as Lendlease (ASX: LLC), and "National Emergency
  Management Agency" as a company called "Agency". A code or listed word inside a longer name is
  no longer a listing (tests added).

Woolworths re-run after the fixes: 47 organisations, 3 links deep, 60 Telegraph-budget questions
(24 answered through Telegraph for $0.24), 0 rate-limit errors, 0 page errors.

## Known limitations

- **Burst throttling.** During a burst of 40 or more new questions, a few get the per-minute limit
  (6 in the first run, 0 in the 27 Dec re-run). Those are asked from the Miner directly and labelled; none is lost.
- **Partial locations.** 29 of 47 organisations had no registered office in their answers. Either
  the question budget ran out, or Telegraph's register Miner returned no address.
- **Register answers can name another country's entity.** For example, "Google Cloud" asked in
  Australia was answered with a French entity. The map shows the country that answer gave, and
  says so.
- **Partner coverage.** Footing knows links for a limited set of organisations: many lookups return
  0 new organisations.
