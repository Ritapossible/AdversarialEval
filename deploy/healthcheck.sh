#!/usr/bin/env bash
# Check a PUBLIC executor exactly as a validator would: the node's own client with its SSRF
# guard ON (no WASM_REMOTE_ALLOW_PRIVATE), 15 pairs (30 texts), identity echo checked. Run it
# from any machine with the repo, Go, Python and `tokenizers<1`, e.g. this repo's cloud session.
#   bash deploy/healthcheck.sh https://<EXEC_HOST>/ [pairs.jsonl]
#   PACKAGE=path/to/X.safetensors bash deploy/healthcheck.sh ...   # another registered package
set -euo pipefail
export PATH="/usr/local/go/bin:$PATH"   # setup_vm.sh installs Go here; login shells may not have it
URL=${1:?usage: healthcheck.sh <https-url> [pairs.jsonl]}
ROOT=$(cd "$(dirname "$0")/.." && pwd)
# Default package: the one the VM is set to serve (PACKAGE in adapterexec.env.example), and pairs
# of that package's intent (its file name is the intent, e.g. VULNERABILITY_TRIAGE.safetensors).
PKG=${PACKAGE:-$(sed -n 's#^PACKAGE=/opt/adversarialeval/#'"$ROOT"'/#p' "$ROOT/deploy/adapterexec.env.example")}
STEM=$(basename "$PKG" .safetensors | tr '[:upper:]' '[:lower:]')
DATA=${2:-$ROOT/data/validation/$STEM.val.jsonl}
OUT=$(mktemp -d)
case "$URL" in https://*) ;; *) echo "validators need https://"; exit 2 ;; esac
bash "$ROOT/scripts/setup_foundation_ref.sh" >/dev/null
KECCAK=$(bash "$ROOT/deploy/package_hash.sh" "$PKG")
(cd "$ROOT/tools/remotecheck" && go build -o "$OUT/remotecheck" .)
python3 "$ROOT/tools/rehearse_batch.py" "$DATA" --out "$OUT/batch.json" --limit 15 --add-reference
"$OUT/remotecheck" --url "$URL" --batch "$OUT/batch.json" --adapter-hash "$KECCAK" \
  --foundation-json "$ROOT/third_party/minicheck/foundation-ref/foundation.json"
