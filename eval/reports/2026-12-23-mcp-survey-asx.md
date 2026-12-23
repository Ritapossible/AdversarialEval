# Official Telegraph MCP survey before building the ASX Miners (23 Dec 2026)

**Config.** `@telegraphprotocol/telegraph-protocol-mcp` 2.4.4 over stdio, client
[`tools/mcp/survey.mjs`](../../tools/mcp/survey.mjs). Free tools only: `telegraph_intent`,
`telegraph_ranking` and `telegraph_find_miners` for each intent. Nothing was billed. 9 calls,
0 errors, 07:37:00 to 07:37:05 UTC, node epoch 255. Raw output:
[`raw/2026-12-23-mcp-survey-asx.json`](raw/2026-12-23-mcp-survey-asx.json).

## What the MCP showed, and what we built from it

| Intent | MCP: kind, fields | MCP: Miners, top ranked | Design decision |
|---|---|---|---|
| `REGULATORY_FILING_MONITOR_GENERAL` | judgment; params `entity`, `period`; answer `entity`, `filing_count`, `filings`, `urls`. The description names "exchange disclosures" | 36 Miners; #1 filing-watch 0.9996 (SEC EDGAR and Federal Register). None of the 20 listed covers the ASX | **asx-announcements**: the same four fields, counted from the ASX's own announcement list, so ASX companies (which file nothing on EDGAR) get a real count instead of an abstention |
| `FINANCIAL_DATA_GENERAL` | judgment; param `asset`; answer `asset`, `market_cap_usd`, `volume_24h_usd`, `metrics`, `as_of` | 27 Miners; #1 finwire-financial-data 0.5, then macro and crypto sources. None of the 20 listed covers ASX companies | **asx-company-facts**: market cap and traded value converted to **USD** (the intent's unit) at the ECB reference rate, stated in the answer; the other figures in `metrics` |
| `STOCK_PRICE_ASX_EQUITY` (ours) | deterministic; param `ticker`; answer `price_aud` | 0 Miners; "Not ranked yet" | Our Miner 7043 is queued for its entry check |

The two new Miners are the ones the survey showed missing: both intents are already graded on the
network, so they do not wait for a new intent's truth sources the way `STOCK_PRICE_ASX_EQUITY` does.

## Checks against the ASX's own pages (23 Dec, live)

- BHP, 2026: 62 announcements, 9 marked price-sensitive (the ASX list shows 62 rows, 9 with the
  price-sensitive mark). Commonwealth Bank, 2026: 13 price-sensitive.
- BHP market cap 292.59 billion AUD, last price 57.81 AUD (ASX quote); at the ECB rate of
  2026-12-22 (1 AUD = 0.6495 USD) that is 190.05 billion USD.
- Not listed (Tesla, Apple, bitcoin): no count and null figures, verified false.

Offline tests: [`tests/test_asxminers.py`](../../tests/test_asxminers.py) (13 tests, in CI).
