#!/usr/bin/env bash
# Local dress rehearsal of the node's remote check, on the current reference-aware foundation.
#
#   bash scripts/rehearse.sh [package.safetensors] [pairs.jsonl] [--limit N]
#   e.g. bash scripts/rehearse.sh evaluator/minicheck-ref/SECURITY_REVIEW.safetensors \
#          runs/SECURITY_REVIEW-minicheck-ref/security_review.val.jsonl --limit 15
#
# 1. starts the kit's reference executor (adapterexec, kit 702b82c) on the package, on the real
#    foundation and engine (scripts/setup_foundation_ref.sh),
# 2. tokenises the pairs as a validator does, reference included (tools/rehearse_batch.py),
# 3. sends them with the node's own client (tools/remotecheck → pkg/wasm/remote) in requests
#    of 15 pairs with the score identity, and reports the per-request verdict,
# 4. reports peak memory and time per request, which is what sizes the server.
#
# This proves the package, executor and identity echo work. It is NOT the node's result: the
# node uses other contributors' public pairs. Expect about 2.5 min per 15 pairs on 4 cores.
# (The Part 1 ModernBERT rehearsal is in git history at 1f452fb.)
set -euo pipefail
ROOT=$(cd "$(dirname "$0")/.." && pwd)
PKG=${1:-$ROOT/evaluator/minicheck-ref/SECURITY_REVIEW.safetensors}; [ $# -gt 0 ] && shift
DATA=$ROOT/runs/SECURITY_REVIEW-minicheck-ref/security_review.val.jsonl
if [ $# -gt 0 ] && [ "${1#--}" = "$1" ]; then DATA=$1; shift; fi
F=$ROOT/third_party/minicheck/foundation-ref
KIT=$ROOT/third_party/minicheck/kit
OUT=$ROOT/runs/rehearsal/$(basename "$PKG" .safetensors)-$(date -u +%Y%m%dT%H%M%SZ)
PORT=${PORT:-8088}
[ -f "$PKG" ] || { echo "no package at $PKG"; exit 2; }
bash "$ROOT/scripts/setup_foundation_ref.sh"
mkdir -p "$OUT" "$ROOT/runs/bin"
(cd "$KIT" && go build -o "$ROOT/runs/bin/adapterexec" ./cmd/adapterexec)
(cd "$ROOT/tools/remotecheck" && go build -o "$ROOT/runs/bin/remotecheck" .)
KECCAK=$(bash "$ROOT/deploy/package_hash.sh" "$PKG")

set -a; . <(sed "s#/opt/adversarialeval#$ROOT#" "$ROOT/deploy/adapterexec.env.example" | grep -v '^PACKAGE='); set +a
"$ROOT/runs/bin/adapterexec" --package "$PKG" --listen 127.0.0.1:$PORT > "$OUT/adapterexec.log" 2>&1 &
EXEC=$!
trap 'kill $EXEC 2>/dev/null' EXIT
for _ in $(seq 180); do grep -q listening "$OUT/adapterexec.log" && break; sleep 1; done
grep -q listening "$OUT/adapterexec.log" || { cat "$OUT/adapterexec.log"; exit 1; }

python3 "$ROOT/tools/rehearse_batch.py" "$DATA" --out "$OUT/batch.json" --add-reference "$@"
WASM_REMOTE_ALLOW_PRIVATE=true "$ROOT/runs/bin/remotecheck" --url http://127.0.0.1:$PORT \
  --batch "$OUT/batch.json" --adapter-hash "$KECCAK" --foundation-json "$F/foundation.json" \
  --out "$OUT/wasm_scores.json" | tee "$OUT/remotecheck.txt"
echo "executor peak RSS: $(awk '/VmHWM/{printf "%.2f GB", $2/1048576}' /proc/$EXEC/status)" | tee -a "$OUT/remotecheck.txt"
