# Monad gateway: pay in USDC on Monad, charged only for a checked answer (30 Nov 2026)

Use case 14. An agent pays for Telegraph security answers in USDC on Monad testnet, and is charged
only when the answer passed Dependency.Guard's free check.

**Rule:** [`bench/RULE-monad-gateway.md`](../../bench/RULE-monad-gateway.md), frozen in `3f83d17`
before any paid call. Amendment 1 (`72864a8`) came after run 1 and before any further paid call.

## How it works

`POST https://adversarialeval.vercel.app/api/monad` with `{"target": "pkg:npm/minimist@1.2.5"}`
(code: [`verify/monad.py`](../../verify/monad.py)).

1. **No payment:** the gateway returns HTTP 402 with x402 v2 terms:
   - `exact`, network `eip155:10143` (Monad testnet);
   - $0.02 in USDC `0x534b…43A3`, paid to the project's test burner `0xA0C8…6C1C`.
2. **The buyer signs** an EIP-3009 USDC authorization and sends it in `PAYMENT-SIGNATURE`.
3. **The public Monad facilitator** (`x402-facilitator.molandak.org`) verifies the signature and
   balance. Nothing is bought before this.
4. **The gateway buys one Telegraph `SECURITY_REVIEW_GENERAL` answer** through our Anjoman escrow.
   - The Telegraph node takes payment on Base Sepolia, Solana devnet and a Sepolia escrow, not on
     Monad. So the gateway pays Telegraph, and the buyer pays the gateway.
5. **Dependency.Guard checks the answer free** against OSV and the package registry.
6. **Settlement:**
   - **Verified (PASS or BLOCK):** the facilitator settles the payment on Monad and pays the gas. The
     buyer gets the decision, the Telegraph receipt and the Monad transaction.
   - **Anything else (FLAG, or no answer):** the payment is never settled, and the buyer pays $0.

The buyer needs test USDC only, no MON. The buyer client is
[`bench/monad_buy.py`](../../bench/monad_buy.py), signing locally with a separate burner
(`0x1e0F…b282`).

## Run 1: the ranked route (09:42 to 09:47 UTC)

| Target | Telegraph | Decision | Buyer charged |
|---|---|---|---|
| `minimist@1.2.5` | timed out at 55 s | FLAG | $0 |
| `minimist@1.2.8` | TxLens: "Insecure", 0 issues (contradicted: OSV has none) | FLAG | $0 |
| `lodash@4.17.15` | timed out | FLAG | $0 |
| `@solana/web3.js@1.95.6` | timed out | FLAG | $0 |
| `requests@2.31.0` (PyPI) | timed out | FLAG | $0 |
| `lodash@99.0.0` | TxLens: "Secure" (contradicted: npm has no such version) | FLAG | $0 |

- **The buyer paid nothing for 6 unusable answers.** The buyer's balance didn't move on Monad.
- **The gateway still paid Telegraph.** Recorded receipts: $0.05. The escrow's unbilled total rose
  by $0.09, so the 4 timed-out asks were probably charged too. That is the gateway's risk, not the
  buyer's.
- **The settlement half was never exercised,** so amendment 1 added a run through one named miner.

## Run 2: one named miner, a1-preflight `20260828` (09:52 to 09:54 UTC)

a1-preflight was the best independent miner in our paid benchmark (90/108, 83%). It is not ours.

