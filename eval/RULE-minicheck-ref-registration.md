# Rule: reference-aware MiniCheck adapter and registration (frozen 2026-12-07, before training)

Committed before the adapter is trained. Nothing here changes after training starts. It does not
change any earlier result.

## Why a new attempt

- On 5 Dec Telegraph moved evaluators to a fine-tuned MiniCheck that judges an answer against a
  reference answer (`minicheck-deberta-v3-large-512-with-ref-v1-with-training-base`, foundation
  `ec915083f2861de46875bfafee1a9c93070d81d71a91cb22689a4adb4705b726`, kit
  `telegraph-wasm-baseline` @ `702b82c`). Our 29 Nov adapter (foundation `675c4647…`) no longer fits.
- The node now shows a `SECURITY_REVIEW` champion: registration 1059, 20 of 28 hidden pairs against
  the foundation's own 15 of 28. A new adapter must beat that champion by 2 pairs.

## The candidate (one run, no tuning)

- **Kit:** `telegraphprotocol/telegraph-wasm-baseline` @ `702b82c`, unmodified.
- **Foundation:** the official release above, fetched and hash-checked by the kit's
  `scripts/download-foundation.sh foundation-ref --training-base`.
- **Data:** the committed public train (264), validation (87) and test (40) pairs, each given a
  reference answer by `tools/add_reference.py`. The reference is built from the chosen answer by
  one fixed rule, with no model and no hand edits: the verdict, the issue count, and the advisory
  and CWE ids the chosen answer cites.
- **Settings:** the kit's defaults, no extra flags, seed 42. CPU training.
- **One run.** A crash for a technical reason (memory, a lost machine) is repeated with the same
  settings and reported.
- **Test set, third use, disclosed.** The 40 independent test pairs were scored on 24 Nov and
  29 Nov, so we have seen them. They are passed as `--test-data` and scored once. No setting
  depends on them.

## When to register

Register if, and only if, both hold:
1. the kit's evaluation gate passes on the validation set (its defaults);
2. pairwise accuracy on the 40 test pairs is at least 70%.

Otherwise, no registration. The result is reported either way in
`eval/reports/2026-12-07-minicheck-ref-adapter.md`. Passing this rule does not mean the network
will accept the adapter: it must still beat the champion on hidden pairs.

## How it is registered

The owner registers from her own wallet (keys stay in her wallet; nothing is signed here). The
package is committed and hosted at its GitHub raw URL at that commit. The runnable endpoint is the
kit's own `adapterexec`, served for as long as validation needs it. No status is claimed without
the node API output pasted into `eval/reports/`.

## Amendment 1 (2026-12-07 19:40 UTC, during training, before any validation or test result)

The owner asked that our own rules may be relaxed so the adapter can be registered, while
Telegraph's rules are followed in full. The bond is refundable and never slashed, and the network
decides acceptance on hidden pairs, so our extra test bar adds no protection to anyone.

- **Register if the kit's own evaluation gate passes** (Telegraph's official local check), and the
  package passes `adapterbuild lora --score` and the runnable endpoint answers a full batch.
- Our 70% test-set condition is dropped as a condition. The test score is still reported.
- Everything else above is unchanged: one run, kit defaults, the fixed reference rule.
