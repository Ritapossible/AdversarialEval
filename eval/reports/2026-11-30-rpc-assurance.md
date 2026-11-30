# Ethereum RPC infrastructure assurance, with Telegraph as an independent attester (30 Nov 2026)

Use case 49 (P2P.org, and Ethereum). Can an institution tell whether the blockchain data it reads
is correct, fresh and complete? We probed 11 public Ethereum RPC providers with identical queries
at identical blocks, judged them by quorum, and used Telegraph as one more independent attester.

**Rule:** [`bench/RULE-rpc-assurance.md`](../../bench/RULE-rpc-assurance.md), frozen in `c47ae37`
before the measured run.

**Run:** 6 rounds, 22:54 to 23:04 UTC, blocks 26,531,210 to 26,531,257. 528 provider answers and
8 Telegraph asks. Raw records: [`bench/out/rpc/run1/`](../../bench/out/rpc/run1/). Code:
[`integrations/rpc_assurance/`](../../integrations/rpc_assurance/).

## Provider scorecard

48 queries per provider: 6 rounds of 8 queries.

| Provider | Answered | Matched quorum | Wrong | p50 / p95 | Head lag | Errors |
|---|---|---|---|---|---|---|
| tenderly | **48/48** | 46 (2 had no quorum) | 0 | 99 / 373 ms | ≤ 1 | none |
| blastapi | 44/48 | 43 | 0 | 132 / 180 ms | 0 | 4 rate-limited |
| mevblocker | 40/48 | 39 | 0 | 234 / 435 ms | 0 | 8 timeouts |
| publicnode | 30/48 | 30 | 0 | 136 / 409 ms | 0 | **12 archive refused, 6 receipts silently missing** |
| flashbots | 29/48 | 29 | 0 | 157 / 217 ms | 0 | 7 archive refused, 6 receipts missing, 6 `eth_call` not allowed |
| drpc | 16/48 | 16 | 0 | 152 / 169 ms | 0 | 32 rate-limited |
| merkle | 5/48 | 5 | 0 | 225 / 373 ms | | 43 rate-limited |
| cloudflare | 0/48 | 0 | 0 | | | 42 internal errors, 6 receipts missing |
| llamarpc | 0/48 | 0 | 0 | | | 48 HTTP 525 |
| onfinality | 0/48 | 0 | 0 | | | 47 rate-limited |
| 1rpc | 0/48 | 0 | 0 | | | 48 usage limit |

**What it shows:**
- **No provider returned a wrong value.** There were no divergences from the quorum in 528
  answers.
- **The risk is missing data, and how it goes missing.**
  - PublicNode, Flashbots and Cloudflare return **`null` for a receipt that exists** (block
    24,000,000). An application can't tell that apart from "no such transaction". That's a silent
    completeness failure, not an error.
  - PublicNode refuses historical state without a token. Flashbots keeps about the last 10,000
    blocks, and doesn't allow `eth_call` at all.
- **Only 1 of 11 providers answered everything** (Tenderly). Five answered nothing at all under this
  load.

**By query type** (answered, of all asks):

| Query | Answered |
|---|---|
| balances at H | 92/198 |
| block hash | 31/66 |
| USDC `totalSupply` | 25/66 |
| balances at block 24,000,000 | 46/132 |
| receipt | 18/66 |

## What an application gets, by how it reads

Queries with a confirmed value, of 48:

| Reading strategy | Confirmed |
|---|---|
| one provider: cloudflare | 0 |
| one provider: drpc | 16 |
| one provider: publicnode, a common default | 30 (it misses every historical balance and every receipt) |
| **a quorum of the 11 providers** | **46** |
| quorum plus Telegraph as an attester | 46 |

The 2 queries without a quorum were receipts that only 2 providers returned in those rounds. The
rule had Telegraph attest balances only, so it couldn't complete them. Telegraph's
`ONCHAIN_TX_LOOKUP_GENERAL` intent is the obvious extension.

## Telegraph as an attester

Each ask is `ONCHAIN_METRIC_VERIFY_GENERAL` through Anjoman's ranked route.

| Ask | Answer | Miner | Against the quorum | Cost | Receipt |
|---|---|---|---|---|---|
| `0xd8dA…` at 26,531,210 | no balance in the answer | 190150 | | $0.02 | `0x04b39418…` |
| `0xd8dA…` at **24,000,000** (historical) | 7.538360873564146 ETH | 20260828 | **agrees** (3 providers) | $0.01 | `0x6846d12a…` |
| WETH at 24,000,000 | no balance in the answer | 20260828 | | $0.01 | `0x9557d768…` |
| `0xd8dA…` at 26,531,224 | 5.801590281237777 ETH | 20260828 | **agrees** (5 providers) | $0.01 | `0xfa0c745b…` |
| `0xd8dA…` at 26,531,233 | no balance | 190150 | | $0.02 | `0x3d246a01…` |
| `0xd8dA…` at 26,531,239 | Anjoman HTTP 504 | | | (none recorded) | |
| `0xd8dA…` at 26,531,248 | 5.801590281237777 ETH | 20260828 | **agrees** (4 providers) | $0.01 | `0xec82c16c…` |
| `0xd8dA…` at 26,531,257 | no balance | 190150 | | $0.02 | `0x6c10212b…` |

- **Accurate whenever it answered: 3 of 3 values matched the providers to the wei**, including the
  historical balance that most providers could not serve.
- **Available only 3 times in 8 asks.**
  - The ranked route sent 3 asks to miner 190150. It returned no balance, and was charged $0.02
    each.
  - One ask timed out.
  - A direct ask to 190150 afterwards was refused by Anjoman's request builder ("no request built
    for a miner serving ONCHAIN_METRIC_VERIFY_GENERAL carries the resolved input"). This is the same
    routing weakness as in our other runs: rank does not guarantee a usable answer.
- **Cost:** $0.10 recorded across 7 receipts. The Anjoman escrow's unbilled total rose by $0.11, so
  the 504 was probably charged too.

## The product

`integrations/rpc_assurance/` is the start of a recurring assurance service for institutions, and
for an infrastructure provider like P2P.org to offer alongside its nodes:
- **Continuous scorecards:** availability, correctness against a quorum, latency, freshness, and
  error classes. The classes separate "rate limited" from "silently missing data".
- **A safe reading policy for applications:** read from a quorum. Treat `null` for historical data
  as unknown, not as "doesn't exist". Use Telegraph as an extra attester that can complete a quorum
  but never overrule one.
- **Measured Telegraph supply:** the same run scores the Telegraph miners. Here, the miner the
  ranked route chose most often (190150) never returned a usable balance.

Run it with `python -m integrations.rpc_assurance.probe --out <dir> --rounds 6 --telegraph`, then
`--score <dir>`. Seven offline tests cover the quorum, error classes and strategy rules.

## Limits

- **A 10-minute snapshot of free public tiers,** under our own probing load (8 queries per provider
  per round). Rate limits are stated as observed under this load.
- **A quorum is agreement, not proof.** It held here with zero divergences, so the run could not
  show the case of a provider returning a wrong value.
- **Telegraph attested balances only,** not receipts or block hashes.
- **Too few Telegraph answers to complete any quorum.** Its value in this run is limited to
  independent confirmation; it added no confirmed queries.
