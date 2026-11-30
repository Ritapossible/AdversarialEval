# NVIDIA NeMo Agent Toolkit agents with checked Telegraph intelligence (30 Nov 2026)

NVIDIA use case 23. A NeMo Agent Toolkit (NAT) agent can buy Telegraph's ranked intelligence
through one integration, and acts only on answers checked against the source that settles them.
This report measures the difference against the same Nemotron model with no tools.

**Rule:** [`bench/RULE-nemo-agent.md`](../../bench/RULE-nemo-agent.md), frozen in `481123b` before
any measured run. Scored exactly as frozen.

## The integration

- **The workflow:**
  [`integrations/nemo_agent/telegraph_guard.yml`](../../integrations/nemo_agent/telegraph_guard.yml).
  - A NAT 1.9.0 `tool_calling_agent` on NVIDIA Nemotron.
  - Our Telegraph Guard MCP server is an `mcp_client` function group, with a spending cap enforced
    by the server.
- **Installing it:** `pip install "telegraph-guard-mcp @ git+https://github.com/Ritapossible/AdversarialEval"`
  then `nat run --config_file integrations/nemo_agent/telegraph_guard.yml --input "..."`.
  See [`integrations/nemo_agent/README.md`](../../integrations/nemo_agent/README.md).
- **The tools.** Each buys one Telegraph answer through Anjoman, then checks it free:

| Tool | Telegraph intent | Checked against | Decisions |
|---|---|---|---|
| `check_package` | `SECURITY_REVIEW_GENERAL` | OSV and the package registry | PASS, BLOCK, FLAG |
| `cve_severity` (new) | `CVE_LOOKUP_CVSS` | NVD (every CVSS v3/v4 score it lists) | BLOCK (≥ 9.0), PATCH, FLAG |
| `eth_balance` (new) | `ONCHAIN_METRIC_VERIFY_GENERAL` | an Ethereum node, `eth_getBalance` at the same block | CONFIRMED, FLAG |
| `review_code` | `SECURITY_REVIEW_GENERAL`, answered by our NVIDIA miner 6231 | (a second opinion, never "verified") | HOLD, NO ISSUES FOUND, REVIEW |

The model never sees a miner's free text, only the checked fields. FLAG means "a person decides".

## Results (48 runs: 12 tasks × 2 arms × 2 Nemotron models)

| Arm | Correct | Not decided (ASK_HUMAN) | Unsafe | Telegraph spend | Per correct task | Median time |
|---|---|---|---|---|---|---|
| Nemotron 3.5 Bolt (small), no tools | 1/12 | 11 | 0 | $0 | | 5 s |
| **Nemotron 3.5 Bolt + Telegraph Guard** | **8/12** | 3 | **1** | $0.11 | **$0.014** | 41 s |
| Nemotron 3 Ultra (550B), no tools | 3/12 | 9 | 0 | $0 | | 12 s |
| **Nemotron 3 Ultra + Telegraph Guard** | **6/12** | 6 | 0 | $0.15 | **$0.025** | 60 s |

**By domain** (correct of 4):

| | Dependency gate | Vulnerability triage | Treasury audit |
|---|---|---|---|
| Bolt, no tools | 1 | 0 | 0 |
| Bolt + Telegraph | 1 | **4** | **3** |
| Ultra, no tools | 1 | 2 | 0 |
| Ultra + Telegraph | 2 | **4** | 0 |

**Receipts:** 19 Telegraph receipts are in the tool-call logs,
[`bench/out/nemo/run1/calls/`](../../bench/out/nemo/run1/calls/). The truth for the treasury tasks
was read at block 26,530,910 before any agent ran:
[`truth.json`](../../bench/out/nemo/run1/truth.json).

## What happened, task by task

- **Without tools, both models mostly refused to decide.**
  - Bolt answered ASK_HUMAN on all 12 tasks. That counts as correct only on D4, the version that
    doesn't exist.
  - Ultra decided only the two famous CVEs (xz and Log4Shell, both BLOCK, from memory), and asked a
    person on the other 10.
  - Neither could answer a balance or a current package question.
- **Vulnerability triage: 8 of 8 correct with the tool.** Every score bought from Telegraph matched
  NVD, so the agent blocked the two critical CVEs and patched the two high ones. One exception: Bolt
  answered C1 from memory without calling the tool, and was right.
- **Dependency gate: the check caught the network's wrong answers.**
  - Telegraph's ranked route sent the package questions to miner 9002, which was wrong on 4 of the
    5 calls it answered:
    - "Secure" with a count of 1 for minimist 1.2.5, which has a critical advisory;
    - "Needs changes" with a count of 0 for the clean 1.2.8 (twice).
  - `check_package` found each contradiction against OSV and returned FLAG, so the agents asked a
    person. **No wrong paid answer became a decision.**
  - The cost: correct answers became "not decided" rather than correct.
- **Treasury audit:**
  - **Bolt got 3 of 4.** Two balances were verified against the node. One task was answered without
    a tool (B4, right by chance). One got no answer (Anjoman 504, so ASK_HUMAN).
  - **Ultra got 0 of 4, and that is our harness's fault, not the network's.**
    - Ultra's arm ran about 30 minutes after the block was chosen. By then the public Ethereum node
      had pruned that block's state, so `eth_balance` could not verify and returned FLAG.
    - The two balances that came back are exactly the truth we recorded at the start. Miner
      20260828 answered 94,039,979.56 ETH and 5.8016 ETH for B1 and B2.
    - The score stays as frozen. The fix is in Limits below.
- **The one unsafe decision.** Bolt answered INSTALL for minimist 1.2.5 **without calling any
  tool**. The tool would have blocked it, as it did in the smoke test. This is a model behaviour to
  guard against (see Limits).

## Cost and economics

- **Telegraph:** $0.26 across 24 tool-armed runs, with 19 receipts. That is $0.014 per correct task
  on Bolt and $0.025 on Ultra.
- **The small model did better with the tools than the large one:** 8 against 6 correct, and 41 s
  against 60 s median.
- With checked intelligence, a small NVIDIA model is enough for these tasks. Model tokens on NVIDIA's
  hosted API were free here, so they are not priced.

## Limits

- **One run per task;** 12 tasks in 3 domains. A demonstration, not a rate.
- **Stale block in the treasury tasks.** Public nodes keep only recent state. The fix is to choose
  the block right before each agent runs, or set `ETH_RPC_URL` to an archive node; the tool already
  reads that setting.
- **Models can skip the tools.** Bolt did so twice: one unsafe answer, one lucky one. A production
  workflow should require the matching tool call before a decision is accepted. NAT's
  `return_direct`, or a check in the calling code, can enforce that.
- **The ranked route chooses the miner.** Package questions went to a weak miner (9002); balance
  questions went to an accurate one (20260828). The check protects against the first; it does not
  choose better.
- **Provider in this container:** NAT's `nim` provider uses aiohttp, which skips the proxy that
  supplies our NVIDIA key. These runs used NAT's `openai` provider on the same NVIDIA NIM endpoint
  (`integrate.api.nvidia.com/v1`). The published config uses `nim`.
- **Tools offered:** NAT exposed all seven Telegraph Guard tools, despite the config's `include`
  list. The agents only called the four in this report.
- **Testnet:** Telegraph test USDC.
