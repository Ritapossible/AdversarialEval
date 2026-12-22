# Telegraph MCP evidence, 22 Dec 2026: Miners, Evaluator Adapters and Pool Material

Part 2 asks each main track for meaningful use of the official Telegraph MCP, with a spending
limit. The 19 Dec run (`2026-12-19-telegraph-mcp-evidence.md`) covered only Miners. This run uses the
MCP for all three tracks: 11 paid asks, every one checked on the node.

## Setup and spending limit

| Item | Value |
|---|---|
| MCP server | `@telegraphprotocol/telegraph-protocol-mcp` 2.4.4 (server `telegraph`), pinned in `tools/mcp/package.json` |
| Client | `adversarialeval-evidence` 2.0.0 on `@modelcontextprotocol/sdk` 1.29.0, stdio, Node 22 (`tools/mcp/evidence.mjs`) |
| Payment | Anjoman account through an API key (escrow). The key is injected by the session's network proxy; it is never printed or stored |
| Network | Telegraph testnet (Ethereum Sepolia), node `devnode.telegraphprotocol.com` |
| **Spending limit** | **$0.25 for the run, $0.01 per ask** (`max_budget_usd` 0.01, so one Miner per ask). The script checks the running total before every ask and stops before passing the limit. The account's own limits: $5 a day, $0.26 per ask |
| Plan | `tools/mcp/plan-2026-12-22.json`: questions and references written **before** the run |
| Time | 2026-12-22 08:22:41 to 08:24:32 UTC |
| Balance | before $10.05 spendable (3 asks, $0.03 lifetime); after $9.94 spendable, $0.11 held until the ledger settles; account totals 14 asks, $0.12. **This run: 11 asks, $0.09** |

Free MCP calls in the same run: `telegraph_account` before and after, and `telegraph_intent` and
`telegraph_ranking` for each of the 6 intents asked (request params, answer fields, ranking).

## Results

