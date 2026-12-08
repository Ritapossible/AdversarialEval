# Reference-aware MiniCheck adapter for SECURITY_REVIEW (7 Dec 2026)

**Rule:** [`eval/RULE-minicheck-ref-registration.md`](../RULE-minicheck-ref-registration.md),
frozen in `64d4c66` before training; amendment 1 (`0b1dda1`) made during training, before any
result. **Outcome: passes the rule (Telegraph's kit gate). Ready to register; not registered yet.**

## Config

- Kit `telegraph-wasm-baseline` @ `702b82c89e62d7811e9764179a8ab7d2333a083a`, unmodified.
- Foundation `minicheck-deberta-v3-large-512-with-ref-v1-with-training-base`, identity
  `ec915083f2861de46875bfafee1a9c93070d81d71a91cb22689a4adb4705b726`, hash-checked by the kit.
- Data: 264 train, 87 validation, 40 test pairs (committed sets), each given a reference by
  `tools/add_reference.py` (verdict, issue count and cited ids of the chosen answer).
- Kit defaults: rank 8, alpha 16, query/value, lr 1e-4, 3 epochs, batch 1 x 16, seed 42, 512 tokens.
- CPU, 4 cores. The first attempt was stopped by the session's 30-minute background limit after
  epoch 0 (log: `evaluator/minicheck-ref/train-crash1.log`); repeated with the same settings, as
  the rule says. The repeat reproduced epoch 0 exactly (loss 0.2316 at step 10, accuracy 87.36%).

## Results

| Split | Accuracy | Notes |
|---|---|---|
| Validation, 87 pairs | 87.4%, 87.4%, 86.2% (epochs 0 to 2) | best validation loss at epoch 2 (0.2389), saved |
| Independent test, 40 pairs | **97.5% (39 of 40)** | third use of this set, disclosed in the rule |
| Length baseline (test) | 50% | |
| Kit verdict | **PASS** | `evaluator/minicheck-ref/result.json` |

**Caveat.** The kit warned that a word-overlap rule picking the answer closest to the reference is
right on 93.2% of our training pairs. Our references are built from the chosen answer, so these
scores partly measure "agrees with the reference". On the node, references are written by pool
contributors; the hidden round is the real test. The current champion (registration 1059) won
20 of 28 against the foundation's 15 of 28; a new adapter must beat 1059 by 2 pairs.

## Package

- `evaluator/minicheck-ref/SECURITY_REVIEW.safetensors`, 3,162,928 bytes, lora-v2, class
  `judgment`, rank 8, alpha 16, targets `attn.query`, `attn.value`.
- keccak256 `0xa5220ae546d6daebb6dff9909294cb2363622182998f28d9f0b568ec0eab1ecb`
  (the hash to register; the executor reports the same), sha256 `757258fc…5bf08a0`.
- Hosted at `https://raw.githubusercontent.com/Ritapossible/AdversarialEval/3d4bf1a51519cb450924f21b0cae929cda83ebf1/evaluator/minicheck-ref/SECURITY_REVIEW.safetensors`:
  200, no redirect, keccak256 re-checked on the downloaded bytes.

## Checks

- **Kit `adapterbuild lora --score` refused before scoring:** "class judgment, the intent needs
  hybrid". The kit's offline catalog (`pkg/scoring/catalog/compiled_class.go`) lists
  `SECURITY_REVIEW` as hybrid, but the live node says `class: judgment` and
  `tested_as: judgment` (`GET /engine/v1/intents/SECURITY_REVIEW_GENERAL`), and the champion
  package 1059 declares `class: judgment`. The kit README says hybrid intents are not covered by
  this kit. We did not modify the kit; we ran the equivalent check with its executor below.
- **Kit `adapterexec`, locally:** loads the package as intent `SECURITY_REVIEW`, class judgment,
  the keccak256 above, foundation `ec915083…`. A validator-shaped batch of our own 15 test pairs
  (30 texts) scored **bit-identically twice**, 14 of 15 pairs in the right order, **230 s** per
  batch on 4 CPU cores (`bench/runnable_check.py`). No node-sent text was used.

## Hosting

- Hugging Face Docker Space: refused, 402 (Docker Spaces now need PRO).
- A tunnel from this session: not permitted here.
- Ready: `deploy/hf-space/` (with PRO) and `deploy/kaggle/adversarialeval-executor.ipynb`
  (the owner's Kaggle account, free).

Registration is signed by the owner on `site/register-evaluator.html` (dry-run `eth_call` first).
No status is claimed until the node API shows it.

## Hosted runnable check (8 Dec, before registration)

Kaggle CPU notebook (`deploy/kaggle/adversarialeval-executor.ipynb` @ e4bc477), unmodified
`adapterexec` on 8080, keep-alive relay on 8081, ngrok. ngrok closes a request after 5 minutes
without data; before the relay, 20 texts passed in 195 s and 30 texts were cut at 300 s
(ERR_NGROK_3004). Through the relay, `bench/runnable_check.py` on the public URL
`https://antiques-freely-hydrogen.ngrok-free.dev/runnable` (15 of our own test pairs, 30 texts):

    run 1: 275.6 s, 14 of 15 pairs in the right order
    run 2: 275.4 s, 14 of 15 pairs in the right order
    bit-identical across runs: True

The notebook's own probe through the same URL echoes foundation `ec915083…b726` and adapter
`0xa5220ae5…1ecb`. These are our checks, not the node's; the node's result is recorded after it runs.

## Registration (8 Dec)

Signed by the owner's wallet in the browser (`site/register-evaluator.html`); no key left the wallet.
Dry run: "registration id would be 1277". Sepolia receipt (public RPC, `eth_getTransactionReceipt`):

    tx     0x16a070837013ce5c70138c7cdf397f0ff0999b49fffc2519cca57bbdd94d8973
    status 0x1, block 12294399, 5 logs
    from   0x31cf659edcdd1a6bf98302cba5e7cea8dc143095
    to     0x72a70e949362670bf8bcead24efc5b8f950aa08b (Diamond)

Later dry runs on the same page revert with "duplicate wasm hash", as expected once registered.
Node status (`/api/wasm/1277`) at 08:53 UTC: not found yet. At 08:59 UTC the node listed it:

```json
{"wasm":{"registration_id":1277,"author_address":"0x31cf659edcdd1a6bf98302cba5e7cea8dc143095","intent_id":"SECURITY_REVIEW","wasm_url":"https://raw.githubusercontent.com/Ritapossible/AdversarialEval/3d4bf1a51519cb450924f21b0cae929cda83ebf1/evaluator/minicheck-ref/SECURITY_REVIEW.safetensors","wasm_runnable_url":"https://antiques-freely-hydrogen.ngrok-free.dev/runnable","wasm_hash":"a5220ae546d6daebb6dff9909294cb2363622182998f28d9f0b568ec0eab1ecb","activation_status":"pending","stage":"registered_eligible","bond_amount":0,"is_champion":false,"eval_score":null,"registered_at":"2026-12-08T08:59:16Z","updated_at":"2026-12-08T08:59:16Z"}}
```

At 09:16 UTC the node moved it to `awaiting_compatible_material`:

    "decision": "awaiting_material",
    "reason": "awaiting_compatible_material: awaiting_seed_epoch: no confirmed epoch recorded
               after the registration (2026-12-08T08:59:16Z)"

Unchanged at 10:14, 10:42 and 11:15 UTC. Other registrations from 07:16 to 07:29 UTC were waiting at
the same step, so the wait is the network's, not this adapter's.

**Hosting.** The editor session serving the runnable stopped once (owner's phone at 7% battery):
the link was offline from about 11:05 to 11:22 UTC (ngrok `ERR_NGROK_3200`), while the node was still
waiting for its epoch, so no check was missed. It was restarted as a saved Kaggle version, which
runs server-side; the same fixed ngrok URL answered again at 11:22:58 UTC with the expected score.

**Submission.** The owner submitted this evaluator in Track 2 on Anjoman on 8 Dec (about 11:10 UTC).

The node's validation result (remote 30-text check, then the hidden round) is pasted here if it
runs before the submission deadline; the repository is not changed after the deadline.
