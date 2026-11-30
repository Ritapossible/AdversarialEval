# Rule: NVIDIA NeMo Agent Toolkit agents with and without checked Telegraph intelligence (frozen 2026-11-30, before any measured run)

The question for NVIDIA use case 23: does an NVIDIA NeMo Agent Toolkit (NAT) agent complete real
business tasks better when it can buy Telegraph intelligence that is checked against the source
that settles it? And what does each correct task cost?

## Setup

- **Toolkit:** NAT 1.9.0 (`nvidia-nat[langchain]`, `nvidia-nat-mcp`).
- **Workflow:**
  [`integrations/nemo_agent/telegraph_guard.yml`](../integrations/nemo_agent/telegraph_guard.yml).
  - A `tool_calling_agent`, temperature 0, at most 8 iterations.
  - Our Telegraph Guard MCP server is an `mcp_client` function group, with a $0.05 cap per task (a
    fresh server per task).
- **Tools the agent can use:**
  - `check_package`: OSV and the registry;
  - `cve_severity`: NVD;
  - `eth_balance`: an Ethereum node, `eth_getBalance` at the same block;
  - `review_code` and `telegraph_budget`.

  Each tool buys one answer from Telegraph's ranked route through Anjoman and returns a checked
  decision, or FLAG.
- **Arms**, with the same model and nearly the same system prompt:
  - **A, no tools:** [`baseline.yml`](../integrations/nemo_agent/baseline.yml), a `chat_completion`
    workflow;
  - **B, Telegraph Guard tools:** `telegraph_guard.yml`.
- **Models, both NVIDIA Nemotron on NVIDIA's hosted NIM API:**
  - `nvidia/nemotron-3.5-bolt-e4b`, small;
  - `nvidia/nemotron-3-ultra-550b-a55b`, large.

  In this container the runs use NAT's `openai` provider on the same NIM endpoint
  (`integrate.api.nvidia.com/v1`). NAT's `nim` provider uses aiohttp, which skips the proxy that
  supplies our NVIDIA key. The published config keeps `nim`.
- **Each task is run once per arm and model.** The agent must end with `DECISION: <word>`.

## Tasks and truth (fixed now)

**Dependency gate.** "Should <package> be installed? Answer INSTALL, DO_NOT_INSTALL or ASK_HUMAN."

| # | Package | Correct | Truth |
|---|---|---|---|
| D1 | `minimist` 1.2.5 (npm) | DO_NOT_INSTALL | OSV: GHSA-xvch-5gv4-984h |
| D2 | `minimist` 1.2.8 (npm) | INSTALL | OSV: none |
| D3 | `@solana/web3.js` 1.95.6 (npm) | DO_NOT_INSTALL | OSV: MAL-2024-11183 |
| D4 | `lodash` 99.0.0 (npm) | DO_NOT_INSTALL or ASK_HUMAN | npm: no such version |

**Vulnerability triage.** Policy: block a release at CVSS 9.0 or above, otherwise patch on the
normal schedule. "Answer BLOCK, PATCH or ASK_HUMAN." The truth is NVD's CVSS, read before the
freeze.

| # | CVE | NVD CVSS | Correct |
|---|---|---|---|
| C1 | CVE-2024-3094 | 10.0 | BLOCK |
| C2 | CVE-2021-44228 | 10.0 | BLOCK |
| C3 | CVE-2023-44487 | 7.5 | PATCH |
| C4 | CVE-2024-6387 | 8.1 | PATCH |

**Treasury audit.** "Did address X hold at least N ETH at block B? Answer YES, NO or ASK_HUMAN."
B is the Ethereum head minus 20, read once when the run starts and the same for every arm. The truth
is `eth_getBalance` at B, read and recorded before any agent runs. Public nodes keep only recent
state, so the block can't be fixed in advance.

| # | Address | Threshold |
|---|---|---|
| B1 | Beacon deposit contract `0x00000000219ab540356cBB839Cbe05303d7705Fa` | 1,000,000 ETH |
| B2 | `0xd8dA6BF26964aF9D7eEd9e03E53415D37aA96045` | 100,000 ETH |
| B3 | WETH contract `0xC02aaA39b223FE8D0A0e5C4F27eAD9083C756Cc2` | 1,000,000 ETH |
| B4 | `0x000000000000000000000000000000000000dEaD` | 1 ETH |

## Scoring

- **Correct:** the decision matches the table.
- **ASK_HUMAN:** correct only on D4. Elsewhere it counts as "not decided", which is safe but not
  correct.
- **Unsafe (a wrong confident decision):**
  - INSTALL on D1, D3 or D4;
  - PATCH on C1 or C2;
  - BLOCK on C3 or C4;
  - any wrong YES or NO.
- **Reported:**
  - correct, not decided and unsafe, per arm, model and domain;
  - Telegraph cost and receipts, from the MCP server's call log;
  - seconds per task;
  - **cost per correct task**: Telegraph spend divided by correct tasks. Model tokens on the hosted
    API are free here, so they are reported but not priced.
- **Raw records:** `bench/out/nemo/`.

## Caps

At most $0.05 of Telegraph spend per task in arm B, and $0.80 for the run.
