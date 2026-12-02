# Rule: institutional staking assurance on real validators (P2P.org use cases 45 and 47; frozen 2 Dec 2026)

Frozen before any Telegraph purchase and before any collected epoch is analysed. Collection started
at epoch 493215.

**The questions:**
- **#45, staking reward and performance assurance.** For a real operator's validators, does what is
  reported reconcile with on-chain evidence? What did they earn against what they should have
  earned? Can competing Telegraph specialists be trusted to report a validator's stake?
- **#47, validator reliability and incident intelligence.** From the same live record, which misses
  are the operator's own incidents and which are network-wide? What does each cost?

## Data, all public

**Portfolio: P2P.org's Lido validators.** These come from Lido's on-chain `NodeOperatorsRegistry`
(`0x55032650b14df07b85bF18A3a3eC8E0Af2e028d5`), operator 2, "P2P.org": all 12,919 deposited signing
keys, looked up on the beacon chain. The 686 that are active are the portfolio
(`bench/out/staking/portfolio.json`).

**Baseline: 1,415 other active validators.** These were drawn at random with a fixed seed, so the
network's own behaviour is measured at the same time.

**Two independent beacon nodes:** Lighthouse (PublicNode) and Lodestar (ChainSafe). Both are keyless.
- Every fact is read from both. A fact counts only when they agree; a disagreement is reported.
- The nodes keep states for only the last 2 or 3 epochs, so the record is collected live, every
  epoch (`bench/staking_collect.py`), for 24 epochs (about 2.6 hours).

## Part 1: registry against beacon chain (#45)

The registry's own counts (deposited, exited) must match the validators' statuses on the beacon
chain. This was read before the freeze:
- 12,919 deposited, and 12,919 found on the beacon chain;
- 12,233 exited, and 12,233 `withdrawal_done`;
- 686 `active_ongoing`;
- 0 slashed.

It is reported as found.

## Part 2: rewards and misses (#45, #47), from the live record

For each validator and epoch, the actual attestation rewards (head, target, source) are compared with
the ideal rewards for its effective balance.

**Definitions:**
- **missed source** or **missed target**: that reward is negative (a penalty);
- **missed head**: that reward is 0 or less;
- **offline**: all three missed in the same epoch;
- **shortfall**: the ideal minus the actual, in gwei.

**Reported for the portfolio and the baseline:**
- **attestation effectiveness:** 1 minus the shortfall divided by the ideal;
- **missed-target rate:** per validator-epoch;
- **offline validator-epochs;**
- **the gap between the two groups,** with a two-proportion z-test on the missed-target rate;
- **two-node agreement:** the share of epochs where both nodes return identical rewards for every
  validator.

**Incidents (#47):**
- **Operator incident:** an epoch where at least 5% of the portfolio misses target, while the baseline
  rate stays under twice its median rate across all epochs.
- **Network-wide event:** an epoch where both groups exceed twice their median.
- **Offline validator:** offline in at least 3 consecutive epochs. Its exposure is the shortfall so
  far, plus the shortfall per day if it stays offline.

## Part 3: competing Telegraph specialists on stake (#45)

**Intent:** `VALIDATOR_PERFORMANCE_VERIFY_GENERAL`. It answers one scored field, `effective_balance`
in gwei.

**Validators:**
- P2P.org active, index 237298 (32 ETH);
- P2P.org fully withdrawn, index 2373555 (0);
- two compounding validators consolidated well above 32 ETH, index 12330 (289 ETH) and index
  1729639 (about 1,891 ETH).

**Asked:** the ranked route, plus 7 named specialists:
- 6057 PublicNode finalized;
- 6056 ChainSafe Lodestar finalized;
- 6033 VerifyWire (cross-checks both nodes);
- 6307 Touchstone (an aggregator);
- 6270 Nightshift;
- 5470 QuickNode;
- 6204 ChainSight (a generalist).

That is 32 asks, about $0.01 each.

**Truth:** the finalized effective balance from both nodes, read just before and just after each ask.

**Scoring an answer:**
- **correct:** it equals the truth (either read, to 1 gwei);
- **unit error:** it equals the truth in ETH instead of gwei;
- **wrong:** any other number;
- **no answer:** no usable answer.

For each specialist we report correct out of 4, with each answer's receipt and signal hash and a
node check.

## Limits stated in advance

- **The window is short:** 24 epochs. Incidents are what happens in it; a quiet window is a result,
  not a failure.
- **Proposals and sync-committee rewards are not measured,** only attestations. Execution-layer
  fees and MEV are not measured.
- **"P2P.org" means its Lido-registered validators,** not its whole business. All the data is public,
  and the findings are measurements, not judgments of the operator.
- **Telegraph's intent covers only effective balance.** Misses and rewards come from the two beacon
  nodes, not from Telegraph.
