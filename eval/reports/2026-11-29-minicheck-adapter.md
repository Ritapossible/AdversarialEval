# MiniCheck adapter: one frozen run, not registered (29 Nov 2026)

**Rule:** [`eval/RULE-minicheck-registration.md`](../RULE-minicheck-registration.md), committed in
`b547009` before training started. **Outcome: do not register.** Both conditions failed.

## Config

- **Kit:** `telegraph-wasm-baseline` @ `a2f02cd52bff4e2969d5db01658806a2daa22cf5`, unmodified
  (`scripts/setup_kit_minicheck.sh`, `scripts/train_minicheck.sh`).
- **Foundation:** `minicheck-deberta-v3-large-512-v1`, checked against its `SHA256SUMS`. Base
  `lytang/MiniCheck-DeBERTa-v3-Large` @ `2f2d01a5`.
- **Data at the rule's commit:**
  - train: 264 pairs (`data/public`);
  - validation: 87 pairs (`data/validation`);
  - test: 40 pairs (`data/test`, second use, disclosed in the rule).

  `tools/dedup.py` passed across all three sets: 391 prompts, no duplicates across sets.
- **Settings, the kit's defaults with no flags:**
  - rank 8, alpha 16, dropout 0.1, query/value;
  - lr 1e-4, weight decay 0.01;
  - 3 epochs, batch 1, grad accumulation 16;
  - seed 42, 512 tokens;
  - early stopping on validation loss.
- **Machine:** CPU, 4 cores. Training ran 09:26 to 10:52 UTC.
- **Kit dataset gate:** PASS. 99.6% unique negatives, length shortcut 55.5%, surface probe 54.9%,
  held-out leak 0%.

## Results

| Split | Accuracy | 95% CI (Wilson) | Rule needs |
|---|---|---|---|
| Validation, 87 pairs | **48.3%** (42 of 87) | 38.1 to 58.6% | the kit's gate: 65% |
| Independent test, 40 pairs | **60.0%** (24 of 40) | 44.6 to 73.7% | 70% (the network's floor) |
| by author: Fexx | 65% (13 of 20) | 43.3 to 81.9% | reported only |
| by author: Lino | 55% (11 of 20) | 34.2 to 74.2% | reported only |
| Length baseline on test | 50% | | |

**Kit log, per epoch:**

| Epoch | Train loss | Validation accuracy | Validation loss |
|---|---|---|---|
| 0 | 0.7210 | 47.1% | 0.7978 |
| 1 | 0.6928 | 48.3% | 0.7712 |
| 2 | 0.7001 | 48.3% | 0.7597 |

The kit's final gate ran on the test split: "accuracy 0.6000 is below --gate-min-acc 0.65"
(`result.json`, verdict FAIL).

**How the per-author split was computed.** The kit reports only the pooled test figure. We exported
a scoring-only copy of the adapter, which was never registered or published, and scored all 80
test texts with the kit's own `adapterexec`. The texts used the node's judgment template,
`### Task:\n{prompt}\n\n### Answer:\n{answer}`. The executor's pooled result was 24 of 40, the same
as the kit's, so the split is consistent with it.

## Reading

- **It learned little.** Validation stayed near chance for all three epochs, and train loss barely
  moved (0.72 to 0.70). The adapter beats the length baseline on the test set, 60% against 50%,
  but it is far from the 70% floor.
- **The old adapter did better on the same data.** It used the earlier ModernBERT foundation and
  scored 77.5% on these 40 test pairs on 24 Nov. The data is the same. The foundation, the kit
  defaults and the loss changed. Under this rule we don't tune to find out which change mattered.
- **As the rule says, there is no second run, no seed search and no change of settings.** The
  Kaggle executor (`deploy/kaggle/`) and the registration script (`tools/register_wasm.py`) are
  kept, tested, for a future adapter that passes a rule frozen in advance.

## What did happen on-chain

Nothing. No package was hosted, no bond was approved and nothing was registered.
