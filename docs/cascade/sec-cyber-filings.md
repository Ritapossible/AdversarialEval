# sec-cyber-filings: SEC filings and cyber-incident disclosures (for Telegraph Cascade)

**What it does.** Counts and lists a company's SEC filings in a period. With a cyber word in the
entity it counts only cyber-incident disclosures, which answers Cascade's "what happened and what
is confirmed" for companies that file with the SEC (US-listed companies and foreign issuers such as
Atlassian, James Hardie or BHP filings on 6-K).

**Telegraph intent:** REGULATORY_FILING_MONITOR_GENERAL (`entity`, `period` -> `filing_count`
scored, `filings`, `urls`). **Direct URL:** `POST https://adversarialeval.vercel.app/p/sec-cyber-filings/filings`.

| Entity example | What is counted |
|---|---|
| `Apple Inc. 10-K`, `TSLA`, `0000731766` | the company's filings in the period (a form word narrows it; amendments included) |
| `UnitedHealth Group cybersecurity incident` | 8-K Item 1.05 reports, plus 8-K event filings (items 8.01, 7.01) and 6-K reports that use cyber-incident wording, each labelled |
| `material cybersecurity incidents` | Item 1.05 reports across all SEC filers |
| `drug recalls` | Federal Register documents mentioning it (said in the answer) |
| `Woolworths Group Ltd` | nothing: not an SEC filer, `verified: false`, `filing_count: null` |

Periods: `last 12 months`, `past 30 days`, `2024`, `Q1 2025`, `2023-2024`, `since 2024-06-01`,
`between 2024-01-01 and 2024-03-31`, `year to date`. A period it cannot read falls back to the last 12
months and says so.

**How it is checked.** Company filings and their 8-K item numbers come from EDGAR's submissions API.
Wording matches come from EDGAR full-text search, asked one form at a time (EDGAR ignores comma lists
of forms) with short OR groups (long ones fail), and are counted only in event filings, never with
earnings (Item 2.02), because earnings releases repeat the same words in their disclaimers.

**Limits.** SEC filers and the Federal Register only (no ASX, ASIC). Disclosures are not incidents:
one incident can produce several filings. Wording matches can describe a past, minor or third-party
incident and are labelled so. The 10-K Item 1C (cyber risk management) is never counted.

**Live example** (`{"entity": "Clorox data breach", "period": "2023"}`): 3 filings, the 8-K Item 8.01
reports of 2023-08-14 and 2023-09-18 ("unauthorized activity on some of its IT systems") and
2023-11-16.

**Live self-test, 2026-12-21:**

```
PASS unh-cyber-2024                 3184 ms  
PASS msft-cyber-2024                1076 ms  
PASS clorox-item-801-2023            978 ms  
PASS apple-10k-2024                  318 ms  
PASS tesla-ticker-quarter            335 ms  
PASS woolworths-not-sec              394 ms  
PASS concern-federal-register        668 ms  
PASS no-entity                       144 ms  
8/8 passed, p50 668 ms, max 3184 ms (https://adversarialeval.vercel.app/p/sec-cyber-filings)
```

Registration YAML: https://raw.githubusercontent.com/Ritapossible/AdversarialEval/71ba12f4066de0737399ddb718be2293ff2c5ef2/miner/sec-cyber-filings.yaml (registered on chain as Miner 6758)
(sha256 0x95e0a1fe64b831da6039ef5c241fe60213a3d70b667555db2baaa79edce760f5, public-constant).
