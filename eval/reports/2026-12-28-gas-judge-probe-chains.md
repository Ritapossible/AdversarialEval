# Gas Miner 7385: chain coverage fix, judge probe (2026-12-28)

Judge: adapter 1611 (public package, keccak 760485a9…7e0), run locally with scripts/rehearse.sh.
References and known-bad answers are written by us; these are not the node's hidden rows.

Before this change the Miner answered null ("No supported chain found") for every chain outside
seven EVM mainnets. The GAS_PRICE_GENERAL pool has 493 eligible rows from 18 submitters.

| Chain | New answer | Old null answer | Known-bad |
|---|---|---|---|
| Sepolia | -2.40 | -5.74 | -9.51 |
| Bitcoin | 2.15 | -5.94 | -6.08 |
| Solana | -1.27 | -8.31 | -11.28 |
| Celo | 3.27 | -9.05 | -2.70 |

Old null answers sit at or near the known-bad score; the new answers sit well above it.
Change: 13 more EVM mainnets, 8 testnets, Bitcoin (sat/vB) and Solana (lamports), tiny gwei
prices written in full. Self-test 16/16. Cause of the 1-of-4 rejection is not confirmed by the
node; this is the strongest candidate we can test with public material.
