# Official Telegraph MCP from Claude Code (31 Dec 2026)

Telegraph asked for MCP evidence from an app on the Integrations page rather than a script. Claude Code
is one of the clients in Telegraph's MCP guide (`using/mcp-server.md`, "Claude Code"), so this run uses
it with the official server, configured as the guide says.

| | |
|---|---|
| Client | Claude Code 2.1.358, headless (`claude -p`), run on 31 Dec 2026 ~17:20 UTC |
| Server | `@telegraphprotocol/telegraph-protocol-mcp@2.4.5` (npx), the official package; `telegraph: connected` |
| Config | [`2026-12-31-telegraph-mcp-claude-code.mcp.json`](2026-12-31-telegraph-mcp-claude-code.mcp.json), key redacted |
| Network | Telegraph testnet node `devnode.telegraphprotocol.com`, asks through `backend.telegraphprotocol.com`, paid from the Anjoman account balance |
| Spending limit | `TELEGRAPH_MAX_BUDGET_USDC=50000` ($0.05 per ask) and the server's $5 daily limit, both confirmed by `telegraph_account` before any ask |
| Full transcript | [`2026-12-31-telegraph-mcp-claude-code.transcript.json`](2026-12-31-telegraph-mcp-claude-code.transcript.json) (every tool call and its full result) |

## Requests and results

**1. `telegraph_ask`, intent `VULNERABILITY_TRIAGE_GENERAL`** (the intent our evaluator adapter judges):
"What is NVD's CVSS 3.1 base score for CVE-2024-3094, and is it in the CISA KEV catalog?"
- Answered by **AsuraMesh Codewire Vulnerability Triage Verifier (4470)**, another builder's Miner: CVSS
  base 10.0 (Critical), CISA KEV false, EPSS 90.9%, priority P1.
- Cost $0.01. Receipt `0x1821910c22a775743c937b3714a7770976c3b70663487b50c63576ba28bf0fe0`, signal
  `0xccb01fc6597da67581264f8dfbaae6b9bb5392e6b831aba93942b3d3f041d3d9`.
- Check against public sources: correct (NVD 10.0; CVE-2024-3094 is not in KEV). The answer says "CVSS
  v3" and does not say the score is NVD's own, which is exactly the ambiguity our r5 adapter and our
  pool pairs are built to judge.

**2. `telegraph_ask`, intent `SANCTIONS_SCREENING_MATCH_GENERAL`**: "Is Rosneft on a sanctions list?"
- The node routed it to **our own Miner 6677** (sanctions-list-screen), although it ranked 26th of 46
  in epoch 319. Cost $0.01, receipt `0x4dd7d63200299a08e60f3548835006c74d24be99c4e1bef8978898b9a5bae38b`.
- **Disclosure:** we don't buy calls to our own Miners. This $0.01 went to our own fee address. It is
  recorded here only for transparency and is **not** used as evidence of quality, traffic or demand.

**3. `telegraph_account`** after the asks: $0.02 spent today of the $5 daily limit; per-ask budget
$0.05; account totals 849 asks, $8.46.

Total paid for asks: **$0.02**.
