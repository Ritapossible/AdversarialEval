# Submission text (draft, 28 Nov 2026)

Ready to paste into the Anjoman submission form. Adjust the fields to the form's real ones. Every
number links to a committed report. Owner: fill in the links marked `[add]`.

---

## Apps & Agents track

**Project name:** Dependency.Guard (by AdversarialEval)

**Team:** Rita (RitaCryptoTips, GitHub `Ritapossible`)

**Track / mission:** Apps & Agents · Mission 10, Model Economy (bounty #198)

**One line:** A Mind on Minds by Animoca that buys answers from Telegraph and checks them against
public sources before anything is shipped, paid or settled.

**Problem.** Agents and teams now buy answers (is this package safe, is this code ready, which
side of this market won) and act on them automatically. Our paid tests show those answers are
often missing, and sometimes confidently wrong:
- the default route got 5, 1 and 17 of 36 security questions right in three rounds;
- a ranked answer approved malware 5 times in 21 Solana cases;
- each market-resolution provider alone settled 1 in 3 of its markets on the wrong side.

**What it does.** For each question it:
1. buys one Telegraph answer through Anjoman (no 3x buying by default);
2. checks it free against the public source that settles it (OSV and registries for packages, a
   real install and tests for code, the source a market's rules name for markets);
3. decides PASS / BLOCK / FLAG for packages, or SETTLE / HOLD for markets, with the receipts and
   cost.

It never acts on a paid answer it hasn't checked.

**Results (testnet, every rule frozen before the first paid call):**

| Test | Paid answer trusted | With Dependency.Guard's check |
|---|---|---|
| 21 hard Solana dependency cases, paid in USDC on Solana | 6/21, approved malware 5 times | 20/21, nothing unsafe approved, $0.35 |
| 36 changes written by Qwen (30 should not ship) | 14/36 (Qwen reviewing itself: 6/36) | 27/36, no good change blocked |
| Qwen-Agent pre-deployment check | 4 answers, all verified, but blind to the real exposure | HOLD as shipped; a tested fix found |
| 24 prediction markets we wrote, paid on Solana | 3 settled on the wrong side (two agreeing providers: 1) | 0 wrong, 21/24 right |
| 24 real Polymarket markets through the app (Anjoman + the Mind) | an outcome for 1 of 24 | 0 wrong: 6 settled from Binance, 18 held for a person |

Benchmark behind it: 3,680 paid calls to the security miners. The best miner was right 83% of the
time, against 67% for a free lookup; the default route followed rank 1.

**Also built on it (29 Nov, NVIDIA, OpenClaw and Hermes use cases):**
- **Nemotron Security Reviewer:** an NVIDIA Nemotron miner grounded in OSV, registered on Telegraph
  as miner 6231. It scored 33 of 36 on the 46-case benchmark in 1.2 s; the best existing miner
  scored 83% in 9.1 s.
- **Telegraph Guard:** one MCP tool and skill for OpenClaw and Hermes agents. On 8 real tasks, a
  Nemotron agent without it made 3 unsafe installs, including the Solana key-stealer; with it, it
  got 8 of 8, for $0.08.

**Built on it on 30 Nov (Monad and Virtuals use cases):**
- **Monad gateway (#13):**
  - Agents pay $0.02 in USDC on Monad testnet (x402 v2). The payment settles only when Telegraph's
    answer passes the free check; a wrong or missing answer costs nothing.
  - Three of our apps pay through it with one reusable client: a buyer script, the Telegraph Guard
    MCP tool and the Dependency.Guard Mind.
  - 9 checked answers were charged ($0.18), every one confirmed on Monad, and every FLAG was free.
  - [Report](https://github.com/Ritapossible/AdversarialEval/blob/main/eval/reports/2026-11-30-monad-gateway.md)
- **Virtuals ACP (#07):**
  - An ACP seller ("Telegraph Intel") sells Telegraph security answers that are checked against OSV
    before delivery.
  - Our buyer agent completes a job, releasing the escrow, only when it reproduces the decision
    from OSV itself. Otherwise it rejects the job and gets a refund.
  - 5 real ACP jobs on Base mainnet: 3 completed and paid, 2 unverified answers refunded. Every
    escrow movement is checked on Base.
  - [Report](https://github.com/Ritapossible/AdversarialEval/blob/main/eval/reports/2026-11-30-acp-virtuals.md)

**Built on it for the additional use cases (30 Nov to 4 Dec):**
- **NVIDIA NeMo Agent Toolkit (#23):**
  - A NAT workflow whose agent buys Telegraph answers that are checked first: packages against OSV,
    CVSS against NVD, balances against an Ethereum node.
  - The small Nemotron got 8/12 tasks right with it and 1/12 without, at $0.014 per correct task.
  - [Report](https://github.com/Ritapossible/AdversarialEval/blob/main/eval/reports/2026-11-30-nemo-agent-toolkit.md)
- **AI provider economics (#22):**
  - The same security workload was re-measured with 152 paid calls.
  - Our NVIDIA Nemotron miner was the most accurate (33/36) and cheapest per correct task ($0.011).
  - The node's rank 1 got 0/36, and the default route cost 3x per correct task.
  - [Report](https://github.com/Ritapossible/AdversarialEval/blob/main/eval/reports/2026-12-01-ai-provider-economics.md)
- **Ethereum RPC assurance (#49, P2P.org):**
  - 11 public providers were judged by quorum: no wrong values, but 3 silently return nothing for an
    existing receipt.
  - Telegraph matched the providers exactly whenever it answered.
  - [Report](https://github.com/Ritapossible/AdversarialEval/blob/main/eval/reports/2026-11-30-rpc-assurance.md)
- **Statseeker network intelligence (#39, #40, #41, #44), on real data:**
  - Network outages come from public RIPE Atlas probes that went dark in Hurricanes Milton and
    Beryl, and in calm-weather outages at the same moments, in Statseeker's API format.
  - Weather bought from Telegraph is checked against an archive before it decides anything.
  - Both recovery queues were exactly right, and no crew was sent into a hurricane (conventional
    monitoring: 3). $1,500 of wrongly claimed carrier credits were blocked.
  - Version 2 made the Mind's changes and decided 6 of 7 claims for $0.13.
  - [Report](https://github.com/Ritapossible/AdversarialEval/blob/main/eval/reports/2026-12-02-statseeker-netintel-observed.md) · [version 2](https://github.com/Ritapossible/AdversarialEval/blob/main/eval/reports/2026-12-02-statseeker-netintel-observed-v2.md)
- **P2P.org staking assurance and incidents (#45, #47):**
  - P2P.org's 686 Lido validators come from the on-chain registry, which matches the chain exactly.
  - They were read live every epoch from two beacon nodes, which agreed on all 23 complete epochs.
  - P2P.org had 0 missed source or target votes, against 0.56% for a random network sample.
  - Its few misses trace to other operators' missed blocks.
  - The right stake answers from Telegraph came from one or two operators, not five. A generalist
    reported 32 ETH for a 1,891 ETH validator.
  - [Report](https://github.com/Ritapossible/AdversarialEval/blob/main/eval/reports/2026-12-02-p2p-staking-assurance.md)
- **Predictive reliability and capacity planning (#42, #43, Statseeker), on real RIPE Atlas data (5 Dec):**
  - On 1 Dec 2025, a learned ranking put backup links at the 5% of 1,740 real sites that held 14.5% of
    December's real downtime: 2.9 times random, 1.7 times the conventional rule, with 10.5 days'
    warning. The carrier's own outage rate is the strongest signal.
  - Capacity: busy-hour congestion was almost absent, and ranking by average latency would have
    upgraded distant, uncongested sites. [Report](https://github.com/Ritapossible/AdversarialEval/blob/main/eval/reports/2026-12-05-statseeker-reliability-capacity.md)
- **Industrial, insurance and security operations (#26, #27, #31, #33), on real data (4 Dec):**
  - Predictive maintenance on 334,360 real Backblaze drives: within the same replacement budget, the
    learned model catches 161 real failures against 28 for the standard SMART rule.
    [Report](https://github.com/Ritapossible/AdversarialEval/blob/main/eval/reports/2026-12-04-predictive-maintenance.md)
  - Visual inspection of 96 real VisA products: a known-good reference image lifts NVIDIA Nemotron
    from 21 to 34 of 48 real defects caught. [Report](https://github.com/Ritapossible/AdversarialEval/blob/main/eval/reports/2026-12-04-visual-inspection.md)
  - Insurance claims on real NOAA storm records: Tencent Hunyuan, bought through Telegraph, confirmed
    all 12 claims, including 6 frauds, with invented storms. Trusting it paid $261,150 of fraud.
    [Report](https://github.com/Ritapossible/AdversarialEval/blob/main/eval/reports/2026-12-04-insurance-claims.md)
  - Security operations on 20 real indicators: one Telegraph answer lifts the analyst from 3 to 10 of
    20. Two independent operators agreed wrongly on 4 fresh phishing URLs.
    [Report](https://github.com/Ritapossible/AdversarialEval/blob/main/eval/reports/2026-12-04-security-operations.md)
- **Also covered by existing work:** #25 NIM distribution (with a provider kit), #53 ERC-8183
  agentic commerce (Virtuals' ACP contract, checked on-chain) and #57 Minds.
  [Claims](https://github.com/Ritapossible/AdversarialEval/blob/main/eval/reports/2026-12-01-claims-25-53-57.md)

**Telegraph integration:**
- Anjoman (`/engine/ask`, escrow), with receipts on every answer;
- x402 payments on Solana devnet (USDC), all confirmed on-chain, and x402 on Monad testnet
  through our gateway;
- Virtuals ACP jobs on Base mainnet, with Telegraph receipts in every delivery;
- the node's public miner listings, used to check provider independence by payout address;
- the hosted Verified Ask (`/api/verify`).

**Links:**
- App: Dependency.Guard on Minds, https://hellominds.ai/profile/minds/38266542-f36b-1410-8467-00039ce7df11
- Website: https://adversarialeval.vercel.app/dependency-guard
- Repo: https://github.com/Ritapossible/AdversarialEval
- Track summary: https://github.com/Ritapossible/AdversarialEval/blob/main/tracks/apps-and-agents.md
- **Demo video for this entry (4:00): https://adversarialeval.vercel.app/videos#apps-agents-demo**
- Other demo videos: live in the Mind (NVIDIA miner, ByteDance ads) https://adversarialeval.vercel.app/videos#mind-live-demo · NVIDIA, OpenClaw and Hermes https://adversarialeval.vercel.app/videos#nvidia-telegraph-guard · in-app Polymarket demo `[add]` · Qwen code test https://x.com/RitaCryptoTips/status/2126612379286786350 · prediction markets https://x.com/RitaCryptoTips/status/2126711423908614492 · Solana packages `[add]`
- Evidence anchor (Solana devnet): https://explorer.solana.com/tx/5ribwpAMu4at7bADFMquRwo3XbWqTEznTW7PDnRnPhtR3U6xZr8biuBtDw22r49cMjYZm4FxQfzh2bnLECrqBPVj?cluster=devnet

**How to run it:**
- **Prerequisites:** Node 20+, Python 3.11+, an Anjoman API key with a funded testnet balance
  (each answer costs $0.01 to $0.04), and a Minds Builder key for the Mind step.
- **Sample request:**

  ```
  node mind/connector/guard.mjs --mind <mindId> pkg:npm/minimist@1.2.5
  ```

  Expected result: BLOCK, with the advisory ids, the receipt and the cost.
- **Markets:**

  ```
  node mind/connector/markets.mjs --mind <mindId> --cases resolve/polymarket_cases.json
  ```

- **Network:** testnet (Telegraph devnode, Solana devnet). **Spending limits:** a `--max-spend`
  cap on every run.
- **Offline checks:** `bash scripts/ci_local.sh`.

**Known limits:**
- Testnet and small samples, so intervals are wide.
- For known package vulnerabilities, a free OSV lookup matched the paid answers. The value is that
  wrong paid answers never become decisions.
- On markets that name a machine-readable source, the check reads the same source as the truth.
- Through Anjoman, timed-out asks were still charged ($0.17 in one run). This is reported.

## Miners / Providers track

**Miner name:** Nemotron Security Reviewer (AdversarialEval)

**Team:** Rita (RitaCryptoTips, GitHub `Ritapossible`)

**Registration:**
- Registration id **6231**, node miner id `29112026`.
- Intent: `SECURITY_REVIEW_GENERAL`.
- Registered on 29 Nov 2026, Sepolia tx `0x4e57971b0222bd0c256e642c269fbd9f505b4b4255b81047dc68a2b1e2b4e44d`.
- Minimum price $0.01.

**One line:** A security reviewer powered by NVIDIA Nemotron that can't invent an advisory. For a
package version, every advisory id and the count come from OSV; the model reads the question, ranks
the advisories and explains them.

**What it does:**
- **Package versions:** the advisories and the count come from OSV for that exact version. Malware
  is always "Insecure".
- **Code:** the model names CWE categories only.
- **Anything it can't verify** (OSV down, an unreadable target): an honest "Needs changes" with no
  advisories and `verified: false`. Never "Secure", and never an error code.

**Network status (node API, 30 Nov 12:25 UTC):**
- Active, routable, validated by the network: 4 of 5 graded questions passed.
- Scored in 3 epochs in a row: epoch 84 rank 9 (0.088), epoch 85 rank 10 (0.0989), epoch 86 rank 10
  (0.0916).
- 13 requests served.

**Results:**
- **Benchmark:** 33 of 36 on our 46 public cases in 1.2 s (median). The best existing miner scored
  83% in 9.1 s, on the same cases and grader, under a rule frozen before the run. On code, 9 of 12.
- **Paid asks through the node:** 3 asks paid with x402 on Solana devnet. All 3 were answered by
  this miner and all 3 were right.
- **Independent paid use:** onchaindc's Nightshift (a live Telegraph explorer) bought answers from
  it. Purchase #1 is verified on the node:
  - signal `0x094db730…c61685914`;
  - paid from his own wallet;
  - answer "Secure", 0.
- **Used by other apps:**
  - the Dependency.Guard Mind bought answers from it through Anjoman (5 packages, all decided
    correctly, $0.06);
  - the Telegraph Guard MCP tool for OpenClaw and Hermes uses it for code review.

**Links:**
- Registration and every node API output: https://github.com/Ritapossible/AdversarialEval/blob/main/eval/reports/2026-11-29-miner-registration.md
- Benchmark: https://github.com/Ritapossible/AdversarialEval/blob/main/eval/reports/2026-11-29-nemotron-miner.md
- Miner YAML: https://github.com/Ritapossible/AdversarialEval/blob/main/miner/nemotron-security-reviewer.yaml
- Code: https://github.com/Ritapossible/AdversarialEval/blob/main/verify/miner.py
- Live endpoint: https://adversarialeval.vercel.app/api/miner
- Demo video: https://adversarialeval.vercel.app/videos#nvidia-telegraph-guard
- Check it without a wallet: https://github.com/Ritapossible/AdversarialEval/blob/main/REPRODUCE.md

**How to try it:**

```
curl -X POST https://adversarialeval.vercel.app/api/miner -H 'content-type: application/json' \
  -d '{"target":"pkg:npm/minimist@1.2.5"}'
```

Expected: "Needs changes", 1, `GHSA-XVCH-5GV4-984H`, with the model named.

**Known limits:**
- Testnet. Most of its 13 requests were ours.
- A possible label error on a code answer: CWE-259 where CWE-532 fits better. It is flagged in the
  report, and we are waiting for the buyer's signal hash to confirm it.
- It runs on NVIDIA's hosted free tier and a Vercel function (60 s limit).
- **Disclosure:** the same team contributes `SECURITY_REVIEW` evaluation material. We never used
  hidden evaluation rows or evaluator weights.

---

## Evaluators track

**Project name:** AdversarialEval, evaluation material for `SECURITY_REVIEW_GENERAL`

**Track:** Evaluators · intent `SECURITY_REVIEW`

**One line:** Pairs in which the worse security answer is plausible but wrong in one decisive,
verifiable way, so a scorer can't win by rewarding length or keywords.

**Contribution:**
- 164 attested pairs, all eligible in the live evaluation pool (contributor
  `0x31Cf659edcDd1A6bF98302cbA5E7CEA8dc143095`; node API output committed);
- a ten-family failure taxonomy;
- 264 public training and 87 validation pairs, every advisory fact checked against OSV;
- an adapter trained with the unmodified official kit.

**Results:**
- Shortcut judges (length, keywords) score at most 58 to 60% on this material.
- The adapter scored 77.5% (31 of 40) on an independent test of 40 pairs from 2 outside authors,
  frozen by hash and scored once. That is below our own pre-registered 80% bar, and we report it
  as it is.
- Not registered: it missed our own bar, and we kept to the rule (final decision, 28 Nov).
- When the network moved to the MiniCheck foundation (28 Nov), we trained one new adapter under a
  rule frozen before training. It scored 60% (24 of 40) on the same independent test, below the
  network's 70% floor, so it is not registered either
  ([report](https://github.com/Ritapossible/AdversarialEval/blob/main/eval/reports/2026-11-29-minicheck-adapter.md)).

**Adoption:** another team's miner on #198 reports its accuracy on our 264 public pairs.

**Links:**
- Repo: https://github.com/Ritapossible/AdversarialEval
- Track summary: https://github.com/Ritapossible/AdversarialEval/blob/main/tracks/evaluators.md
- Dataset release v1.0: https://github.com/Ritapossible/AdversarialEval/releases/tag/dataset-v1.0 · Hugging Face: https://huggingface.co/datasets/Ritapossible/adversarialeval-security-review
- Evidence index: https://github.com/Ritapossible/AdversarialEval/blob/main/docs/SUBMISSION_EVIDENCE.md
- **Demo video for this entry (2:19): https://adversarialeval.vercel.app/videos#evaluators-demo**

**Known limits:** the validation pairs share an author with the training pairs, and failure types
absent from training are not learned (37 to 39% when held out).

## Smart Contract Security track (Season II Part 2)

Private report filed through the repository's GitHub security advisory flow, as the rules require:

- **Advisory:** GHSA-vf23-qwh5-gvcr (telegraphprotocol/telegraph-contracts), filed 23 Dec 2026, about 15:23 UTC
- **Reporter:** Ritapossible (credited on the advisory)
- **Scope:** `contracts/evm/**` at release tag `season2-part2` (commit `908b030`)

For the form, write only: "Private report GHSA-vf23-qwh5-gvcr submitted on 23 Dec 2026." The details stay in the
private advisory until Telegraph publishes it.