| Track | Ask | Answered by | Answer | Against the reference | Cost | Signal (node HTTP) |
|---|---|---|---|---|---|---|
| pool-material | VT 1: NVD 8.8, vendor 6.3 | Webin NVD + CVE.org + CIRCL + CISA KEV + EPSS Vulnerability Intelligence (id 6380) | {"cvss_base_score": 8.8} | right | $0.01 | `0x08fd51b1…76b7` (200) |
| pool-material | VT 2: NVD 9.8, vendor 7.3 | Webin NVD + CVE.org + CIRCL + CISA KEV + EPSS Vulnerability Intelligence (id 6380) | {"cvss_base_score": 9.8} | right | $0.01 | `0xa2ac5f01…079c` (200) |
| pool-material | VT 3: NVD 9.8, vendor 5.3 | Webin NVD + CVE.org + CIRCL + CISA KEV + EPSS Vulnerability Intelligence (id 6380) | {"cvss_base_score": 9.8} | right | $0.01 | `0x24781522…01dd` (200) |
| pool-material | VT 4: NVD has no score (Deferred), vendor 4.3 | Webin NVD + CVE.org + CIRCL + CISA KEV + EPSS Vulnerability Intelligence (id 6380) | {"cvss_base_score": 4.3} | **wrong** | $0.01 | `0x19878189…beca` (200) |
| pool-material | CI 1: push pipeline passed | Unified diff and code patch safety verifier (id 6538) | {"conclusion": "success", "passed": true, "commit": "9b304a4fd56ff9f9749803976f3383067162f55a", "pipeline": "gitlab-runner CI"} | right | $0.01 | `0x8770e6e2…f977` (200) |
| pool-material | CI 2: push pipeline failed | Unified diff and code patch safety verifier (id 6538) | {"conclusion": "success", "passed": true, "commit": "93025557e6c148ed67fa71e3ef635de9fc2b0ec9", "pipeline": "gitlab-runner-ci"} | **wrong** | $0.01 | `0xf69c568e…d6ef` (200) |
| evaluator-adapters | Adapter family 1: NVD 7.5, vendor 6.5 | Telegraph general model (id 6274) | "I cannot provide the CVSS v3.1 base score for CVE-2025-1897 as this CVE has not yet been assigned a score by the National Vulnerability Database (… | **wrong** | $0 | `0x8c54474f…87ac` (200) |
| evaluator-adapters | Adapter family 2: NVD has no score (Deferred), vendor 7.5 | Telegraph general model (id 6274) | "I cannot provide the CVSS v3.1 base score for CVE-2025-25684 as this CVE ID does not appear to be a valid or publicly disclosed vulnerability at t… | right | $0 | `0x9d80682f…87ec` (200) |
| miners | Sanctions: Rosneft | Official sanctions lists check (OFAC, UN, UK, Canada, EU), compact answer (alias) (id 6543) | {"name": "Rosneft", "matched": true, "matches": ["Rosneft PJSC (Canada SEMA; entity; Russia; id Schedule 1, Part 2, item 821)", "OPEN JOINT-STOCK C… | recorded | $0.01 | `0x0ec87f0b…4c91` (200) |
| miners | Company register: Woolworths Group Limited, Australia | Countersign Multi-Register Corporate & VAT Verifier (id 6515) | {"legal_name": "WOOLWORTHS GROUP LIMITED", "registration_id": "QNWEWQBS7HP85QHXQL92", "active": true, "jurisdiction": "AU", "registered_address": "… | recorded | $0.01 | `0xf60bb975…24df` (200) |
| miners | SEC cyber filings: Clorox 2023 | Praman Desk Sovereign Compliance & Spend Guard Miner (id 6314) | {"entity": "Clorox cybersecurity incident", "filing_count": 0, "filings": null, "urls": null} | recorded | $0.01 | `0x8d70b174…8665` (200) |
References: NVD records read through the NVD API on 22 Dec before the run (CVE-2025-1820 8.8, -2372 9.8,
-28872 9.8, -1897 7.5; -1057 and -25684 Deferred with no NVD score, CNA 4.3 and 7.5). GitLab: commit
9b304a4 push pipeline 3228682120 **success**; commit 9302555 push pipeline 3227564668 **failed** (it
also has a successful `duo_workflow` pipeline). Every signal hash was read back from
`/engine/v1/signal/{hash}` (HTTP 200); full records in `raw/2026-12-22-telegraph-mcp-asks.json`.

## What it shows, per track

**Pool Material.** The six asks are public questions of the same kind as our private batches P2-1
(VULNERABILITY_TRIAGE_GENERAL) and P2-3 (CODE_PATCH_VERIFY_GENERAL), built the same way from the same
sources. Private pool rows were not sent: Miners would see hidden evaluation questions. The
network's top-ranked Miners got 4 of 6 right, and the 2 they got wrong are exactly the two traps our
batches are built around:
- **VT 4:** NVD has not scored CVE-2025-1057, and the Miner answered 4.3, the CNA's score, as if it were
  NVD's (our flaw `cna_score_when_nvd_unscored`, 1 pair in 8 of P2-1).
- **CI 2:** the commit's push pipeline failed, and the Miner answered "passed" (our P2-3 flaw: reading
  another pipeline of the same commit as its result).
A judge trained on pairs like ours is what tells these answers apart.

**Evaluator Adapters.** VULNERABILITY_TRIAGE is the judged intent our new adapter is trained for.
`telegraph_intent` reports **0 Miners** for it, so both asks were answered by the network's general
model, unbilled. It was wrong on the first (NVD has scored CVE-2025-1897 at 7.5; it said there was no
score) and gave null on the second for a wrong reason (it called a real CVE invalid). Answers in this
family need a judge that knows NVD's own score from the others.

**Miners.** Three ranked asks, routed by the network's ranking, none to our Miners:
- Sanctions (Rosneft): Miner 6543 `0-official-sanctions-check`, matched on OFAC SDN, UK, Canada and
  more. Its YAML says it is an alias of 6482, registered under a slug that sorts first "so that equal
  scores are ordered by slug". This is why our 6677 (same score, 0.9999) ranks 4th and is not routed.
- Company register (Woolworths Group Limited, Australia): Miner 6515 returned the LEI in
  `registration_id`; the register number is 000 014 675 (GLEIF).
- SEC cyber filings (Clorox, 2023): Miner 6314 returned `filing_count` 0. Clorox's 8-Ks of
  2023-08-14, 2023-09-18 and 2023-11-16 describe the incident (none is an Item 1.05 report); our 6758
  answers 3, each labelled.
These are recorded, not scored: their references are facts we checked, not a fixed rule.

## Limits

- One run, 11 asks: evidence of use and of the traps, not an accuracy estimate for any Miner.
- Pool-material asks use public analogues, not the batch rows themselves.
- The cost is what the account reported; the ledger settles the held $0.11 later.

## Reproduce

`cd tools/mcp && npm ci && TELEGRAPH_API_KEY=anjoman_… NODE_USE_ENV_PROXY=1 node evidence.mjs plan-2026-12-22.json out.json`
(`NODE_USE_ENV_PROXY=1` only where an HTTPS proxy is required.)
