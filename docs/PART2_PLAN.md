# Season II Part 2 plan

Window: **17 Dec 2026 00:00 UTC to 1 Jan 2027 23:59 UTC**. Our own freeze: **1 Jan 20:00 UTC**.
Rules: anjoman.ai/dashboard/hackathon/season-2/part-2/rules (read 18 Dec).

## What the judges count

| Track | Prizes | Counted unit | Gate |
|---|---|---|---|
| Miners / Providers | 6 x $250 | distinct working Miner services, each Miner-Intent pair tested | 70/100, quality 24/35 |
| Evaluator Adapters | 3 x $250 | distinct evaluation capabilities (new coverage or verified improvement) | 70/100, validity 28/40 |
| Evaluation Pool Material | 3 x $200 | distinct accepted items with valid references | 70/100, validity 28/40 |
| Smart Contract Security | 1 x $150 | strongest verified finding, reported privately | severity, impact, repro |

- One award per track per team: our ceiling is **$850**.
- Only new Part 2 work counts. 6350, 1277 and the Part 1 material are not counted again.
- **Telegraph MCP usage is required in all three main tracks**: a real mission request with the
  client, version, network and delivery or accounting evidence. Our own MCP does not count.
- Wrappers that are almost the same, extra wallets and renamed files count once.

## What the node told us (18 Dec, /api/wasm and /api/miners)

1. Hosting kills more evaluators than quality does. Examples: PORT_SCAN_AUDIT 4/4 and
   PACKAGE_STATUS rejected on unreachable runnables (530), and our 1277 on a 404. **An
   always-on host comes first.**
2. Skip THREAT_IP_REPUTATION adapters: the foundation already scores 24/24 there, and an
   adapter must beat it by 2 pairs.
3. CVE_LOOKUP needs a `hybrid` module, not `judgment`, so it is a different build.
4. The weak champions are in our field: URL_SCAN 0.59, VULNERABILITY_TRIAGE 0.67,
   CODE_PATCH_VERIFY 0.69, SECURITY_REVIEW 0.71.
5. Pending registrations can wait more than 13 hours for an epoch, so **register everything by
   24 Dec**.

## Principle

Every service answers from an authoritative public source, and every answer carries its own
evidence: source URL, fetch time and a check anyone can repeat. When it cannot verify, it says
so instead of guessing. This is the problem we measured in Part 1: ranked miners answering
confidently and wrongly.

## Architecture: one provider kit, many services

`providers/` holds the shared parts. Each Miner is a thin module on top of them.

- `kit/`
  - request parsing (tolerant: plain text, purl, JSON fields)
  - source clients with timeouts, retries and caching
  - one response envelope (verdict, fields, `evidence[]`, `verified`, `limitations`)
- `selftest/`
  - runs each service against public pool pairs and our own truth cases
  - writes a report per service
  - **gate: no registration below its bar**, the lesson from 6350's first rejection
- `yaml/`: generates the registration YAML and its sha256 from one source of truth
- `health/`: uptime and latency probe for the reliability criterion

Hosting:
- Fast lookups run as Vercel functions on the existing project.
- Evaluator runnables need an always-on machine: an Oracle Cloud always-free ARM machine, with
  a Hugging Face Space as backup.

## Miner roster

Revised 18 Dec, after reading each intent's live schema (`providers/schemas/`). The schemas are
narrower than the intent names suggest. VULNERABILITY_TRIAGE asks for one number, the NVD v3.1
score. EMAIL_SECURITY asks whether a DNS lookup succeeded. So one source family often serves
several intents. The judges count distinct services and test each Miner-Intent pair, so we build
one Miner per source family with all the intents it can honestly serve. We do not split one
Miner into several registrations, because duplicate registrations do not count.

AE = this repo. VS = a second repo for non-security sources, built on the same kit.

