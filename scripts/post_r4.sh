#!/usr/bin/env bash
# After the r4 run: export twice (byte-identical), package, then produce the evidence for
# eval/RULE-vt-adapter-r4.md conditions 2-5. Float scores: eval/fscore_lora.py. Executor: scripts/rehearse.sh.
set -euo pipefail
ROOT=$(cd "$(dirname "$0")/.." && pwd)
RUN=$ROOT/runs/VULNERABILITY_TRIAGE-r4
KIT=$ROOT/third_party/minicheck/kit
PKGDIR=$ROOT/evaluator/vt-judge-r4
POOL=${POOL:-/tmp/claude-0/s/583257003199/scratchpad/vt4}   # private pool samples, never committed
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
P=$PKGDIR/VULNERABILITY_TRIAGE.safetensors
echo "== float: r4 and champion on the r4 test, r4 on the r3 test and the pool samples"
python3 "$ROOT/eval/fscore_lora.py" --pkg "$P" "$ROOT/runs/champion-1439/VULNERABILITY_TRIAGE.safetensors" \
   --data "$ROOT/data/test/vulnerability_triage_r4.test.jsonl" --out "$RUN/float_r4test.json" 2>&1 | grep -v -i "warn\|deprecat"
python3 "$ROOT/eval/fscore_lora.py" --pkg "$P" --data "$ROOT/data/test/vulnerability_triage_r3.test.jsonl" \
   "$POOL/p21-60.jsonl" "$POOL/p25-60.jsonl" --out "$RUN/float_other.json" 2>&1 | grep -v -i "warn\|deprecat"
echo "== executor twice on the first 15 r4 test pairs"
for n in 1 2; do bash "$ROOT/scripts/rehearse.sh" "$P" "$ROOT/data/test/vulnerability_triage_r4.test.jsonl" --limit 15 2>&1 | grep -E "request|total|RSS"; done
