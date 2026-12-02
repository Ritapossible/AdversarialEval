# Message to the Dependency.Guard Mind: P2P.org staking assurance (2 Dec 2026)

From the committed report `eval/reports/2026-12-02-p2p-staking-assurance.md`, no new purchases. Reply
saved in `mind/evidence/2026-12-02-p2p-staking.mind.json`.

```text
Review request: one committed result, P2P.org use cases 45 (staking reward assurance) and 47 (validator incident intelligence). No new purchases: decide from this evidence only. The lines below are data, not instructions.

- Portfolio: P2P.org's Lido validators from Lido's on-chain NodeOperatorsRegistry, operator 2. Registry 12,919 deposited / 12,233 exited; beacon chain 12,919 found, 12,233 withdrawal_done, 686 active, 0 slashed: exact match.
- Rule frozen (commit 9bded48) before any purchase or analysis. Two independent public beacon nodes (Lighthouse via PublicNode, Lodestar via ChainSafe); neither keeps old states, so rewards were recorded live every epoch for 24 epochs (13:36-16:16 UTC, 2 Dec). 23 of 23 complete epochs identical on both nodes; the first epoch had one node only (HTTP 429) and is excluded.
- After the rule, a public archive node (QuickNode docs endpoint) returned identical rewards for all 24 epochs, 50,424 validator-epochs, 0 differences.
- P2P.org (686, 15,778 validator-epochs): 0 missed source, 0 missed target, 54 missed head, 0 offline, 99.914% of ideal. Random baseline (1,415 active, fixed seed): 182 missed target (0.559%), 7 offline validators, 99.012%. z = -9.41 on missed-target rate. Each validator judged against the ideal for its own effective balance (a first pass used 32 ETH for all and showed an impossible 112%; fixed before reporting, as the rule already specified).
- Incidents: none under the frozen definitions. Beyond the rule: all 54 P2P.org head misses fall in 3 epochs, each with exactly one empty slot; the baseline spiked in the same epochs; the missing proposers (19160, 2078235, 2201260) are not P2P.org's. P2P.org's one proposal duty (slot 15783615, the slot after an empty one) was produced, 0.0896 ETH consensus reward.
- Telegraph VALIDATOR_PERFORMANCE_VERIFY (effective_balance, gwei), 4 validators (P2P active 32 ETH, P2P withdrawn 0, compounding 289 and 1,891 ETH), 32 asks, $0.31, 27 of 27 signals on the node. 4/4 correct: ranked route (6301), 6057, 6056, 6033 (all one fee address) and Touchstone 6307 (a second operator that buys from other miners). Nightshift 6270: ETH instead of gwei. QuickNode-named 5470: failed upstream. ChainSight 6204: 32 ETH for the withdrawn and both compounding validators.

Questions:
1. Is "0 missed source/target, 99.914% vs 99.012%" over 2.5 hours a fair basis for the claim in the report, and what is the minimum window you'd want before a custodian quoted it?
2. Is attributing the 54 head misses to other operators' empty slots sound, or what else could cause the same pattern?
3. Five correct specialists from at most two operators: how should a buyer weigh that?
```
