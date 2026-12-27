# Telegraph Cascade: reusable Miners from AdversarialEval

These Miners answer parts of the Cascade question set with public or authorised data only. Each is
a plain HTTPS endpoint (POST JSON, no key) and, where a node intent exists, a registered Telegraph
Miner that the network validates and ranks. Every answer carries `verified`, `evidence` (source URL
and fetch time) and `limitations`. When a source cannot settle a question the scored field is `null`
and `verified` is `false`: nothing is guessed, and nothing is mock data.

**Audit (26 Dec):** [eval/reports/2026-12-26-cascade-audit.md](../../eval/reports/2026-12-26-cascade-audit.md): live checks of every Miner, a live run, and status against the 13 requirements.

**The app:** https://adversarialeval.vercel.app/cascade turns these Miners into an investigation. Give it an organisation that had an incident, and optionally your own domain. It draws an exposure graph in four bands: suppliers and customers (Footing), shared infrastructure providers, ownership (GLEIF Level 2) and checks (sanctions, regulatory filings, DMARC). It asks each organisation it finds the same questions, up to 4 links out, and with your domain it draws the path from the incident to you. Every node is marked confirmed, modelled or unknown, and selecting a node shows its source. Questions with a Telegraph intent are [asked through Telegraph](#how-the-app-asks-through-telegraph). Other builders' Miners are credited below. The CVE tab gives a CVE's severity and exploitation, and Replay and a JSON download of every answer, the graph and every receipt are included.

Base URL: `https://adversarialeval.vercel.app/p/<slug>/<endpoint>`. Source: `providers/services/`.

| Cascade need | Miner (slug) | Endpoint | Telegraph intent | Node status (24 Dec) |
|---|---|---|---|---|
| What infrastructure do affected organisations share? My Footprint | `infra-footprint` | `/footprint`, `/shared` | proposed: INFRASTRUCTURE_FOOTPRINT, INFRASTRUCTURE_SHARED_PROVIDERS | live, not registrable until an intent exists ([doc](infra-footprint.md), [proposed intents with examples](proposed-intents.md)) |
| What happened and what is confirmed (SEC disclosures, 8-K Item 1.05) | `sec-cyber-filings` | `/filings` | REGULATORY_FILING_MONITOR_GENERAL | 6758 active, approved 3/3, rank 15 ([doc](sec-cyber-filings.md)) |
| Follow the Money: is a counterparty sanctioned? | `sanctions-list-screen` | `/screen` | SANCTIONS_SCREENING_MATCH_GENERAL | 6677 active, approved 5/5, rank 16 |
| Which vulnerability, how severe, exploited? | `cve-facts-nvd` | `/triage` | VULNERABILITY_TRIAGE_GENERAL | 6493 active, rank 10 |
| Who is the legal entity behind a name? | `company-register-check` | `/company`, `/ownership` | CORPORATE_REGISTRY_LOOKUP_GENERAL | 6678 active, rank 6; `/ownership` (GLEIF Level 2) served, not registered |
| Is a domain's mail and TLS posture weak? | `dns-tls-facts` | `/dns`, `/email`, `/tls` | DNS_RECORD_LOOKUP_GENERAL, EMAIL_SECURITY_GENERAL, SSL_VERIFICATION_CERT | 6494 active, DNS rank 1, SSL rank 8; email fix for `_dmarc.` names deployed 23 Dec |
| Did a patch's CI pass? | `ci-check-verifier` | `/patch` | CODE_PATCH_VERIFY_GENERAL | 6499 active |

Node status is read from `https://devnode.telegraphprotocol.com/api/miners` (ranks) and
`/api/miners/<id>/validation`.

## The Accuracy log: whether the claims turn out to be confirmed

