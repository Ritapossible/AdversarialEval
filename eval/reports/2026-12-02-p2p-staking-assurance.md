# Institutional staking assurance on P2P.org's validators (P2P.org use cases 45 and 47; 2 Dec 2026)

An institution that holds stake through an operator wants answers to these questions:
- Are the operator's validators where the reports say they are?
- Did they earn what they should have?
- When they missed something, whose fault was it?
- Can a paid data specialist be trusted to report the stake?

This answers all four on real public data, for P2P.org's validators in Lido.

**Rule:** [`bench/RULE-staking.md`](../../bench/RULE-staking.md), frozen in `9bded48` before any
Telegraph purchase and before any collected epoch was analysed.

**Code:**
- [`integrations/staking/`](../../integrations/staking/): the two-node beacon client, miss and
  shortfall rules, and specialist scoring;
- `bench/staking_collect.py`, `bench/staking_specialists.py`, `bench/staking_analyse.py` and
  `bench/staking_archive_check.py`.

**Raw records:** [`bench/out/staking/`](../../bench/out/staking/).

## The portfolio, from the chain

P2P.org's Lido validators are identified on chain. Lido's `NodeOperatorsRegistry`
(`0x5503…28d5`) names operator 2 "P2P.org" and holds every signing key it submitted.

**Registry against beacon chain (#45, part 1):** they match exactly.

| The registry says | The beacon chain shows | Result |
|---|---|---|
| 12,919 deposited | 12,919 keys found | match |
| 12,233 exited | 12,233 `withdrawal_done` | match |
| none stuck | 686 `active_ongoing`, 0 slashed | consistent |

These are only the validators P2P.org runs for Lido. Its other clients' validators are not
identifiable from public data, so they are not claimed.

## How it was measured

- **Two independent beacon nodes:** Lighthouse (PublicNode) and Lodestar (ChainSafe). Every fact is
  read from both and counts only when they agree.
- **A live record.** Neither public node keeps old states: attestation rewards are served only for
  the last 2 or 3 epochs. So the record was collected live, every epoch (6.4 minutes), for 24 epochs
  (epochs 493215 to 493239, 2 Dec 2026, 13:36 to 16:16 UTC).
- **What was collected:** for each validator, the actual and ideal attestation rewards from both
  nodes. This covers P2P.org's 686 validators, plus a random baseline of 1,415 other active validators
  (fixed seed) measured at the same time.
- **Two-node agreement:** 23 of 23 complete epochs were identical, validator by validator.
  - Epoch 493215 had only Lodestar's data. PublicNode refused one large request with HTTP 429.
  - Since then requests go in batches of 500. Under the rule, that epoch is left out of the results.
- **A third source, after the rule (not scored):**
  - QuickNode's public archive node returned exactly the same rewards as the live record: all 24
    epochs, 50,424 validator-epochs, 0 differences (`archive-check.json`).
  - So the archive can be trusted to look back in time for a longer history.

## Results (#45, part 2): did they earn what they should have?

| 23 epochs, both nodes agreeing | **P2P.org (686)** | Random baseline (1,415) |
|---|---|---|
| Validator-epochs | 15,778 | 32,545 |
| Missed source votes | **0** | 167 |
| Missed target votes | **0** (0.000%) | 182 (0.559%) |
| Missed or late head votes | 54 (0.34%) | 405 (1.24%) |
| Offline validator-epochs | **0** | 165 |
| Attestation effectiveness (actual / ideal) | **99.914%** | 99.012% |
| Shortfall against ideal | 0.00011 ETH | 0.00297 ETH |

- **The difference in missed-target rate is significant** (two-proportion z = -9.41).
- **Proposals:** one P2P.org validator (238907) was due to propose in the window, at slot 15783615.
  It produced the block, right after another operator's empty slot, for a consensus reward of
  0.0896 ETH. That is 1 of 1.
- **Each validator is judged against the ideal for its own effective balance.** The baseline includes
  compounding validators holding 125, 1,892 and 2,018 ETH.
  - **A bug, caught before reporting:** a first pass used the 32 ETH ideal for everyone. That showed
    an impossible 112% for the baseline.
  - The frozen rule already said "for its effective balance", so the code was fixed to match it.

## Incidents (#47): whose misses were they?

**Under the frozen definitions, there were no incidents in the window:**
- **No operator incident.** P2P.org missed no target vote in any epoch.
- **No network-wide target event.**

**Seven baseline validators were offline.** Six were offline in all 23 epochs, and one for 3. Each
offline validator loses about 0.0037 ETH a day while it stays down. None were P2P.org's.

**P2P.org's 54 missed head votes, diagnosed.** This finding goes beyond the rule.
- All 54 fall in just **three epochs** (493223, 493233, 493237): 17, 12 and 25 misses. P2P.org had
  none in the other 20.
- The baseline spiked in the same three epochs (57, 35 and 45, against a usual 0 to 12).
- **Each of those epochs had exactly one empty slot:** slots 15783145, 15783479 and 15783614. A
  control epoch (493224) had none.
- **The proposers who missed those blocks were validators 19160, 2078235 and 2201260. None is
  P2P.org's.**
- Validators due to vote on a block that never came can't vote the right head. These were network
  events caused by other operators, and P2P.org's validators were exposed to them like everyone else.
- They are not P2P.org failures. An assurance report that only counted misses would blame the wrong
  party.

## Competing Telegraph specialists on stake (#45, part 3)

**Intent:** `VALIDATOR_PERFORMANCE_VERIFY_GENERAL`, which scores one field: `effective_balance` in
gwei.

**Four real validators**, with truth from both nodes read just before and just after each ask:
- P2P.org active (237298, 32 ETH);
- P2P.org fully withdrawn (2373555, 0);
- two compounding validators (12330 at 289 ETH; 1729639 at 1,891 ETH).

32 asks cost **$0.31**. The escrow moved from $1.02 to $0.71. All 27 signal hashes were found on the
node.

| Specialist | Operator (fee address) | Result |
|---|---|---|
| Ranked route (served by 6301) | `0x8b22…` | 4 of 4 |
| 6057 PublicNode finalized | `0x8b22…` | 4 of 4 |
| 6056 ChainSafe Lodestar finalized | `0x8b22…` | 4 of 4 |
| 6033 VerifyWire | `0x8b22…` | 4 of 4 |
| 6307 Touchstone (buys from other miners, then checks the beacon chain) | `0xa5a9…` | 4 of 4 |
| 6270 Nightshift | `0x20d6…` | 3 **unit errors** (answers in ETH, e.g. `1891`, not gwei); declined the withdrawn validator |
| 5470 QuickNode public Beacon API | `0xbd6f…` | 0: the miner failed upstream ("unknown beacon venue mainnet") |
| 6204 ChainSight (a generalist) | `0xd4c7…` | 1 of 4: **said 32 ETH for all three others**, including the withdrawn validator (truly 0) and the 1,891 ETH validator |

**What this means for a buyer:**
- **Five specialists were right, but that is one or two operators, not five.**
  - The ranked route's miner and three named specialists share one fee address
    (`operators.json`, from the node's own miner list).
  - Touchstone is a second operator, but it buys its answers from other miners.
  - Agreement between them is not independent confirmation.
- **The material error is the generalist's.**
  - Reporting 32 ETH for a 1,891 ETH validator understates the stake by 1,859 ETH.
  - Reporting 32 ETH for a withdrawn validator invents stake that is gone.
  - Both are exactly the errors a custodian's net asset value must not take on trust.
- **A unit error is silent.** "1891" read as gwei is 0.000001891 ETH.

## Why it matters commercially

- **For custodians and asset managers:** an independent report that reconciles the operator's
  registry with the chain, measures earned against ideal, and puts each miss on the right party.
  It runs on public endpoints; the long history needs only the archive, which was checked first.
- **For P2P.org:** over this window its validators missed no source or target vote, and earned
  99.91% of ideal against a 99.01% network sample. The misses it did have are other operators'
  missed blocks. That is a defensible, reproducible statement to give institutional clients.
- **For buyers of data specialists:** check stake answers against the chain, and count agreement
  by operator, not by miner.

## Mind review (`mind/evidence/2026-12-02-p2p-staking.mind.json`)

The Dependency.Guard Mind reviewed this report with no new purchases.

**Its arithmetic doubts resolve:**
- The denominators are 23 epochs, not 24: 686 × 23 = 15,778, and 1,415 × 23 = 32,545, giving 0.559%.
- The two-proportion z on those numbers is 9.41.
- The archive check covered all 24 epochs × 2,101 validators, all active. So the first epoch is
  **archive-confirmed** against Lodestar, even though it is left out of the scored results.

**Accepted, and how to read the result:**
- **Quote the zero as a bound.** 0 missed targets in 15,778 validator-epochs is a 95% upper bound of
  about 0.02% (rule of three), about 25 times below the network sample. Don't quote 99.914% without
  its window.
- **The epoch is the unit, not the validator-epoch.** Misses cluster: all 54 head misses fall in 3
  epochs. So the z-test overstates certainty, and the head-miss diagnosis rests on n = 3 events,
  not 54.
- **Window:** at least 7 days for an assurance snapshot, and 30 days before a custodian quotes a
  figure. The archive check makes that possible.
- **Other causes to rule out next:** slow import of the block before the empty slot; a client or
  fork-choice difference on one host; "wrong head" against "right but late".
- **Specialists:** count agreement by operator, and pin an approved list by fee address. A free unit
  check and existence check should come before each paid ask.

## Limits

- **The window is short:** 23 usable epochs, about 2.5 hours. No operator incident happened in it,
  which is a result, not a test of incident detection. The archive check makes a longer window
  possible next.
- **Attestations are measured for every validator; proposals only for P2P.org's one duty.**
  Sync-committee rewards, execution fees and MEV are not measured. One proposal in 2.5 hours says
  nothing about proposal reliability.
- **"P2P.org" here means its Lido validators.** The findings are measurements, not judgments of the
  operator.
- **Telegraph's intent covers only effective balance.** Misses and rewards come from the beacon
  nodes, not from Telegraph.
