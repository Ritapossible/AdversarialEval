# Nemotron Security Reviewer: registered, active, and paid through the node (29 Nov 2026)

The outcome of the single registration committed to in [`miner/README.md`](../../miner/README.md).

## Registration

| | |
|---|---|
| Registration id | **6231** (node miner id `29112026`, slug `nemotron-security-reviewer`) |
| Transaction | [`0x4e57971b…b2e4e44d`](https://sepolia.etherscan.io/tx/0x4e57971b0222bd0c256e642c269fbd9f505b4b4255b81047dc68a2b1e2b4e44d), Sepolia block 12236552, 11:39:24 UTC, status success |
| Diamond | `0x72a70e949362670Bf8bceAd24eFC5b8f950aa08b` |
| YAML | [`miner/nemotron-security-reviewer.yaml` @ `80f0385`](https://raw.githubusercontent.com/Ritapossible/AdversarialEval/80f03853c459b4e8780232dbdb34a9f104448712/miner/nemotron-security-reviewer.yaml), sha256 `4da63dd4…6c6fd351e` (emitted in the registration log) |
| Bond | $1 test USDC (`0xcc19…Ae17`), moved to the Diamond in the same transaction. Approval: [`0x442e6235…0698f599`](https://sepolia.etherscan.io/tx/0x442e6235b59b54d5d3641e1cc9940d141d602c120f53767b8108a5710698f599) |
| Price, fee address | $0.01 minimum. Fees go to the test burner `0xA0C8…6C1C` |
| Script | `tools/register_miner.py`: hosted YAML hash checked against the local file, the live miner checked for a configured model, simulated before sending |

**One retry, disclosed.** The first `--send` approved the bond, then failed at the gas estimate with
"insufficient allowance". The public RPC load-balances, and the estimate reached a node that had
not yet seen the approval. Nothing was registered by that attempt. A dry run a minute later saw the
allowance, and the second `--send` registered. There was one `registerMiner` transaction in total.

## Activation (node API, `GET /api/miners/6231`)

- The node returned "miner registration not found" from 11:39 to about 11:51, then indexed the
  registration at **11:52:00 UTC**, 13 minutes after the transaction.
- **`activation_status: active`**, `rejection_reason: null`, `fetch_attempts: 0`.
- **Validation:** `SECURITY_REVIEW_GENERAL` `queued`, position 19, `routable: true`.

Raw output: [`raw/2026-11-29-miner-6231.json`](raw/2026-11-29-miner-6231.json).

**The intent's miner list** (`GET /engine/v1/intents/SECURITY_REVIEW_GENERAL`):
- The miner is listed as **38 of 38**, `compatible: true`, endpoint `/review`.
- The node reports "request builder: target needs the request builder" (`mapping: llm`): the node
  fills `target` from the buyer's question.

Raw output: [`raw/2026-11-29-miner-6231-intent-entry.json`](raw/2026-11-29-miner-6231-intent-entry.json).

## Paid asks through the node

We asked the node directly for this miner (`POST /engine/v1/ask/29112026`), the way a buyer
addresses one miner. Each ask was paid with x402 on Solana devnet, at $0.01 test USDC.

| Ask | Answer | Time | Receipt | Solana payment |
|---|---|---|---|---|
| `pkg:npm/minimist@1.2.5` | Needs changes, 1, `GHSA-XVCH-5GV4-984H` | 8.8 s | `0xbb9c70e6…` | [`3Q6saqQE…`](https://explorer.solana.com/tx/3Q6saqQEiAe5R3hbUNA2enHx9FuBt3K8RTUbahKkwxRmpW493dfk68L5T5tRzadTTTZgLa2PwzDc2jc3vzBhQB7e?cluster=devnet) |
| "Is lodash 4.17.15 on npm safe to use?" | Insecure, 5 OSV advisories | 11.7 s | `0xd55c100a…` | [`5g6aCNNx…`](https://explorer.solana.com/tx/5g6aCNNxSUSpev81RPNpbC86nR1JhpZ41HYSmSxbrk2rMmHpwoWVvbYdiURAWgdVEcyjncHUNM3Wx8aCtyyTxMsp?cluster=devnet) |
| `subprocess.run('ping -c 1 ' + …, shell=True)` | Insecure, 1, `CWE-78` | 8.1 s | `0x6d01cc83…` | [`4aN7gnYb…`](https://explorer.solana.com/tx/4aN7gnYbjvHy5BpaBbQRxVb6u34CMzYS6MhwgeJX4Ezj2DHRQBnc3RpqMMfPcGLhwqAM558zqvosbaHenP6poYif?cluster=devnet) |

- **All three were answered by our miner** (`miner_id 29112026`), and all three are correct.
- **Reconciled on-chain** (`bench/solana_reconcile.py`): 3 of 3 confirmed, $0.03 paid, no
  unrecorded payments.
- **Raw records:** `bench/out/nemotron/paid/`.
- **Timing:** an ask through the node takes 8 to 12 s, against 1 to 2 s for the miner alone. The
  difference is the node's request builder and payment settlement.

## Limits

- **Testnet.** The asks were ours, to show the full path works, and are not independent demand.
- **Rank isn't known yet.** The node scores a miner after validation. See the follow-up below.
- **The verdict choice for minimist 1.2.5.** The model chose "Needs changes" for a critical
  advisory. The grader counts both "Insecure" and "Needs changes" as vulnerable, but a stricter
  buyer might expect "Insecure" for a critical issue.

## Follow-up: validated (node API, 29 Nov 14:33 UTC)

`GET /api/miners/6231`, raw output in
[`raw/2026-11-29-miner-6231-validated.json`](raw/2026-11-29-miner-6231-validated.json):

- **Validation for `SECURITY_REVIEW_GENERAL`: `approved`,** on a graded basis, decided at 12:02:05
  UTC on the first attempt.
  - The node asked 5 questions; the miner answered 5.
  - 5 were graded, and **4 passed**.
- **Routable:** yes.
- **Requests served:** 11 (`GET /api/miners?limit=3000`).
- **Scored:** not yet. `scored: false` until the network's next scoring epoch includes it.

We can't see which 5 questions the node asked, or which one failed. We did not try to find out (rule 2).

## Follow-up: first network score, and first independent use (30 Nov, 07:27 UTC)

**Scored.** From the node API (`GET /api/miners/6231` and `GET /api/miners?limit=3000`):
- **Epoch 84, `SECURITY_REVIEW_GENERAL`: rank 9, score 0.088**, scored at 04:59 UTC, 30 Nov. That
  is the miner's first scored epoch.
- **Requests served:** 13.
- **For context, the same epoch as the node lists it:** rank 2 scored 0.1712, rank 3 0.1662,
  rank 4 0.1538 and rank 8 0.0904. Ranks 1 and 5 to 7 aren't in the node's miner listing for this
  intent.

Raw output: [`raw/2026-11-30-miner-6231.json`](raw/2026-11-30-miner-6231.json) and
[`raw/2026-11-30-epoch84-security-review-scores.json`](raw/2026-11-30-epoch84-security-review-scores.json).

We don't see how the score is computed, or which answers it graded. The network's evaluation layer
publishes it, and we did not look for its hidden questions (rule 2).

**First independent use.** **onchaindc** (Discord), who builds
[Nightshift](https://nightshift-telegraph.vercel.app/miners), a live explorer and terminal for the
Telegraph network, asked the miner a code-review question through Nightshift's paid flow on 30 Nov.
- His screenshot shows the answer "Answered by Nemotron Security Reviewer (AdversarialEval). Paid
  0.01 USDC": verdict secure, vulnerability count 0, for a configuration-generator snippet.
- He gave permission on Discord to mention and credit this.
- Nightshift's explorer page for the miner shows the same epoch-84 score as the node.
- We have his screenshot, not his receipt hash, so we don't claim the exact request beyond what it
  shows. Thank you, onchaindc.

**Epoch 85 (30 Nov, 07:35 UTC):** rank 10, score 0.0989, up from 0.088 in epoch 84. The node API
output is in [`raw/2026-11-30-miner-6231-epoch85.json`](raw/2026-11-30-miner-6231-epoch85.json),
and Nightshift's page for the miner shows the same figures.

**The independent purchases, verified (30 Nov, 09:00 UTC).** onchaindc shared his receipts.

| Purchase | Verification |
|---|---|
| #1, receipt `0x145bfa4a…3120865a` | **Verified on the node.** The settlement proof (base64, decoded) names miner `6231`, `SECURITY_REVIEW_GENERAL`, 10000 uusdc ($0.01), epoch 85, and payer `0x099df58b…6d59ad39`, which is not our wallet. The node's signal `0x094db730…c61685914` records the request (code from his own repository) and our miner's answer: "Secure", 0, model `nvidia/nemotron-3.5-bolt-e4b`. Raw, with his code trimmed: [`raw/2026-11-30-nightshift-purchase-signal.json`](raw/2026-11-30-nightshift-purchase-signal.json) |
| #2, receipt `0xe71f64f8…8575b2b5` | **Receipt hash and screenshot only.** The node looks answers up by signal hash, not receipt hash, and the signal hash for #2 wasn't shared. The screenshot shows "Insecure", 1 issue, **CWE-259**, for code that logs a private key's presence. |

**A possible error of ours, flagged:** logging sensitive information is usually **CWE-532**, and
CWE-259 means a hard-coded password. Without the code we can't tell whether the label is wrong. If
it is, the miner named the right problem with the wrong CWE id, and we report it as a weakness.

**Epoch 86 (30 Nov, 12:25 UTC):** rank 10, score 0.0916, scored at 10:14 UTC. It is the third
scored epoch in a row:
- epoch 84: rank 9, 0.088;
- epoch 85: rank 10, 0.0989;
- epoch 86: rank 10, 0.0916.

Status: active, validated (4 of 5), 13 requests served. Raw output:
[`raw/2026-11-30-miner-6231-epoch86.json`](raw/2026-11-30-miner-6231-epoch86.json).
