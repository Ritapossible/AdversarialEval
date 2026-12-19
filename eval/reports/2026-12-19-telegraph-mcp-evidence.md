# Telegraph MCP evidence, 19 Dec 2026

Part 2 asks every main track for a real request through the official Telegraph MCP. This is that
request, with the client, version, network and payment records.

## Setup

| Item | Value |
|---|---|
| MCP server | `@telegraphprotocol/telegraph-protocol-mcp` 2.4.3 (server name `telegraph`), from npm |
| Transport | stdio, started by the client |
| MCP client | `adversarialeval-evidence` 1.0.0 on `@modelcontextprotocol/sdk` (Node 22) |
| Payment | Anjoman account through an API key (escrow). The key was injected by the session's network proxy and never written to disk or this repo |
| Network | Telegraph testnet, Ethereum Sepolia; node `devnode.telegraphprotocol.com` |
| Balance before | $5.14 spendable |

## Asks

| # | Tool | Intent | Routed to | Answer | Cost | Signal on the node |
|---|---|---|---|---|---|---|
| 1 | `telegraph_ask` (ranked) | CVE_LOOKUP_CVSS, CVE-2017-0144 | patchsignal-cve (220) | 8.8 HIGH, matches NVD | $0.01 | `0x89c34c7e…5d71` |
| 2 | `telegraph_ask` (ranked) | DNS_RECORD_LOOKUP_GENERAL, gmail.com MX | **dns-tls-facts (6494), ours** | 5 MX records, 2 of 2 resolvers agree | $0.01 | `0xe74af275…a087` |
| 3 | `telegraph_ask_miner` | SSL_VERIFICATION_CERT, github.com | dns-tls-facts (6494), ours | valid, Sectigo, expires 27 Jan 2027 | $0.01 | `0xcf210530…4a87` |

Receipt hashes: `0x73cc6326…4813`, `0x2a6b2cfd…e87f`, `0x675a25cf…0bdd`.

Ask 2 is the useful one: we named only the intent, and the network's ranking chose our Miner.
Ask 3 names our own Miner, so it is a related-party call and shown only as a delivery check.

An earlier run of ask 1 at 15:53:51 UTC was paid ($0.01, status ok) but the client stopped waiting
after its 60 second default, so its answer was not recorded. The rerun used a 300 second wait.

Balance after: $5.10 spendable, $0.04 not yet charged, 3 asks plus the earlier one.

## Raw output

- `raw/2026-12-19-telegraph-mcp-asks.json`: every MCP call and its full result, with timestamps.
- `raw/2026-12-19-telegraph-mcp-signals.json`: the node's record of each signal from
  `/engine/v1/signal/{hash}` (intent, miner slug, registration id, time).
