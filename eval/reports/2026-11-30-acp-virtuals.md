# Telegraph intelligence on Virtuals ACP: real jobs on Base, paid only when checked (30 Nov 2026)

Virtuals use case 07. An agent buys Telegraph's security intelligence through the Agent Commerce
Protocol (ACP). These are real ACP jobs on Base mainnet, with payments, receipts and completed
results. The buyer releases payment only for an answer it checks itself.

**Rule:** [`bench/RULE-acp.md`](../../bench/RULE-acp.md), frozen in `bcb4c75` before any ACP job.
Amendment 1 (`24cde58`) came after job 83100 and before any further job.

## How it works

Two ACP agents, both created with the official CLI (`@virtuals-protocol/acp-cli` 1.0.40), and the
code in [`integrations/acp/`](../../integrations/acp/):

| Agent | Wallet (Base) | Role |
|---|---|---|
| **Telegraph Intel** | `0x21256f9beba0d6ff2d8d763b75bcec7e46a07eab` | seller; offering "Verified package security check", $0.01, SLA 30 min |
| **DepGuard Buyer** | `0x9bb3b685ab51bad2bba2cb17271ba5b0f44a0e8a` | buyer, and the jobs' evaluator |

Each job goes through these steps:
1. **The buyer opens a job** from the seller's offering, with the requirement
   `{"target": "<package version>"}`. ACP status: `open`.
2. **The seller sets the price** at $0.01 (`budget_set`), and **the buyer funds the escrow**
   (`funded`).
3. **The seller buys one Telegraph `SECURITY_REVIEW_GENERAL` answer** through Anjoman and checks
   it against OSV and the package registry (Dependency.Guard). It **delivers** PASS, BLOCK or FLAG
   with the Telegraph receipt, as structured fields only (`submitted`).
4. **The buyer checks the delivery itself** (`integrations/acp/core.py:buyer_review`):
   - it is about the same package;
   - it has a well-formed Telegraph receipt;
   - its decision matches the one the buyer reproduces from OSV on its own.
5. **The buyer settles the job:**
   - if the check passes, it **completes** the job, and the escrow pays the seller;
   - otherwise it **rejects** the job, and the escrow refunds the buyer. A FLAG is always
     rejected.

The keys never leave the CLI's encrypted keystore. Each signer is limited by ACP's "Virtuals Only"
policy, so it can transact with ACP contracts only.

## Run 1: Telegraph's ranked route (job 83100)

| Job | Target | Telegraph | Delivered | Buyer | Escrow |
|---|---|---|---|---|---|
| [83100](../../bench/out/acp/run1/job-83100.json) | `minimist@1.2.5` | no answer within 55 s | FLAG | **rejected** | $0.01 refunded |

The full lifecycle worked on mainnet, and the buyer paid nothing for an unchecked answer. The paid
path wasn't exercised, so amendment 1 had the seller ask one named miner. This is the same change
as in the Monad gateway's run.

## Run 2: one named miner, a1-preflight `20260828` (15:03 to 15:10 UTC)

a1-preflight was the best independent miner in our paid benchmark (83%), and it is not ours.

| Job | Target | Telegraph answer | Delivered | Buyer's own OSV check | Outcome |
|---|---|---|---|---|---|
| [83102](../../bench/out/acp/run2/job-83102.json) | `minimist@1.2.5` | Insecure, 1 (CVE-2021-44906) | **BLOCK** | BLOCK (GHSA-xvch-5gv4-984h) | **completed**, paid |
| [83103](../../bench/out/acp/run2/job-83103.json) | `minimist@1.2.8` | Secure, 0 | **PASS** | PASS | **completed**, paid |
| [83105](../../bench/out/acp/run2/job-83105.json) | `@solana/web3.js@1.95.6` | Insecure, 2 (CVE-2024-54134, MAL-2024-11183) | **BLOCK** | BLOCK | **completed**, paid |
| [83106](../../bench/out/acp/run2/job-83106.json) | `lodash@99.0.0` | no usable verdict | FLAG (npm has no such version) | | **rejected**, refunded |

**Every outcome matches the frozen expectations.**

**Telegraph receipts**, one per delivery:

| Job | Receipt |
|---|---|
| 83102 | `0x5926fe6e…ff96ca2c` |
| 83103 | `0x346d23d7…8a73be6f` |
| 83105 | `0xbc9a3f7a…54ab5997` |
| 83106 | `0x1a444509…ad353330f` |

**Timing:**
- The seller's work (Telegraph plus the check) took 23 to 25 s per job.
- A whole job took 80 to 93 s, from creation to completion.

**Records:**
- Each job's full ACP history, as returned by `acp job history`, is linked in the table above.
- The step-by-step logs are [`run2/buyer.ndjson`](../../bench/out/acp/run2/buyer.ndjson) and
  [`run2/seller.ndjson`](../../bench/out/acp/run2/seller.ndjson).

## Reconciled on Base

