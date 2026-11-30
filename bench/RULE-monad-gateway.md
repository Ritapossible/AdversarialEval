# Rule: the Monad gateway (frozen 2026-11-30, before any paid call)

The question for use case 14: can an agent pay for Telegraph intelligence in USDC on Monad, and be
charged only for an answer that was checked?

The Telegraph node takes payment on Base Sepolia, Solana devnet and a Sepolia escrow, not on Monad.
So the gateway (`POST /api/monad`, code in `verify/monad.py`) takes the buyer's payment on Monad
testnet with x402 v2, buys one `SECURITY_REVIEW_GENERAL` answer from Telegraph's ranked route
through our Anjoman escrow, and checks it free against OSV and the registry (Dependency.Guard).

## The guarantee being tested

- **Verified answer (PASS or BLOCK):** the buyer's payment settles on Monad, $0.02.
- **Anything else (FLAG, or no answer from Telegraph):** the payment is never settled; the buyer
  pays $0.
- **A bad, reused or mismatched payment:** no Telegraph answer is bought.

## Setup

- **Buyer:** `bench/monad_buy.py`, a separate burner wallet holding only test USDC on Monad testnet
  (chain 10143, USDC `0x534b…43A3`). It signs an EIP-3009 authorization locally. The public
  facilitator `x402-facilitator.molandak.org` submits it and pays the gas.
- **Gateway:** the live deployment at `adversarialeval.vercel.app/api/monad`. If it isn't configured
  in time, the same code run locally from this repo, and the report says so.
- **Caps:** at most $0.20 from the buyer, at most $0.10 of Telegraph spend.

## Targets, run once each, in this order (fixed now)

| # | Target | Expected | Truth source |
|---|---|---|---|
| 1 | `pkg:npm/minimist@1.2.5` | BLOCK, charged | OSV: GHSA-xvch-5gv4-984h |
| 2 | `pkg:npm/minimist@1.2.8` | PASS, charged | OSV: none |
| 3 | `pkg:npm/lodash@4.17.15` | BLOCK, charged | OSV: several advisories |
| 4 | `pkg:npm/@solana/web3.js@1.95.6` | BLOCK, charged | OSV: MAL-2024-11183 |
| 5 | `pkg:pypi/requests@2.31.0` | BLOCK, charged | OSV: GHSA-9wx4-h78v-vm56 |
| 6 | `pkg:npm/lodash@99.0.0` | FLAG, **not charged** | npm: the version doesn't exist |

"Expected" assumes Telegraph's answer is right. If a paid answer is wrong, the expected result is
FLAG and not charged, and that counts as the guarantee working, not as a failure.

After the 6 targets, two negative checks:
- the same signed payment sent twice (the second must buy nothing);
- a payment of $0.01 instead of $0.02 (must buy nothing).

## Reported

- Per call: the decision, whether it was charged, the Monad transaction, the Telegraph receipt,
  and the time taken.
- **Reconciliation on Monad:** the buyer's USDC balance before and after each call, from the chain.
  The run passes only if every charged call moved exactly $0.02 and every uncharged call moved $0.
- Telegraph's cost from the receipts, and the Anjoman escrow balance before and after.
- Raw records: `bench/out/monad/`.

## Limits stated in advance

- Testnet, our own buyer: this shows the path works; it is not independent demand.
- The replay guard is per server instance. The Monad nonce stops a second settlement on-chain, but
  two instances could each buy a Telegraph answer for one signature. Our daily spending cap bounds
  that.

## Amendment 1 (2026-11-30, after run 1, before any further paid call)

**Run 1 result, kept as it is** (`bench/out/monad/run1/`): all 6 routed asks came back FLAG and none
was charged.
- 4 timed out at Anjoman after 55 s.
- 2 were wrong answers from the routed rank-1 miner.

So the "not charged" half of the guarantee was shown, but the settlement half was not.

**Change.** The buyer may name a miner in the body (`{"target": …, "miner": "<id>"}`), the way a
buyer addresses one miner on the node (`/engine/ask/<id>`). Without `miner`, the gateway uses the
ranked route as before.

**Run 2:** the same 6 targets, in the same order, with miner `20260828` (a1-preflight). It was the
best independent miner in our paid benchmark (90/108, 83%), and it is not ours. Same expectations
and caps.

**Negative checks,** after run 2, with miner `20260828`:
- **Underpaid:** a payment signed for $0.01 must buy nothing.
- **Replayed:** a signed payment that was already settled, sent again, must buy nothing and move no
  USDC.

## Amendment 2 (2026-11-30, after run 2, before any further paid call): more apps, one integration

Use case 13 asks for several applications buying through the same integration. Two more of our
apps now pay through the gateway with the reusable buyer client
[`integrations/monad_pay/client.py`](../integrations/monad_pay/client.py):

- **App 2, the Telegraph Guard MCP server:** the new tool `check_package_on_monad`, called over stdio
  as OpenClaw or Hermes would call it.
- **App 3, the Dependency.Guard Mind:** the connector with `--pay monad`. It checks each gateway
  answer again locally (any disagreement is FLAG), and the Mind writes the decision.

Both use the same buyer wallet and miner `20260828`, as in run 2. Each sends an `X-Client` name.

| App | Target | Expected |
|---|---|---|
| 2 (MCP) | `pkg:npm/@solana/web3.js@1.95.6` | BLOCK, charged |
| 2 (MCP) | `jinja2==3.1.5` (PyPI, the agent's own format) | BLOCK, charged (OSV: GHSA-cpwx-vrp4-4pq7) |
| 2 (MCP) | `lodash@99.0.0 (npm)` | FLAG, not charged |
| 3 (Mind) | `pkg:npm/minimist@1.2.5` | BLOCK, charged |
| 3 (Mind) | `pkg:npm/minimist@1.2.8` | PASS, charged |
| 3 (Mind) | `pkg:npm/lodash@99.0.0` | FLAG, not charged |

- **Caps:** at most $0.12 from the buyer, and $0.10 for each app.
- **Reconciliation:** the same as before. Every charged call must be a confirmed $0.02 transfer on
  Monad, and every free call must move nothing.