| Target | Telegraph answer | Check | Decision | Charged | Monad transaction | Time |
|---|---|---|---|---|---|---|
| `minimist@1.2.5` | Insecure, 1 (CVE-2021-44906) | verified | **BLOCK** | $0.02 | [`0x719e41c0…b3843d`](https://testnet.monadscan.com/tx/0x719e41c03eb181481d69b6e4ecf292cd243ae809793e23dd1c0453eab6b3843d) | 6.8 s |
| `minimist@1.2.8` | Secure, 0 | verified | **PASS** | $0.02 | [`0xa36955b5…6a96f0`](https://testnet.monadscan.com/tx/0xa36955b51556adbe7a65139b9847d234436e5e7836449e46a12b373cef6a96f0) | 8.4 s |
| `lodash@4.17.15` | Insecure, 5 | verified | **BLOCK** | $0.02 | [`0x5005ed8f…4248f`](https://testnet.monadscan.com/tx/0x5005ed8fc68990bd286406cf76f9415759de1c7cd05f270da9adc95c8cd4248f) | 8.6 s |
| `@solana/web3.js@1.95.6` | Insecure, 2 (MAL-2024-11183) | verified | **BLOCK** | $0.02 | [`0xc345de73…68dbcb`](https://testnet.monadscan.com/tx/0xc345de73537f11be6882e4f4d88ece0bfafbf9d379a0ce0e52c2bfb8e168dbcb) | 9.3 s |
| `requests@2.31.0` (PyPI) | Needs changes, 3 | verified | **BLOCK** | $0.02 | [`0x2d8f235c…6bb0a31`](https://testnet.monadscan.com/tx/0x2d8f235cadb7093c245ca77ee0f07f8d283c0f68e059f3c6ff5cf30216bb0a31) | 10.0 s |
| `lodash@99.0.0` | no usable verdict | contradicted | **FLAG** | **$0** | none | 7.3 s |

- **Every decision matches the frozen expectations,** and the time per call was 7 to 10 s.

**The negative checks:**

| Check | Gateway reply | USDC moved |
|---|---|---|
| A payment signed for $0.01 | 402 "accepted.amount does not match"; nothing bought | $0 |
| An already settled payment, sent again | 402 from the facilitator (the nonce is spent on-chain); nothing bought | $0 |

## Reconciled on Monad

[`bench/monad_reconcile.py`](../../bench/monad_reconcile.py) reads every transaction receipt and the
buyer's balance from Monad testnet itself.

| | Run 1 | Run 2 |
|---|---|---|
| Charged calls, confirmed on-chain | 0 | 5 of 5: status success, one USDC transfer of exactly $0.02 to the gateway |
| Uncharged calls, balance unchanged | 6 of 6 | 3 of 3 |
| USDC moved on Monad | $0.00 | **$0.10** |

- The buyer's balance went from 20.00 to 19.90 USDC.
- Raw records:
  - [`run1/calls.ndjson`](../../bench/out/monad/run1/calls.ndjson) and [`run1/onchain.json`](../../bench/out/monad/run1/onchain.json)
  - [`run2/calls.ndjson`](../../bench/out/monad/run2/calls.ndjson) and [`run2/onchain.json`](../../bench/out/monad/run2/onchain.json)

## Telegraph side and costs

| | Run 1 | Run 2 |
|---|---|---|
| The buyer paid (Monad) | $0.00 | $0.10 |
| The gateway paid Telegraph | $0.05 recorded, $0.09 by the escrow | $0.06 (6 receipts; the escrow's unbilled total rose by $0.06) |

- Anjoman escrow: unbilled total $0 before run 1, $0.09 after it, and $0.15 after run 2.
- **The gateway takes the risk of bad answers.** It paid for the FLAG answers and the timeouts, and
  charged the buyer only for answers it could stand behind.

## What it shows

- **Telegraph intelligence can be bought with USDC on Monad today,** through a gateway, and every
  payment is visible on monadscan.
- **The buyer pays for checked answers only.** In run 1, the network's ranked route gave nothing
  usable, and the buyer paid nothing. In run 2, 5 verified answers cost $0.10, and the one
  contradicted answer was free.
- **Routing matters.** The ranked route timed out 4 times and was wrong twice. One independent miner
  answered all 6 in under 10 s.

## Limits

- **Testnet, and our own buyer.** This shows the path works; it is not independent demand.
- **Run 2 names a miner we chose** from our own earlier benchmark. That is allowed under amendment 1,
  and stated here.
- **The replay guard is per server instance.** A replayed payment can't settle twice on-chain, but
  two instances could each buy a Telegraph answer for one signature before the first settles. The
  daily cap ($0.50 per instance) bounds this.
- **The check covers package versions only** (OSV and the registries), not code review.
- **One facilitator.** If it is down, the gateway can't take payment. It fails closed: no payment
  means no purchase.
