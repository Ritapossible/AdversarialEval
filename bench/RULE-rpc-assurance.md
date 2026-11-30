# Rule: Ethereum RPC infrastructure assurance, with Telegraph as an independent attester (frozen 2026-11-30, before the measured run)

The question for use case 49 (P2P.org, and Ethereum): can an institution know whether the
blockchain data it reads is correct, fresh and complete? Does Telegraph's ranked intelligence help
where the providers alone can't establish a value?

## Setup

- **Code:** [`integrations/rpc_assurance/`](../integrations/rpc_assurance/): `core.py` (rules) and
  `probe.py` (collection).
- **Providers:** 11 public, keyless Ethereum mainnet endpoints, fixed in `probe.py`:
  - publicnode, drpc, flashbots, blastapi, mevblocker, tenderly;
  - cloudflare, llamarpc, merkle, onfinality, 1rpc.
- **Rounds:** 6, 20 s apart. Each round:
  1. reads every head;
  2. sets H to the lowest head minus 3;
  3. asks every provider the same 8 queries, one provider at a time per provider, all providers in
     parallel:

| Query | Method |
|---|---|
| block hash at H | `eth_getBlockByNumber` |
| USDC `totalSupply` at H | `eth_call` |
| 3 balances at H (Beacon deposit contract, WETH, `0xd8dA…6045`) | `eth_getBalance` |
| 2 balances at the old block 24,000,000 (`0xd8dA…6045`, WETH) | `eth_getBalance`, which needs historical state |
| the receipt of a transaction in block 24,000,000 | `eth_getTransactionReceipt` |

- **Truth (quorum):** a value counts as established when at least 3 providers return it **and** it
  is a strict majority of the providers that answered. An answer that differs from the quorum is
  **divergent**. Errors are classed as rate_limited, archive_unavailable, missing_data,
  method_unsupported, needs_key, server_error, timeout or other.
- **Telegraph:** paid through Anjoman, with receipts. For each `ONCHAIN_METRIC_VERIFY_GENERAL` ask,
  Telegraph's answer is compared with the quorum.
  - Each round: the balance of `0xd8dA…6045` at H.
  - Round 0 only: the two balances at block 24,000,000.
  - Cap: $0.20.

## Reported

- **Per provider:**
  - availability;
  - correct and divergent answers;
  - errors by class;
  - p50/p95 latency;
  - maximum head lag.
- **Telegraph:** each answer against the quorum (agrees, disagrees, no quorum, no answer), with its
  miner, receipt, cost and time.
- **Strategies:** how many queries an application gets a value confirmed for when it reads:
  - one provider: publicnode, cloudflare or drpc;
  - a provider quorum;
  - the quorum with Telegraph as one more attester.

  Telegraph never overrules a quorum and is never trusted alone. It counts only where Telegraph
  plus agreeing providers reach 3 and a strict majority.
- **Raw records:** `bench/out/rpc/run1/`.

## Limits stated in advance

- **Public free tiers.** Rate limits partly reflect our own probing volume (8 queries per provider
  per round), so the report states them as observed under this load.
- **One run, about 2 minutes.** This is a snapshot, not a month of monitoring.
- **A quorum is agreement, not proof.** A value most providers agree on can still be wrong in
  principle. The block hash ties the other answers to the same chain.