`tools/cascade_resolve.py` keeps `site/data/cascade/resolutions.json`: yes/no propositions about
watched incidents — seeded from the canon incidents, and one spawned automatically for every incident
the watcher discovers — re-asked through Telegraph on `EVENT_OUTCOME_RESOLUTION_GENERAL` while they
are open, on a schedule (.github/workflows/cascade-resolve.yml), routed by ranking, one paid question
per proposition per run. Every check records the Miner, its rank, the payment receipt and the evidence.
A proposition is confirmed or refuted only when the answer's quote is verified verbatim in its source;
a bare yes from any Miner is recorded but changes nothing. The Accuracy tab on the site reads the same
file. The key is the `ANJOMAN_API_KEY` GitHub secret; without it nothing is asked and nothing is spent.

## How the app asks: through Telegraph

In the app, a question with a registered intent is not sent to our endpoints above. It goes to
Telegraph, and Telegraph's ranking picks the Miner, which is usually another builder's.

**The path:**

```
browser -> POST /api/telegraph {intent, params}
        -> POST https://backend.telegraphprotocol.com/engine/ask
           {intent, params, maxBudgetUsd: 0.01, idempotencyKey}
```

**Which questions go through Telegraph:**
- company register: `CORPORATE_REGISTRY_LOOKUP_GENERAL`
- sanctions: `SANCTIONS_SCREENING_MATCH_GENERAL`
- regulatory filings: `REGULATORY_FILING_MONITOR_GENERAL`
- DMARC: `EMAIL_SECURITY_GENERAL`
- CVE triage: `VULNERABILITY_TRIAGE_GENERAL`

Each card shows the Miner that answered, its rank, the payment receipt and the signal hash. The JSON
download keeps every receipt.

**The function's rules** ([`site/api/telegraph.py`](../../site/api/telegraph.py)):
- **Checked first.** Params are checked against the intent's published request fields.
- **Billed once.** One Miner is billed per question ($0.01 cap), and a retry is never paid twice.
- **Never our own Miners.**
  - It never names one of our Miners.
  - If one of ours ranks first on the intent, it asks our endpoint directly instead, unpaid.
- **Limits.**
  - The same question within 15 minutes reuses the first answer.
  - There are per-visitor and daily limits.
- **Fallback.** If Telegraph can't take payment, the run continues against the endpoints in the table
  above and each card says so.

**Asked directly.** Questions that no intent covers yet (supplier links from Footing, shared providers,
ownership) are asked directly and labelled that way.

Live run with receipts:
[`eval/reports/2026-12-24-cascade-telegraph-routing.md`](../../eval/reports/2026-12-24-cascade-telegraph-routing.md).

## Real responses (trimmed, read 2026-12-22)

**Shared providers of two Australian retailers.**

```bash
curl -s https://adversarialeval.vercel.app/p/infra-footprint/shared \
  -H 'content-type: application/json' -d '{"domains":["woolworths.com.au","coles.com.au"]}'
```

`shared_count: 9`. Shared: Akamai Edge DNS (dns-hosting), plus domain-verification tokens for
Adobe, Apple, Atlassian, DocuSign, Google, Microsoft 365 and Miro (saas-verified). The answer says:
"A shared provider is a shared dependency, not evidence of a shared incident."

**Confirmed cyber-incident disclosures of a company.**

```bash
curl -s https://adversarialeval.vercel.app/p/sec-cyber-filings/filings \
  -H 'content-type: application/json' -d '{"entity":"Clorox cybersecurity incident","period":"2023"}'
```

```json
{
 "entity": "Clorox cybersecurity incident",
 "filing_count": 3,
 "filings": [
  "8-K filed 2023-11-16, items 5.07,8.01,9.01 (cyber-incident wording in the text; not an Item 1.05 report)",
  "8-K filed 2023-09-18, items 8.01 (cyber-incident wording in the text; not an Item 1.05 report)",
  "8-K filed 2023-08-14, items 8.01,9.01 (cyber-incident wording in the text; not an Item 1.05 report)"
 ],
 "verified": true
}
```

**Sanctions screen of a counterparty.**

```bash
curl -s https://adversarialeval.vercel.app/p/sanctions-list-screen/screen \
  -H 'content-type: application/json' -d '{"name":"Rosneft"}'
```