| # | Miner (slug) | Intents | Source (licence) | Mission | Repo | Status |
|---|---|---|---|---|---|---|
| M1 | `cve-facts-nvd` | CVE_LOOKUP_CVSS, VULNERABILITY_TRIAGE_GENERAL | NVD via CIRCL mirror, CISA KEV, FIRST EPSS | 10 | AE | 6493 rejected 12-18 (CVSS 0/1); NVD-source fix, 22/22; resubmit |
| M2 | DNS and TLS facts | DNS_RECORD_LOOKUP_GENERAL, EMAIL_SECURITY_GENERAL, SSL_VERIFICATION_CERT | 2 DoH resolvers, live TLS handshake | 10, 07 | AE | 6494 registered 12-18 |
| M3 | CI check verifier | CODE_PATCH_VERIFY_GENERAL | GitHub checks API | 10 | AE | built, 10/10 |
| M4 | abuse.ch threat facts | URL_SAFE_GENERAL, URL_SCAN_VERDICT, MALWARE_DETECTION_HASH, THREAT_INTELLIGENCE_INDICATOR | URLhaus, MalwareBazaar, ThreatFox (CC0) | 10, 07 | AE | needs the Auth-Key |
| M5 | Sanctions screening | SANCTIONS_SCREENING_MATCH | OFAC SDN, UN list | 02 | VS | wave 3 |
| M6 | Legal entity lookup | CORPORATE_REGISTRY_LOOKUP | GLEIF LEI (CC0) | 16, 03 | VS | wave 3 |
| M7 | Filings monitor | REGULATORY_FILING_MONITOR | SEC EDGAR | 04, 03 | VS | wave 3 |
| M8 | Scholarly search | ACADEMIC_SEARCH | OpenAlex (CC0), Crossref | 18, 17 | VS | wave 3 |
| M9 | Weather and air | WEATHER_FORECAST_VERIFY, STORM_ALERT, AIR_QUALITY_INDEX | Open-Meteo, US NWS | 06 | VS | wave 3 |

Each wave 3 schema is read before its build.

## Evaluators

| # | Adapter | Target | Note |
|---|---|---|---|
| E1 | SECURITY_REVIEW v2 | beat 0.714 by the margin | more training data; the always-on host |
| E2 | VULNERABILITY_TRIAGE | beat 0.667 | check the module class first |
| E3 | CODE_PATCH_VERIFY (stretch) | beat 0.692 | same factory |

Build one adapter factory (train, export, host, self-check, register) and use it for all three.

## Evaluation material

Fresh batches from the OSV-checked generator, with new packages only. Run `tools/dedup.py`
against every Part 1 split.

| Batch | Intent |
|---|---|
| P2-1 | VULNERABILITY_TRIAGE |
| P2-2 | SECURITY_REVIEW |
| P2-3 | CODE_PATCH_VERIFY |
| P2-4 (VS) | SANCTIONS_SCREENING_MATCH (deterministic references from OFAC) |

## Smart Contract Security

This is time-boxed to about 2 days. Scope: `contracts/evm/**` at a1c5af2 and the Sepolia
Diamond 0x72a7…a08b.

- Tools: Slither, Foundry fuzz and invariant tests, and a manual review of the facets we have
  used (registerMiner, registerWasm, bonds).
- Report only privately through the GitHub advisory. Never move live funds.

## Timeline

| Dates | Work |
|---|---|
| 18-19 Dec | Provider kit, official MCP and its evidence, M1-M3 |
| 20-21 Dec | M4-M6, self-tests, **register wave 1** |
| 22-23 Dec | Wave 2 (needs the abuse.ch key), material P2-1, E1 training and always-on host |
| 24-27 Dec | VS repo, M10-M16, register wave 3, E1 registered |
| 28-30 Dec | E2, material P2-2/P2-3, contract audit, fixes from node validation |
| 31 Dec-1 Jan | Demo video (2-5 min), contribution inventory, submit; **freeze 1 Jan 20:00 UTC** |

## Owner actions

1. `/claim` on the mission issues for 10, 07, 14 now, and on 02, 06, 16 and 18 when wave 3 starts.
2. Anjoman API key plus escrow of at least $5, for the MCP evidence and ranked routing.
3. A free abuse.ch Auth-Key, for wave 2.
4. An Oracle Cloud account, or a Hugging Face account, for the evaluator host.
5. Sign every registration with your own wallet. Keys never leave it.
6. Create the VS repo when wave 3 starts.

## Risks

| Risk | Guard |
|---|---|
| Runnable offline when the node checks | Always-on host, health probe, register early |
| Miner fails node validation | Self-test gate before registration; fix and re-test like 6350 |
| Foundation changes | Re-export from the factory; watch /api/wasm |
| Source licence | Confirmed per source, written in the YAML and README |
| Hidden rows or private material | Hard rules 1-2: never used; `data/private/` stays ignored |
| Deadline | Freeze 4 hours early; no commits after 1 Jan 23:59 UTC |
