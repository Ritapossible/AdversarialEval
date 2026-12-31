# Gas Price from the chain (multi-node RPC) by AdversarialEval

**Telegraph Miner registration 7385** · slug `gas-price-rpc` · Season II Part 2 · Ethereum Sepolia testnet

The current gas price read with eth_gasPrice from two public RPC nodes per chain, plus Bitcoin and Solana fees, with the cost of a standard transfer; null for a network it can't read.

| | |
|---|---|
| Canonical intent(s) | GAS_PRICE_GENERAL |
| Node validation (31 Dec 2026) | GAS_PRICE_GENERAL approved 3/5 |
| Node rank | rank 35 of 37 (epoch 320); 9 of 36 in epoch 319 |
| Status | active |
| Sources | Public JSON-RPC nodes (two per chain, about 50 EVM networks), mempool.space and Blockstream for Bitcoin, Solana public RPC (terms in [`NOTICE.md`](../../NOTICE.md#part-2-miners-data-sources-and-terms-31-dec-2026)) |
| Price | free when called directly; $0.01 per answer through Telegraph |
| Network | Telegraph testnet node `devnode.telegraphprotocol.com`, Sepolia |

## Files

- Registered Miner YAML: [`miner/gas-price-rpc.yaml`](../../miner/gas-price-rpc.yaml)
- Code: [`providers/services/gasprice.py`](../../providers/services/gasprice.py) on the shared kit [`providers/`](../../providers/README.md)
- Truth cases: [`providers/cases/gas-price-rpc.jsonl`](../../providers/cases/gas-price-rpc.jsonl)

## Try it (free, direct)

```bash
# GAS_PRICE_GENERAL
curl -s -X POST https://adversarialeval.vercel.app/p/gas-price-rpc/gas \
  -H 'content-type: application/json' \
  -d '{"chain": "base"}'
```
Answer on 31 Dec 2026: "The current gas price on Base is 0.006003372 gwei; a standard 21,000-gas ETH transfer costs about $0.0002 (as of 2026-12-31T18:48:45Z)."

Every answer leads with a plain sentence, then the intent's fields, `verified`, `evidence` (source URL and fetch time) and `limitations`.
When a source can't settle the question, the scored field is null and `verified` is false, never a guess.

## Test it

```bash
git clone https://github.com/Ritapossible/AdversarialEval && cd AdversarialEval
pip install -r requirements-ci.txt
python -m providers.kit.selftest gas-price-rpc --url https://adversarialeval.vercel.app/p/gas-price-rpc
```

Result against the live endpoint on 31 Dec 2026: **26/26 truth cases passed**, p50 191 ms median latency.
The same truth cases run on every push (`scripts/ci_local.sh`) and on a schedule against the live endpoint
([`miner-health.yml`](../../.github/workflows/miner-health.yml)).

## Limits

Testnet only; no real paid production use is claimed. Ranks change every scoring round, because each round asks one
question per intent. Answers reflect the sources at fetch time (cached up to 15 s).
Demo of all Part 2 Miners: https://adversarialeval.vercel.app/videos#part2-demo
