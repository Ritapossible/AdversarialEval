#!/usr/bin/env python3
"""Tokenise preference pairs exactly as a validator does, for a local remote-check rehearsal.

Renders each answer the way the node does and encodes it with the foundation's pinned
tokenizer.json, special tokens included, truncated to 512 tokens. Writes one JSON file that
tools/remotecheck sends to an executor.

Two foundations are supported:
  ref     (default) the current reference-aware MiniCheck, third_party/minicheck/foundation-ref
          (scripts/setup_foundation_ref.sh). Rows with a `truth` reference render as
          "### Task / ### Reference / ### Answer" with the node's 400 and 700 character cuts;
          rows without one fall back to the two-part input, as the node does. --add-reference
          gives rows the fixed-rule reference from tools/add_reference.py.
  legacy  the Part 1 ModernBERT foundation, third_party/foundation (scripts/setup_kit.sh).

    python tools/rehearse_batch.py data/validation/security_review.val.jsonl \
        --out runs/rehearsal/batch.json [--limit 15] [--add-reference]
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import ROOT, read_jsonl, render, row_id  # noqa: E402

TOKENIZERS = {
    "ref": (ROOT / "third_party" / "minicheck" / "foundation-ref" / "tokenizer.json",
            "8bfb874b90f3b3ea9481289bf351eef77462f0935f526ea107f53789708cc5d4",
            "scripts/setup_foundation_ref.sh"),
    "legacy": (ROOT / "third_party" / "foundation" / "tokenizer.json",
               "67bc76f8b9386efba1a761c1c8e5ad439fd0eaf1c2826e9dd1a205c7af4dc456",
               "scripts/setup_kit.sh --tokenizer"),
}
MAX_TOKENS = 512
# The node's RenderForJudgmentWithRef (kit float_runtime/train_adapter.py): the question is cut to
# 400 characters and the reference to 700, the answer never; a blank reference (Go TrimSpace)
# gives the two-part input.
PROMPT_CUT, REFERENCE_CUT = 400, 700
_GO_SPACE = frozenset("\t\n\v\f\r \u0085\u00a0\u1680\u2028\u2029\u202f\u205f\u3000"
                      + "".join(chr(c) for c in range(0x2000, 0x200B)))


def render_with_ref(prompt: str, reference: str, answer: str) -> str:
    reference = reference or ""
    if all(ch in _GO_SPACE for ch in reference):
        return render(prompt, answer)
    return (f"### Task:\n{prompt[:PROMPT_CUT]}\n\n### Reference:\n{reference[:REFERENCE_CUT]}"
            f"\n\n### Answer:\n{answer}")


def main(argv=None) -> int:
    import tokenizers
    from tokenizers import Tokenizer

    if not tokenizers.__version__.startswith("0."):   # 1.x renamed the padding/truncation API
        raise SystemExit(f"needs tokenizers<1 (have {tokenizers.__version__}): pip install 'tokenizers<1'")

    ap = argparse.ArgumentParser()
    ap.add_argument("data")
    ap.add_argument("--out", required=True)
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--foundation", choices=sorted(TOKENIZERS), default="ref")
    ap.add_argument("--add-reference", action="store_true",
                    help="give rows without `truth` the fixed-rule reference (tools/add_reference.py)")
    a = ap.parse_args(argv)
    path, sha, setup = TOKENIZERS[a.foundation]
    if not path.is_file() or hashlib.sha256(path.read_bytes()).hexdigest() != sha:
        raise SystemExit(f"{path} is missing or not the {a.foundation} foundation's tokenizer; run {setup}")
    tok = Tokenizer.from_file(str(path))
    tok.no_padding()
    tok.enable_truncation(MAX_TOKENS)
    pairs, truncated, with_ref = [], 0, 0
    for _, r in read_jsonl(Path(a.data)):
        ref = r.get("truth") or ""
        if not ref and a.add_reference:
            from add_reference import reference
            ref = reference(r["chosen"])
        if a.foundation == "legacy":
            ref = ""
        with_ref += bool(ref.strip())
        ids = []
        for ans in (r["chosen"], r["rejected"]):
            enc = tok.encode(render_with_ref(r["prompt"], ref, ans))
            truncated += bool(enc.overflowing)
            ids.append(enc.ids)
        pairs.append({"row_id": row_id(r["prompt"], r["chosen"], r["rejected"]), "chosen": ids[0], "rejected": ids[1]})
        if a.limit and len(pairs) >= a.limit:
            break
    Path(a.out).parent.mkdir(parents=True, exist_ok=True)
    Path(a.out).write_text(json.dumps({"source": a.data, "foundation": a.foundation, "pairs": pairs}) + "\n")
    print(f"wrote {len(pairs)} pairs ({a.foundation} foundation, {with_ref} with a reference) to {a.out}; "
          f"{truncated} texts truncated at {MAX_TOKENS}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
