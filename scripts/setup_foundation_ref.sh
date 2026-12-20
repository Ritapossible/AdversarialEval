#!/usr/bin/env bash
# The current (Part 2) evaluator stack: the official kit at its pinned commit and the
# reference-aware MiniCheck foundation it names, fetched and hash-checked by the kit's own
# scripts/download-foundation.sh (identity ec915083…, the SHA-256 of foundation.json).
#   bash scripts/setup_foundation_ref.sh                   # kit + foundation (executor, rehearsal)
#   bash scripts/setup_foundation_ref.sh --training-base   # + 1.7 GB PyTorch weights (training only)
# The Part 1 ModernBERT stack stays in scripts/setup_kit.sh, unchanged, so Part 1 runs reproduce.
set -euo pipefail
KIT_SHA=702b82c89e62d7811e9764179a8ab7d2333a083a
IDENTITY=ec915083f2861de46875bfafee1a9c93070d81d71a91cb22689a4adb4705b726
ROOT=$(cd "$(dirname "$0")/.." && pwd)
KIT=$ROOT/third_party/minicheck/kit
DEST=$ROOT/third_party/minicheck/foundation-ref
sum() { if command -v sha256sum >/dev/null 2>&1; then sha256sum "$@"; else shasum -a 256 "$@"; fi; }

mkdir -p "$ROOT/third_party/minicheck"
[ -d "$KIT/.git" ] || git clone -q https://github.com/telegraphprotocol/telegraph-wasm-baseline "$KIT"
git -C "$KIT" fetch -q origin "$KIT_SHA" 2>/dev/null || true
git -C "$KIT" checkout -q "$KIT_SHA"
[ "$(git -C "$KIT" rev-parse HEAD)" = "$KIT_SHA" ] || { echo "kit is not at $KIT_SHA" >&2; exit 1; }
echo "kit pinned at $KIT_SHA"

# Already downloaded and intact: skip the 1.7 GB fetch.
if [ -f "$DEST/SHA256SUMS" ] && (cd "$DEST" && sum -c --quiet SHA256SUMS) \
   && [ "$(sum "$DEST/foundation.json" | cut -d' ' -f1)" = "$IDENTITY" ] \
   && { [ "${1:-}" != "--training-base" ] || [ -f "$DEST/training-base/model.safetensors" ]; }; then
  echo "Foundation $IDENTITY already verified in $DEST/"
  exit 0
fi
bash "$KIT/scripts/download-foundation.sh" "$DEST" "$@"
