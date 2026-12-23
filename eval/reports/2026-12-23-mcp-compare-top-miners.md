# Top Miners compared with ours, through the official Telegraph MCP (23 Dec 2026)

**Why.** Two of our approved Miners scored 0 at epoch 255 to 256: `cve-facts-nvd` (6493, rank 15 of
VULNERABILITY_TRIAGE_GENERAL) and `sec-cyber-filings` (6758, rank 28 of
REGULATORY_FILING_MONITOR_GENERAL). The node publishes the score, not the judgement behind it, so we
asked each intent's top-ranked Miner the question we had asked ours and compared the answers.

**Config.** `@telegraphprotocol/telegraph-protocol-mcp` 2.4.4, tool `telegraph_ask_miner`, client
[`tools/mcp/compare.mjs`](../../tools/mcp/compare.mjs). 2 asks, $0.01 each ($0.02 total, limit
$0.02), epoch 256, receipts in the raw output:
[`raw/2026-12-23-mcp-compare-top-miners.json`](raw/2026-12-23-mcp-compare-top-miners.json).

| Intent | Question | Top Miner's answer | Ours |
|---|---|---|---|
| VULNERABILITY_TRIAGE_GENERAL | CVSS v3.1 base score of CVE-2025-1820 as NVD scored it | `praman-compliance-miner` (rank 1, 0.9999): **6.3**, the vendor (CNA) score | **8.8**, NVD's primary score, which the intent's field asks for ("the NVD primary score") |
| REGULATORY_FILING_MONITOR_GENERAL | Tesla's SEC filings in the last 12 months | `filing-watch` (rank 1, 0.9996): 69, with counts by form, 41 excluding insider forms, the newest company filings in plain words, plus Federal Register mentions | 69, in one bare sentence; the listed titles began with insider Form 4 filings |

**What we changed.**

- `sec-cyber-filings`: the answer now gives the counts by form, the count excluding insider
  ownership forms (3, 4, 5, 144), and the three newest company filings with plain names ("8-K:
  Current report (other events), filed 2026-12-07"). Titles list the company's own filings first.
  The count and the YAML are unchanged, so no re-registration was needed. Test added to
  `tests/test_filings.py`.
- `cve-facts-nvd`: nothing. Our answer is the correct one. The top-ranked Miner answers the CNA
  score where the intent asks for NVD's, the same trap our P2-1 pool batch is built on
  ([pool report](2026-12-20-pool-material-p2.md)).
