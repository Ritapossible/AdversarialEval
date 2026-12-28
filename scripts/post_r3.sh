#!/usr/bin/env bash
# After the r3 run: export twice (must be byte-identical), package, then score with the reference
# executor on the r3 test and on r2's test, twice on the first 15 pairs for the identity check.
# Conditions are in eval/RULE-vt-adapter-r3.md; this script only produces the evidence.
set -euo pipefail
ROOT=$(cd "$(dirname "$0")/.." && pwd)
RUN=$ROOT/runs/VULNERABILITY_TRIAGE-r3
KIT=$ROOT/third_party/minicheck/kit
PKGDIR=$ROOT/evaluator/vt-judge-r3
grep -q "kit exit 0" "$RUN/train.log" || { echo "training has not passed (see $RUN/train.log)"; exit 1; }
mkdir -p "$PKGDIR"
for n in 1 2; do
  (cd "$KIT" && python3 tools/minicheck/export_adapter.py --peft "$RUN/adapter" --intent VULNERABILITY_TRIAGE \
     --class judgment --manifest ../foundation-ref/foundation.json --max-tokens 512 --out "$RUN/export$n.safetensors" | tail -1)
done
A=$(sha256sum "$RUN/export1.safetensors" | cut -d' ' -f1); B=$(sha256sum "$RUN/export2.safetensors" | cut -d' ' -f1)
echo "export sha256: $A / $B"; [ "$A" = "$B" ] || { echo "exports differ"; exit 1; }
cp "$RUN/export1.safetensors" "$PKGDIR/VULNERABILITY_TRIAGE.safetensors"
K=$(python3 -c "import sys;from Crypto.Hash import keccak;k=keccak.new(digest_bits=256);k.update(open(sys.argv[1],'rb').read());print(k.hexdigest())" "$PKGDIR/VULNERABILITY_TRIAGE.safetensors")
printf "keccak256 0x%s  (public-constant: the registered adapter hash)\nsha256 %s\n" "$K" "$A" > "$PKGDIR/HASHES.txt"
cat "$PKGDIR/HASHES.txt"
(cd "$ROOT/third_party/minicheck" && ./adapterbuild-ref lora --intent VULNERABILITY_TRIAGE --package "$PKGDIR/VULNERABILITY_TRIAGE.safetensors" \
   --foundation foundation-ref/foundation.json 2>&1 | tail -1) || true
echo "== r3 on the r3 test"; bash "$ROOT/scripts/rehearse.sh" "$PKGDIR/VULNERABILITY_TRIAGE.safetensors" "$ROOT/data/test/vulnerability_triage_r3.test.jsonl" 2>&1 | grep -E "request|total|RSS"
echo "== r3 on r2's test"; bash "$ROOT/scripts/rehearse.sh" "$PKGDIR/VULNERABILITY_TRIAGE.safetensors" "$ROOT/data/test/vulnerability_triage.test.jsonl" 2>&1 | grep -E "request|total|RSS"
echo "== identity: first 15 r3 test pairs again"; bash "$ROOT/scripts/rehearse.sh" "$PKGDIR/VULNERABILITY_TRIAGE.safetensors" "$ROOT/data/test/vulnerability_triage_r3.test.jsonl" --limit 15 2>&1 | grep -E "request|total"