`matched: true`; first match `OPEN JOINT-STOCK COMPANY ROSNEFT OIL COMPANY (OFAC SDN; entity;
UKRAINE-EO13662, RUSSIA-EO14024; id 17022; via alias)`, also on the OFAC non-SDN, Canada and UK
lists; six lists read. Send `"detail": true` for evidence, reasons and look-alike names. A clear
answer carries `possible_match_review: true` when a listed name scored just under the match rule, and
`stale_lists` when a list was answered from an older copy; treat either as "a person should look".

## How to reuse them

- **Directly:** the URLs above, from any backend. Each endpoint also answers `GET` with query
  parameters, and `GET /p/<slug>` returns a health and description document.
- **Through Telegraph:** ask the network for the intent (for example SANCTIONS_SCREENING_MATCH_GENERAL)
  and the node routes to ranked Miners, ours among them, with scoring and payment handled by the network.
- **Your own deployment:** each Miner is one file in `providers/services/` on a shared kit
  (`providers/kit/`). `python3 -m providers.kit.selftest <slug> --url <your base>` runs its public
  truth cases against any deployment.

## Two cards from another builder's Miner: `osuwon-footing`

Contributed by ace ([ace-coderr](https://github.com/ace-coderr)) in
[pull request #1](https://github.com/Ritapossible/AdversarialEval/pull/1). Thank you!

[Footing](https://github.com/ace-coderr/osuwon/tree/main/miners/osuwon-footing) is not one of the Miners
above. It is Miner 7039 for DNS_RECORD_LOOKUP_GENERAL, active and routable on the node since 24 December
2026. At ace's request the page asks it by name through Telegraph: `/api/telegraph` with
`{"call": "footing", "params": {...}}` sends `POST backend.telegraphprotocol.com/engine/ask/7039` with
`{"method": "GET", "endpoint": "/footing", "payload": {"organisation": "<name>", "depth": "2"}}` (or
`{"incident": "yotpo-2026-12"}`), $0.01 a question, and the card shows the receipt. Only those two
shapes are accepted. If Telegraph cannot answer, the page calls
`https://osuwon-footing.ace-won.workers.dev/footing` directly (GET, no key, 10 second timeout) and the
card says so.

| Card | Tab | Call |
|---|---|---|
| Who relies on it, and who sells to it? | Affected organisation | `?organisation=<name>&depth=2` |
| Which add-ons did shops use before a breach? (a past incident) | My Footprint, own button | `?incident=yotpo-2026-12` |

A card says `verified` only when Footing knew the name or incident and returned recorded links or
confirmed shops. An unknown name reads "not settled by the source"; a timeout or error reads
"no answer" and leaves the other cards alone.

### Real response (trimmed, read 2026-12-23)

```bash
curl -s 'https://osuwon-footing.ace-won.workers.dev/footing?organisation=Woolworths&depth=2'
```

`recognised: true`, `name: Woolworths Group`. Relies on it: Endeavour Group (technology systems and
other key services; annual report dated 2026-08-24). Sells to it: RELEX Solutions, Pine Labs, KNAPP,
Inghams. Every `effect` is `unknown`. `?organisation=Clorox` answers `recognised: false`: "\"Clorox\"
is not in the dataset, so nothing can be said about who depends on it."

`?incident=yotpo-2026-12` returns a saved run over what was published before 10 December 2026: 2 of 2
confirmed shops on the blind list were found, which is too few to judge (102 of its 150 shops had a
page to read, and Yotpo was seen at 6). On a separate trial list, not blind and not in the score, 12
of 21 confirmed shops were found and 9 were missed.

### Limits

- The list holds 36 links between 38 organisations, read on 22 December 2026 (31 current, 4 unclear,
  1 historical). A missing link does not mean there is no dependency.
- A link is not proof of harm: a dependency is possible exposure, not evidence of an attack, outage
  or loss.
- The past incident covers one supplier and one run. It is not a lookup of the visitor's domain. A
  shop that loads the supplier without naming it in the page is missed, and a widget on a page does
  not show the shop was breached.
- The browser sends the organisation name typed in the form straight to Footing's host, not through
  this site's `/p/` Miners.

## Two cards from the NIGHTSHIFT node: `onchaindc`

Contributed by dc ([onchaindc](https://github.com/onchaindc)). [NIGHTSHIFT](https://github.com/onchaindc/NIGHTSHIFT)
is not one of the Miners above. The page calls it directly (GET, no key) at
`https://nightshift-telegraph.vercel.app/api/miner/`. Its miner endpoints answer keyless and read live;
on 23 December 2026 they needed one CORS allowance (`Access-Control-Allow-Origin` on `/api/miner/*`,
NIGHTSHIFT commit `73fb3b1`) so a browser on this site could read the answers it was already serving —
that deploy landed before these cards shipped.

| Card | Tab | Call |
|---|---|---|
| What does the world see for your domain? (hostname, records, source, read time) | My Footprint, own button | `/api/miner/fingerprint?query=<domain>` |
| npm exposure for one package version (OSV, EPSS, KEV) | My Footprint, own button | `/api/miner/cve?query=<package>@<version>` |

Each card loads only from its own button and shows the typed value's answer with the node's own source
and read time. A card says `verified` only when the node answered completely: for the fingerprint, both
the apex and the `www.` sibling confirmed all three reads (DNS, TLS, geo) with no deadline cut; for the
npm scan, a completed package scan with no advisory left unread. An honest refusal from the node (for
example a bare package name — a version is required, because a wrong-version scan would fabricate an
answer) is shown as the node worded it, "not settled by the source". A timeout or a down node reads
"no answer" and leaves the other cards alone.

### Privacy note

The domain or package name typed into these two forms is sent straight to
`nightshift-telegraph.vercel.app` — the NIGHTSHIFT node — to be answered, and to nowhere else. Nothing
else about the visitor is sent, and no payment or sign-in is involved. The note is printed on the page
next to the cards and repeated in each card's limits.

### Real responses (trimmed, read 2026-12-23)

```sh
curl -s 'https://nightshift-telegraph.vercel.app/api/miner/fingerprint?query=woolworths.com.au'
```

`available: true`, two results (apex and `www.`). Apex: A 23.49.176.74, 5 MX (Google), NS a1–a10.akam.net,
24 TXT records; TLS valid via DigiCert, 32 days left; the geo read answers from Washington, United States,
AS16625 Akamai with `geo_basis: "cdn_edge"` — the card labels that read "edge": the location is the CDN
edge's, not the origin server's.

```sh
curl -s 'https://nightshift-telegraph.vercel.app/api/miner/cve?query=lodash@4.17.15'
```

`verdict: package_scan`: 5 known vulnerabilities (5 direct, 0 transitive) across 2 resolved dependencies.
Highest: CVE-2026-4800, CVSS 8.1 (HIGH), fixed in 4.18.0. 0 of 5 CVEs CISA KEV-listed; 5 of 5
EPSS-scored. Per-vulnerability labels on the card follow the node's own order: `exposed` (KEV-listed,
exploited in the wild) > `confirmed` (EPSS-scored) > `unknown` (the enrichment read failed; never
inferred).

### Limits

- The fingerprint reads public DNS, the live certificate on port 443 and the geolocation of the
  answering IP. It does not scan ports, read page content or test for vulnerabilities.
- Most large sites answer from a CDN edge, so the geo read shows the edge's location, labelled "edge",
  not the origin server's.
- `www.<domain>` is read beside the apex; a variant that does not resolve is not an outage, and the card
  still shows the read that worked.
- The npm scan resolves the dependency chain two levels deep from deps.dev (capped at 40 nodes) and
  reads up to 12 advisories under an 8-second deadline. When the deadline cuts reads short the node
  answers `partial: true` and the card says so plainly, listing what was left unread instead of guessing.
- "exposed" means CISA KEV lists the CVE as exploited in the wild; "confirmed" means FIRST EPSS scored
  it; "unknown" means the read failed. EPSS is a probability estimate of exploitation activity, not a
  measurement of your exposure.
- The node's CVE miner is `cve` on its fleet roster (`/api/fleet-status`, intent CVE_LOOKUP_CVSS), registered on
  Telegraph as Miner 6227 (`nightshift-cve`). The npm card calls its endpoint directly for the scan. The top 3 CVEs the scan finds (by CVSS) are then looked up through Telegraph on Miner 6227, at its builder's request: `POST backend.telegraphprotocol.com/engine/ask/6227` with `{"query": "What is the CVSS v3 base score of CVE-…?", "intent": "CVE_LOOKUP_CVSS"}` (the named-Miner route takes the question as `query`, refuses `question`, `maxBudgetUsd` and `idempotencyKey`), $0.01 each, receipt shown per CVE. No automatic retry, since a retry on this route could pay twice.

Contributed by dc ([onchaindc](https://github.com/onchaindc)) in
[pull request #5](https://github.com/Ritapossible/AdversarialEval/pull/5). Thank you!

## Australian port conditions: `countersign-maritime` (Miner 6596)

Another builder's Miner (Anthony's Countersign), active for LIVE_PORT_CONGESTION_GENERAL and called
directly from the browser for now. Under My Footprint, pick one of 9 Australian ports (Melbourne,
Sydney / Port Botany, Brisbane, Fremantle, Adelaide, Port Hedland, Newcastle, Gladstone, Darwin).

```sh
curl -s 'https://countersign.ink/api/miners/countersign-maritime/port?port=AUMEL'
```

What the card shows, and how it reads the answer:

- Congestion level and wait hours. Outside the Baltic the Miner estimates both from live sea state
  and wind (Open-Meteo), as its own caveat says, so the card marks them **estimate**.
- Ships waiting at anchor: counted only for Baltic ports. The card reads the Miner's
  `vessels_waiting_measured` and `wait_hours_basis` flags, which Anthony added on 23 Dec after we
  asked (Australian ports now return `vessels_waiting: null`), and shows "not measured" there.
- Terminals, the SOCI Act critical-infrastructure flag and the industries the Miner lists as
  exposed, labelled as the Miner's own list.

## Australian power price shock: `aemo-exposure` (Chrysolite)

Another builder's API ([docs](https://github.com/investor567768/telegraph-provider/blob/main/docs/cascade-grid.md)),
called directly from the browser. It is not a registered Telegraph Miner yet. Under My Footprint, pick
a grid region (NSW, Victoria, Queensland, South Australia, Tasmania).

```sh
curl -s 'https://telegraph-provider.vercel.app/api/aemo-exposure?node_or_zone=VIC1&interval_start=latest'
```

How the card reads the answer:

- **Two labelled blocks.** "Published by AEMO" holds the average, peak and normal price. "Estimated"
  holds the cost change for the state and its largest sectors, worked out from those prices and yearly
  electricity use. The two are never mixed in one line.
- `verified` is true only when every five-minute price in the window was found (`coverage_pct` 100).
- It is a price shock, not anyone's bill, and a price spike is not a blackout. The card says it does not
  check whether power was cut.
- WA and NT are not offered: they are outside AEMO's National Electricity Market.

Contributed by Chrysolite494 ([investor567768](https://github.com/investor567768)) in
[pull request #4](https://github.com/Ritapossible/AdversarialEval/pull/4). Thank you!

## Storms, bushfires and the power network: `chrysolite-storm-fire-grid` (Miner 7066)

Another builder's Miner ([docs](https://github.com/investor567768/telegraph-provider/blob/main/docs/cascade-grid.md)),
STORM_ALERT_GENERAL, called directly from the browser. Registered on 23 December 2026; its first entry check
did not pass (2 of 5 graded answers, 23 Dec); after a fix it was **approved on 24 Dec 2026 at 16:43 UTC**
(3 of 5 graded, routable). The card keeps calling it directly, as its builder asked, because the direct
answer carries the power-line and fire detail. Under My Footprint, type a town, or a New South Wales
power station, and pick 24 hours, 3 days or 7 days.

```sh
curl -s 'https://telegraph-provider.vercel.app/api/storm-grid?location=Gilgandra%20NSW&window_hours=24'
```

How the card reads the answer:

- **Separate labelled blocks.** The forecast, the Rural Fire Service's list and the network map are
  different kinds of fact. The storm score is the Miner's own 0 to 1 scale; fires do not change it.
- `verified` is true only when every source for that place was read and the gust is a forecast, not an
  estimate. A source that was not read shows as unknown, never as "none".
- Distances run from the fire's mapped edge when the feed has one, otherwise from one map marker, and
  the card says so. Close does not mean damaged, and the card does not check whether power was cut.
- Fires and the power network cover New South Wales and the ACT only. Storm risk works for any place.
- The place typed is sent to `telegraph-provider.vercel.app`.

Contributed by Chrysolite494 ([investor567768](https://github.com/investor567768)).

## What if an organisation is disrupted: Countersign propagation (Anthony)

Anthony's `countersign-supply-chain` API combines ace's Footing (#7039), his port Miner (#6596),
his GLEIF registry Miner (#6515) and his own scenario model. It is not a registered Telegraph Miner,
so the card names it as an API and calls it directly. Under My Footprint, pick one of 5 organisations
and a window (24h, 7d, 30d).

```sh
curl -s -X POST https://countersign.ink/api/miners/countersign-supply-chain/propagate \
  -H 'content-type: application/json' -d '{"shipment":"Woolworths Group","duration":"7d","mode":"live"}'
```

How the card reads the answer:

- **A what-if, not an alert.** `risk_level` and `delay_probability` come from Countersign's scenario
  model: what would follow *if* the organisation were disrupted. On 23 Dec it gave National Australia
  Bank 95% and Woolworths 82% with no incident at either, so the card leads with "nothing here says
  it is disrupted now" and marks the answer **scenario**.
- **Footing's links stay ace's.** Confirmed public links are shown with their source and date and
  `effect: unknown`, as Footing gives them, apart from the model.
- **Second-hop links are split out.** The API labels links one step further (Telstra → Australia Post
  when asking about NAB) the same as direct links. The card lists them separately, as "via Australia
  Post".
- The model's assumptions, "wrong if" conditions and unknowns are shown with it.

## What suppliers owe when a disruption lasts: `sensei-disruption-cost` (Miner 7040)

Another builder's Miner ([DEFI SENSEI](https://github.com/defisensei-maxxing/telegraph-contract-triggers)),
registered for CONTRACT_OBLIGATION_AUDIT_GENERAL. Since 24 December 2026 the page asks it **by name through
Telegraph**, at its builder's request: the proxy sends `{"method":"POST","endpoint":"/disruption-cost",
"payload":…}` to `POST /engine/ask/7040` ($0.01, receipt on the card). The Miner is active and routable; its
validation ended inconclusive. The proxy holds the three example contracts itself and refuses any
contract text from the page. If Telegraph cannot answer, the card falls back to the Miner's own address
(POST, no key, 10 second timeout) and says so. Under My Footprint, one button asks about 24 hours, 7 days
and 30 days.

First call through Telegraph (24 Dec 2026, epoch 267): AUD 34,000 owed at 24 hours, 58,000 at 7 days,
80,000 at 30 days across the three suppliers; receipt
`0xd6ccdc1471e3ca8297dad98fa2d6ecdf8dd676da1d14e445aa486be04a3ab669`.

Direct call, for reference:

```sh
curl -s https://34-153-169-35.sslip.io/disruption-cost -H 'content-type: application/json' \
  -d '{"contracts":[{"id":"carrier","supplier":"Example freight carrier","terms":"Delay damages of AUD 2,000 per day of delay, capped at AUD 30,000."}],"lasts_hours":[24,168,720]}'
```

`providers[0].by_length` gives AUD 2,000 at 24 hours, AUD 14,000 at 7 days and AUD 30,000 at 30 days, with
`cap_reached: true` on the last.

What the card shows, and how it reads the answer:

- **Example contracts only.** The Miner's host logs request text, so the card always sends the same three
  invented contracts and has no box for a visitor's own terms. The answer is marked **example contracts**.
- The amount owed at each length, from `providers[].by_length`, whether a cap was reached and whether the
  customer can terminate. An `amount_owed` of `null` reads "cannot be worked out", never 0.
- Exclusions the Miner assumed not to apply, its assumptions and its working, line by line.
- It covers what the contract says is owed. It does not estimate lost sales or any other loss.

Contributed by Go Hard Sensei ([defisensei-maxxing](https://github.com/defisensei-maxxing)) in
[pull request #3](https://github.com/Ritapossible/AdversarialEval/pull/3). Thank you!

## Verify a claim: `fourcast-sports-intelligence` (Miner 6309)

Another builder's Miner (quincybob's Fourcast), registered for EVENT_OUTCOME_RESOLUTION_GENERAL. Its
validation read as queued on 23 December 2026, so the page calls it directly (GET, no key, 30 second
timeout). Tab 4 sends the claim the visitor types, phrased as a yes/no question.

```sh
curl -s -G https://miner.sportwarren.com/event-outcome \
  --data-urlencode 'event=Was the 2024 CrowdStrike outage caused by a ransomware attack?'
```

That example returns `outcome: "unresolved"` with no sources. The MOVEit example ("more than 2,000
organizations") returns `outcome: "yes"` with a `quote_verified` sentence from Wikipedia stating over 2,700.

How the card reads the answer:

- **Confirmed** only when the Miner returns `yes` with a quote; the quote is shown word for word.
- **Not confirmed** for anything else. That is not proof the claim is false.
- The source is Wikipedia. A verified quote proves the article says it, not that it is true.
- The typed claim is sent to `miner.sportwarren.com`. The card checks only that claim, not the other
  cards on the page.

Contributed by quincybob ([thisyearnofear](https://github.com/thisyearnofear)) in
[pull request #6](https://github.com/Ritapossible/AdversarialEval/pull/6). Thank you!

## Watching, follow the money, scenarios and a look-back date (added 27 Dec)

- **Watching between visits.** `tools/cascade_watch.py` runs every 6 hours
  (`.github/workflows/cascade-watch.yml`). It reads the ASX's list of every company's
  announcements for cyber-incident words, then follows each incident: the company's later
  updates and its share move against the ASX 200. It publishes what changed to
  `site/data/cascade/` (`watch.json`, `feed.json`, and the Atom feed `feed.xml`) and POSTs the
  changes to each URL in the `CASCADE_WEBHOOKS` secret. Each POST is signed with HMAC-SHA256 in
  `X-Cascade-Signature`. The page shows the watched incidents and what changed since your last
  visit; one click investigates an incident with its date. Agents can use the
  [Cascade MCP server](../../tools/mcp/README.md#cascade-mcp).
- **Follow the money.** `asx-share-price` has an unregistered `/reaction` endpoint. It returns a
  company's ASX listing, its market value and its share move N trading days after a date, set
  against the S&P/ASX 200. The data comes from the ASX's own directory and Yahoo's daily closes.
  The app asks it about every organisation found. It lists the listed ones with their move and
  sums the market value in reach. The schema is in
  `providers/schemas/proposed/ASX_SHARE_REACTION.json`.
- **Scenarios.** A disruption of 24 hours (best case), 7 days (baseline) or 30 days (worst case)
  reaches first-order links, links up to second order, or every order found. This is a stated
  assumption. Confirmed links never change; only which of them count as reached changes.
- **Known by.** A slider shows only the links whose source document was published by a date,
  with the incident date marked. Undated links are hidden at past dates.

## Limits that apply to every Miner here

- Public or authorised sources only; each source and its terms are named in the Miner's YAML and doc.
  ASX data is used only by our separate ASX Miners (`asx-share-price`, `asx-announcements`,
  `asx-company-facts`), read from the ASX's public delayed pages with the Telegraph team's go-ahead
  (Discord, 22 Dec 2026). Cascade's cards do not call them yet.
- A shared provider, a shared vulnerability or a filing is evidence of exposure or disclosure, never
  of causation. Cascade's "do not infer causation" rule is stated in the answers themselves.
- Answers reflect the source at fetch time (`evidence[].fetched_at`); lists and filings change.