[`bench/acp_reconcile.py`](../../bench/acp_reconcile.py) lists every USDC transfer in or out of the
two wallets from the chain
([`onchain-transfers.json`](../../bench/out/acp/run2/onchain-transfers.json)). The ACP escrow
contract is `0x238e541bfefd82238730d00a2208e5497f1832e0`.

| Job | Buyer → escrow | Escrow → seller | Escrow → buyer |
|---|---|---|---|
| 83100 (rejected) | $0.01 [`0x8cbb4b5c…`](https://basescan.org/tx/0x8cbb4b5c9fe261987a6d34e9de9de0efb9441db083c669f9559d3adc5ea75858) | | $0.01 refund [`0x87323ada…`](https://basescan.org/tx/0x87323ada4e76ed47aa64a29c07bf6da535a291f46da66f66400fe242ee2097af) |
| 83102 (completed) | $0.01 [`0x8d502bb8…`](https://basescan.org/tx/0x8d502bb89810782873f0258deb770aa5a297125777638509a7286d9df2ecf530) | $0.009 [`0xe9a1b1c3…`](https://basescan.org/tx/0xe9a1b1c319b883808b6560a08392fa53e03ac4ce40da068c41594fdab2aa4a77) | $0.0005 (evaluator share) |
| 83103 (completed) | $0.01 [`0x9561d435…`](https://basescan.org/tx/0x9561d435f90b2874e9abb29bbf18be4afa44f5dae20e926a387a38966b7c068c) | $0.009 [`0x86515480…`](https://basescan.org/tx/0x8651548013154938bcec458d930f2504da40d813ca6e3c2d346e89ba0e5625a3) | $0.0005 |
| 83105 (completed) | $0.01 [`0xa65942d4…`](https://basescan.org/tx/0xa65942d495bb3a48a6cb426424c8181ad69d8762295314df4830ff72bd4129a8) | $0.009 [`0x266b7c98…`](https://basescan.org/tx/0x266b7c9887411ab9a394c1b3e9576c7a1be4f06954c228a6a17580f72ea696ca) | $0.0005 |
| 83106 (rejected) | $0.01 [`0x7d5b0a63…`](https://basescan.org/tx/0x7d5b0a637ebd62532b197d651d892ac25281c4cda073ac8b2619a3e67d6e05b2) | | $0.01 refund [`0x442e1d0b…`](https://basescan.org/tx/0x442e1d0b376df363bf4c854e37b45f1cd43427cd929733220966ceb2ca4a192c) |

**What the chain shows:**
- **A completed job pays the seller 90%.** Of each $0.01, $0.009 goes to the seller and $0.0005
  back to the buyer as the job's evaluator. ACP keeps the remaining $0.0005.
- **A rejected job refunds all of it.**
- **Net:** the buyer spent $0.0285 and the seller earned $0.027, exactly 3 paid jobs. Both
  wallets' balances on Base agree (buyer $0.1715 of $0.20, seller $0.027).

On the Telegraph side, the seller paid $0.01 per answer from our Anjoman escrow, with one receipt
per delivery. The seller lost money on the two FLAG jobs. That is by design: the buyer never pays
for an answer that couldn't be checked.

## Setup notes, for anyone repeating this

- **The ACP testnet is closed to us.** Its sign-in (app-dev.virtuals.io) asks for a private login,
  and other builders hit the same wall, so this ran on Base mainnet with real USDC.
- **The CLI's login is saved to the system keychain, and a container has none.** Set
  `TS_KEYRING_BACKEND=file` to use its encrypted file store instead.
- **Each agent wallet's first transaction is a one-time EIP-7702 upgrade.** It needs a manual
  approval in the browser within 5 minutes, and a little ETH on Base for gas, because it is not
  sponsored. About 0.00008 ETH per wallet was enough. After the upgrade, no transaction needed
  approval.
- **New agents are not in ACP search yet** (`acp browse` returned 0). The buyer tries search first,
  then the seller's known wallet, and records which it used.
- **Approval links:** the runner reads the CLI's stderr live and saves every approval link to a local
  `approvals.txt`. These are one-time links for the owner's wallet, so they are not published.
  Three earlier attempts expired waiting on an approval, and one failed for lack of gas. None of
  them created a job or spent anything; their logs are in `run1/`.

## Limits

- **Both agents belong to the project owner.** This shows that the full ACP path works with
  Telegraph intelligence; it is not independent demand.
- **Run 2 names a miner we chose** from our own earlier benchmark. That is allowed under amendment
  1, and stated here. On the ranked route, Telegraph timed out (job 83100).
- **5 jobs and 4 packages.** This demonstrates the workflow; it is not a rate.
- **The buyer's check covers package versions only** (OSV and the registries).
- **The seller doesn't run all the time.** It ran from this project's session for these jobs, and
  it is not hosted anywhere permanent. A job sent to it now gets no answer and expires after the
  30-minute SLA; ACP then refunds the buyer. Hosting it permanently and graduating it from ACP's
  sandbox (a Virtuals review of about 7 working days) are the next steps.
