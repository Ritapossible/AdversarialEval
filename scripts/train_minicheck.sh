#!/usr/bin/env bash
# The single frozen MiniCheck run (eval/RULE-minicheck-registration.md). Kit defaults, no tuning.
#   PY=/path/to/venv/bin/python bash scripts/train_minicheck.sh
# Writes runs/SECURITY_REVIEW-minicheck/ (git-ignored): train.log, result.json, adapter/.
set -uo pipefail
ROOT=$(cd "$(dirname "$0")/.." && pwd)
PY=${PY:-python3}
RUN=$ROOT/runs/SECURITY_REVIEW-minicheck
[ -e "$RUN" ] && { echo "$RUN exists: this rule allows one run; move it aside only after a crash"; exit 2; }
mkdir -p "$RUN"
cp "$ROOT/data/public/security_review.train.jsonl" "$ROOT/data/validation/security_review.val.jsonl" \
   "$ROOT/data/test/security_review.test.jsonl" "$RUN/"
git -C "$ROOT" rev-parse HEAD > "$RUN/data_commit.txt"
cd "$ROOT/third_party/minicheck/kit"
"$PY" -m float_runtime.train_adapter --intent SECURITY_REVIEW \
  --data "$RUN/security_review.train.jsonl" --val-data "$RUN/security_review.val.jsonl" \
  --test-data "$RUN/security_review.test.jsonl" --out "$RUN" > "$RUN/train.log" 2>&1
echo "kit exit $?" >> "$RUN/train.log"
tail -3 "$RUN/train.log"
