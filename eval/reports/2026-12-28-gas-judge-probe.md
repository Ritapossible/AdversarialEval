# GAS_PRICE_GENERAL: answer format checked against judge 1611 (2026-12-28)

7385 (gas-price-rpc) was rejected twice: 2 of 5, then 1 of 4 graded answers at least halfway from the
known-bad to the known-good answer (needs 3). GAS_PRICE is judged by adapter 1611 (keccak `760485a9…7e0`,
downloaded from its registered URL and hash-checked; same foundation `ec915083…` as our evaluators). We scored
answer formats with it on our reference executor (`scripts/rehearse.sh`). The references below are ours,
written in four plausible styles; the node's pool rows are hidden and were not used.

Known-bad: the same sentence with 42 gwei. Scores are the adapter's reward (higher is better).

| Rendering of our answer | Mean | Per reference (sentence, JSON, key=value, sentence with fee) |
|---|---|---|
| 1.1.0 field + terse note (rejected twice) | 2.20 | over two prompts; one reference gave -3.5 and -5.4 |
| 1.1.0 long answer (8 numbers) | 1.93 | |
| **1 field + one sentence (1.2.0, registered)** | **4.78** | 5.5, 5.1, 4.6, 3.9 |
| 4 fields (chain, fee, as_of) JSON + sentence | 2.02 | 3.1, -2.1, 0.5, 6.5 |
| 4 fields key: value + sentence | 4.07 | 4.2, 1.4, 3.1, 7.5 |
| known-bad (42 gwei) | -1.5 | |

Decision: keep `gas_price_gwei` as the only mapped field and make the reason one sentence (chain, gwei,
transfer cost, time). Runs: `runs/rehearsal/GAS_PRICE-20261228T120941Z` and the run after it.
This is evidence about the judge on our references, not a node result.
