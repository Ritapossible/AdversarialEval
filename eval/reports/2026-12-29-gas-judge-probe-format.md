# Gas Miner 7385: answer format and variant chains (2026-12-29)

Judge: adapter 1611, public package, run locally (scripts/rehearse.sh). References and known-bad answers are ours.

## Format (probes 4 and 5, live values for Ethereum, Base, Polygon, Arbitrum)

| Answer style | Mean margin over known-bad |
|---|---|
| Current sentence (price, 21,000-gas transfer cost, time) | 11.38 |
| Richer sentence (block, base fee, tip, nodes) | 11.05 |
| Four mapped fields + sentence | 9.43 |
| Six mapped fields + sentence | 9.19 |
| Short sentence, no time (probe 4) | lowest; below known-bad on Base |

The current style already scores best, so it is kept unchanged.

## Variant chains answered as another chain (found live, 1.4.0)

Ethereum Classic -> Ethereum; Arbitrum Nova -> Arbitrum One; Polygon zkEVM -> Polygon PoS (275 gwei);
Linea Sepolia and Scroll Sepolia -> Ethereum Sepolia; Ethereum Holesky and Base Goerli -> mainnet;
zkSync Lite -> zkSync Era; BNB Greenfield -> BNB Chain.

1.5.0 reads 26 more chains from public nodes (each checked live: eth_gasPrice and eth_chainId) and gives null for
variants with no public node. Self-test 26/26.
