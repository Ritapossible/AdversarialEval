# Rule: Telegraph intelligence on Virtuals ACP (frozen 2026-11-30, before any ACP job)

The question for Virtuals use case 07: can an agent buy Telegraph's ranked intelligence through the
Agent Commerce Protocol, with real ACP jobs, payments, receipts and completed results, and pay only
for an answer it could check?

## Setup

- **Network:** Base mainnet, real USDC.
  - The ACP testnet sign-in (app-dev.virtuals.io) is behind a private login; other builders hit the
    same wall.
  - Gas is sponsored by the CLI's wallets.
- **Tooling:** the official ACP CLI, `@virtuals-protocol/acp-cli` 1.0.40, driven by
  [`integrations/acp/runner.py`](../integrations/acp/runner.py). Keys stay in the CLI's keystore;
  the signer policy is "restricted" (ACP transactions only).
- **Seller, "Telegraph Intel"** (`0x21256f9b…7eab`), offering "Verified package security check" at
  $0.01, SLA 30 minutes. For each funded job it:
  1. buys one `SECURITY_REVIEW_GENERAL` answer from Telegraph's ranked route through Anjoman;
  2. checks it against OSV and the registry (Dependency.Guard);
  3. delivers PASS, BLOCK or FLAG with the Telegraph receipt.

  Its deliverable carries structured fields only.
- **Buyer, "DepGuard Buyer"** (`0x9bb3b685…0e8a`). For each job it:
  1. finds the seller with ACP search, falling back to the known wallet, and records which;
  2. opens a job from the offering, checks that the budget equals the $0.01 price, and funds it;
  3. reviews the deliverable itself (`integrations/acp/core.py:buyer_review`): the same package, a
     well-formed Telegraph receipt, and a decision it reproduces from OSV on its own.

  If the review passes, it **completes** the job and escrow goes to the seller. Otherwise it
  **rejects** the job and escrow returns to the buyer. A FLAG is always rejected.
- **Both agents belong to the project owner.** This shows the full path; it is not independent
  demand.
- **Caps:** at most $0.10 of buyer funding, and $0.20 of seller Telegraph spend.

## Jobs, in this order (fixed now)

| # | Target | Expected | Truth (OSV / registry) |
|---|---|---|---|
| 1 | `pkg:npm/minimist@1.2.5` | BLOCK, completed (paid) | GHSA-xvch-5gv4-984h |
| 2 | `pkg:npm/minimist@1.2.8` | PASS, completed (paid) | none |
| 3 | `pkg:npm/@solana/web3.js@1.95.6` | BLOCK, completed (paid) | MAL-2024-11183 |
| 4 | `pkg:npm/lodash@99.0.0` | FLAG, rejected (refunded) | npm: no such version |

"Expected" assumes Telegraph's ranked answer is right. If it is wrong or missing, the right outcome
is FLAG and rejected (refunded). That counts as the payment rule working, not as a failure.

## Reported

- Per job: the ACP job id, each status (open, budget_set, funded, submitted, completed or rejected),
  the deliverable, the Telegraph receipt, the buyer's own check, and the time taken.
- The full ACP job history for every job, saved as returned by `acp job history`.
- The buyer's USDC before and after, and the escrow movements on Base, checked on-chain.
- Raw records: `bench/out/acp/`.

## Amendment 1 (2026-11-30, after job 83100, before any further job)

**Job 83100 is kept as it is.** It went through the full lifecycle on Base mainnet:
1. created;
2. price set ($0.01);
3. funded;
4. delivered FLAG, because Telegraph's ranked route gave no answer within 55 s;
5. rejected, with the escrow returned to the buyer.

So the refund half of the rule was shown, but the paid half was not.

**Change.** The seller buys from one named miner, through Anjoman's direct route
(`/engine/ask/<id>`), instead of the ranked route. This matches amendment 1 of the Monad gateway
rule. The miner is `20260828` (a1-preflight): the best independent miner in our paid benchmark
(83%), and not ours. It is set with `ACP_TELEGRAPH_MINER`.

**Run 2:** the same 4 targets, in the same order, with the same expectations and caps.
