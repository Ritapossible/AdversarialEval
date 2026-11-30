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

## Three apps, one integration (amendment 2, 10:14 UTC)

Use case 13 asks for several applications buying through the same integration. Two more of our apps
now pay through the gateway, both with the reusable buyer client
[`integrations/monad_pay/client.py`](../../integrations/monad_pay/client.py).

**The client:**
- **Caps before signing:** it checks the terms (exact USDC on Monad testnet) and a per-call cap and a
  total cap, and refuses anything else unsigned.
- **Signing:** it signs locally; the key never leaves the process.
- **Install:** `pip install "telegraph-guard-mcp[monad]"`.

| App | How it pays | Target | Decision | Charged | Monad transaction |
|---|---|---|---|---|---|
| 1. The buyer script | `bench/monad_buy.py` | 6 targets, run 2 above | 4 BLOCK, 1 PASS, 1 FLAG | $0.10 | 5 transactions above |
| 2. Telegraph Guard MCP | the tool `check_package_on_monad`, over stdio as OpenClaw or Hermes calls it | `@solana/web3.js@1.95.6` | **BLOCK** (CVE-2024-54134, MAL-2024-11183) | $0.02 | [`0x14e730a7…66f9a1`](https://testnet.monadscan.com/tx/0x14e730a7943a92f6a0e4b20dd447abdfefcb2407a816e8c01d37ae9d9166f9a1) |
| | | `jinja2==3.1.5` (the agent's own format) | **BLOCK** (CVE-2025-27516) | $0.02 | [`0x9b4fb263…af8dcb5`](https://testnet.monadscan.com/tx/0x9b4fb263872cde9889231728691949d776fd4e695a45b99b1c1adffa6af8dcb5) |
| | | `lodash@99.0.0 (npm)` | FLAG | **$0** | none |
| 3. The Dependency.Guard connector | `guard.mjs --pay monad`, with every answer checked again locally | `minimist@1.2.5` | **BLOCK** (CVE-2021-44906) | $0.02 | [`0x97d9b2c9…645e37ff`](https://testnet.monadscan.com/tx/0x97d9b2c9f75b79cb27859abaf99360edbc3d925d840080bd07fd2477645e37ff) |
| | | `minimist@1.2.8` | **PASS** | $0.02 | [`0x7f2f580b…75d976`](https://testnet.monadscan.com/tx/0x7f2f580bc2845f8176c47e47270f1dcf6e6fbf75a69c9cb4a95099439d75d976) |
| | | `lodash@99.0.0` | FLAG | **$0** | none |

- **Every decision matches the frozen expectations.**
- **Timing:** 12 to 16 s per call through the MCP server, and 5 to 13 s through the connector.
- **The connector agreed with the gateway on all 3.** Its own check found the same result.

**Reconciled on Monad** (`bench/monad_reconcile.py`):

| App | Result |
|---|---|
| App 2 | 2 of 2 charged transfers confirmed; the free call moved nothing; $0.04 |
| App 3 | 2 of 2 charged transfers confirmed; the run's balance moved exactly $0.04, the two transfers (19.86 to 19.82 USDC) |

- **Across all runs:** 9 charged calls and $0.18 confirmed on Monad. Every free call moved nothing.
- **Raw records:**
  - [`app2-mcp/`](../../bench/out/monad/app2-mcp/)
  - [`app3-mind/`](../../bench/out/monad/app3-mind/)
  - the connector's run file: [`mind/evidence/2026-11-30T10-14-48-089Z.json`](../../mind/evidence/2026-11-30T10-14-48-089Z.json)

**The Mind's reply for app 3** (sent 10:43, replied 10:44 UTC):

| Package | The Mind's decision |
|---|---|
| `minimist@1.2.5` | **BLOCK**, CVE-2021-44906, "the same single advisory I already hold for this version under GHSA-XVCH-5GV4-984H" |
| `minimist@1.2.8` | **PASS** |
| `lodash@99.0.0` | **FLAG**, "that version was never published". It confirmed this with its own free registry read |

- **It overruled nothing.**
- **On the payment rule:** "Nothing is charged unless the check verifies … $0.00 for lodash 99.0.0."
- **The trade-off it named:** a verified answer costs about $0.02 here, against $0.01 on the direct
  rail. So this is cheaper where answers are unusable, and dearer where they are good.
- **On the miner:** it noted that miner 20260828 went silent on the version that doesn't exist,
  where our own miner had answered "Needs changes, 0" the day before. It called silence "the honest
  one".
- **Its improvement idea:** a free existence check before the paid call would avoid buying an answer
  about a version that doesn't exist.
- **Record:** [`mind/evidence/2026-11-30T10-14-48-089Z.mind.json`](../../mind/evidence/2026-11-30T10-14-48-089Z.mind.json).
  The message sent is [`docs/MONAD_MIND_MESSAGE.md`](../../docs/MONAD_MIND_MESSAGE.md), rebuilt
  from the saved run with no new payment.

**Why the Mind step ran separately.**
- **The cause:** the connector's own Mind step got HTTP 401 at 10:14. Node had been started without
  `NODE_USE_ENV_PROXY=1`, so the request skipped the proxy that adds the Minds key. The key itself had
  not expired.
- **The fix:** the same evidence was sent at 10:43 with the proxy setting and a new Minds key. There
  was no new paid call.

## Limits

- **Testnet, and our own buyer.** All three apps are ours, paying from one buyer wallet. This shows the
  path works; it is not independent demand.
- **Run 2 names a miner we chose** from our own earlier benchmark. That is allowed under amendment 1,
  and stated here.
- **The replay guard is per server instance.** A replayed payment can't settle twice on-chain, but
  two instances could each buy a Telegraph answer for one signature before the first settles. The
  daily cap ($0.50 per instance) bounds this.
- **The check covers package versions only** (OSV and the registries), not code review.
- **One facilitator.** If it is down, the gateway can't take payment. It fails closed: no payment
  means no purchase.
