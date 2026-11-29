#!/usr/bin/env bash
# Clone the official kit at the MiniCheck commit and fetch the MiniCheck 512 foundation release.
#   bash scripts/setup_kit_minicheck.sh
# Kit: third_party/minicheck/kit · foundation: third_party/minicheck/foundation (both git-ignored).
# The older ModernBERT kit (scripts/setup_kit.sh) is kept for reproducing earlier runs.
set -euo pipefail
KIT_SHA=a2f02cd52bff4e2969d5db01658806a2daa22cf5
ROOT=$(cd "$(dirname "$0")/.." && pwd)
DIR=$ROOT/third_party/minicheck
mkdir -p "$DIR"
[ -d "$DIR/kit/.git" ] || git clone -q https://github.com/telegraphprotocol/telegraph-wasm-baseline "$DIR/kit"
git -C "$DIR/kit" fetch -q origin "$KIT_SHA" 2>/dev/null || true
git -C "$DIR/kit" checkout -q "$KIT_SHA"
echo "kit pinned at $KIT_SHA"
if [ -f "$DIR/foundation/SHA256SUMS" ] && (cd "$DIR/foundation" && sha256sum -c --quiet SHA256SUMS); then
  echo "foundation already present and checked"
else
  bash "$DIR/kit/scripts/download-foundation.sh" "$DIR/foundation"
fi
# Python: torch (CPU is fine), transformers==4.56.0, peft==0.18.0, accelerate==1.12.0,
# safetensors, sentencepiece, pyyaml. Go 1.25.7 builds the executor:
#   (cd "$DIR/kit" && CGO_ENABLED=1 go build -o ../adapterexec ./cmd/adapterexec)
