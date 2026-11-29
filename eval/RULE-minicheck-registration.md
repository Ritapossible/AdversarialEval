# Rule: MiniCheck adapter and registration (frozen 2026-11-29, before training)

This rule is committed before the adapter is trained. Nothing in it is changed after training
starts. It replaces the 28 Nov "not registered" decision in `eval/RULE-registration.md`, for the
reasons below, and it does not change any earlier result.

## Why the decision changed

- **The network changed its model.** On 28 Nov Telegraph moved evaluator adapters to a new shared
  foundation, `minicheck-deberta-v3-large-512-v1` (kit `telegraph-wasm-baseline` `a2f02cd`).
  Every older ModernBERT adapter, ours included, is incompatible, so there is no current champion
  for `SECURITY_REVIEW`.
- **The cost fell.** The docs say the runnable endpoint is only called until a registration
  leaves `pending`, so a free, temporary host (a Kaggle notebook) is enough. No paid server is
  needed. The $5 test-USDC bond is refundable and never slashed.
- **The old candidate is gone.** The 77.5% adapter was a ModernBERT adapter and can't be
  registered on the new foundation. This rule trains a new one.

## The candidate (one run, no tuning)

- **Kit:** `telegraphprotocol/telegraph-wasm-baseline` @ `a2f02cd52bff4e2969d5db01658806a2daa22cf5`,
  unmodified, fetched by `scripts/setup_kit_minicheck.sh`.
- **Foundation:** the official release `minicheck-deberta-v3-large-512-v1`, checked against its
  `SHA256SUMS` (manifest sha256 `675c4647469e021e184631ad5bf2b68ca518fcdc192100eee439a420a757300c`).
- **Data:** the public train set (264 pairs, `data/public/security_review.train.jsonl`) and the
  validation set (87 pairs, `data/validation/security_review.val.jsonl`), as committed at this
  rule's commit. The kit's dataset gate passed on 29 Nov: 99.6% unique negatives, 55.5% length
  shortcut, 0.0% held-out leak.
- **Settings:** the kit's defaults (rank 8, alpha 16, query/value, lr 1e-4, 3 epochs, seed 42,
  512 tokens), with no extra flags. CPU training.
- **One run.** No second run, no seed search, no choice between runs. If the run crashes for a
  technical reason (out of memory, a lost machine), it is repeated with the same settings and the
  crash is reported.
- **Test set, second use, disclosed.** The 40 independent test pairs (`data/test/`, Fexx and Lino)
  were scored once on 24 Nov with the old adapter, so we have seen them. They are passed to the
  kit as `--test-data` and scored once, in the same run. No setting above depends on them.

## When to register

Register if, and only if, **both** hold:
1. the kit's own evaluation gate passes on the validation set (its defaults: at least 65%
   pairwise accuracy and at least 10 points over the length baseline);
2. pairwise accuracy on the 40 test pairs is **at least 70%**, the network's own floor for the
   remote check.

Otherwise: no registration. The result is reported either way, in
`eval/reports/2026-11-29-minicheck-adapter.md`, with validation and test accuracy, the per-author
test split, and the length baseline.

Our old 80% bar was set for the ModernBERT adapter. The network now judges adapters by its own
70% check and hidden rounds, and we apply the network's floor to a set it has never seen.

## How it is registered

1. Export once with the kit's `tools/minicheck/export_adapter.py --class judgment
   --intent SECURITY_REVIEW --max-tokens 512`, and archive those exact bytes. (Export isn't
   deterministic, so it is never repeated.)
2. Commit the package to this repository and host it at its GitHub raw URL at that commit, so the
   bytes, and their keccak256, can't change.
3. Serve it with the kit's own `adapterexec` in a Kaggle notebook (`deploy/kaggle/`), behind a
   Cloudflare quick tunnel. Check `/runnable` and the identity echo through the public URL before
   registering.
4. Approve the $5 bond (open-mint test USDC `0xcc194e1a843B658526D0D5C431f670028582Ae17`) and call
   `registerWasm` on the Diamond `0x72a70e949362670Bf8bceAd24eFC5b8f950aa08b` (Sepolia), signed
   locally with the burner. Keep the notebook running until the registration leaves `pending`.
5. Paste the node API output for the registration into `eval/reports/`. No status is claimed
   without it.
