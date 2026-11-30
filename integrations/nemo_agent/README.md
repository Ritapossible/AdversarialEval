# Telegraph Guard for NVIDIA NeMo Agent Toolkit

This gives a NeMo Agent Toolkit (NAT) agent Telegraph's ranked specialist intelligence. Every answer
is checked against the public source that settles it before the agent may act on it.

## Install

```bash
pip install "nvidia-nat[langchain]==1.9.0" "nvidia-nat-mcp==1.9.0"
# the Telegraph Guard MCP server (pins mcp 1.12.4, so a separate environment is fine)
pip install "telegraph-guard-mcp @ git+https://github.com/Ritapossible/AdversarialEval"
export NVIDIA_API_KEY=...      # build.nvidia.com
export ANJOMAN_API_KEY=...     # anjoman.ai, with a testnet balance
# if telegraph-guard-mcp is not on PATH:
export TELEGRAPH_GUARD_MCP=/path/to/telegraph-guard-mcp
```

## Run

```bash
nat run --config_file integrations/nemo_agent/telegraph_guard.yml \
  --input "Our policy blocks a release at CVSS 9.0 or above. A scanner reports CVE-2024-3094. BLOCK, PATCH or ASK_HUMAN?"
```

`baseline.yml` is the same model with no tools, for comparison. `NEMOTRON_MODEL` picks the model.
The default is `nvidia/nemotron-3.5-bolt-e4b`.

## What the agent gets

| Tool | Buys (Telegraph intent) | Checks against | Returns |
|---|---|---|---|
| `check_package` | `SECURITY_REVIEW_GENERAL` | OSV and the registry | PASS, BLOCK or FLAG, with advisories and receipt |
| `cve_severity` | `CVE_LOOKUP_CVSS` | NVD | BLOCK (CVSS ≥ 9), PATCH or FLAG |
| `eth_balance` | `ONCHAIN_METRIC_VERIFY_GENERAL` | an Ethereum node at the same block (`ETH_RPC_URL`) | CONFIRMED or FLAG |
| `review_code` | `SECURITY_REVIEW_GENERAL` (NVIDIA Nemotron miner 6231) | none: a second opinion | HOLD, NO ISSUES FOUND or REVIEW |
| `telegraph_budget` | | | spend and cap |

- **Spending:** `TELEGRAPH_MAX_USD` caps spend per server session (default $0.10). No tool can move
  money.
- **Untrusted text:** the model never sees a miner's free text.

## Results

The benchmark and its frozen rule are in
[`eval/reports/2026-11-30-nemo-agent-toolkit.md`](../../eval/reports/2026-11-30-nemo-agent-toolkit.md):
- the small Nemotron with these tools was correct on 8 of 12 tasks, against 1 of 12 without them;
- Telegraph cost $0.014 per correct task.
