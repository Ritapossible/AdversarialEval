#!/usr/bin/env python3
"""Check a Part 2 pool batch against the node's published row rules and our own gates.

Node rules (anjoman.ai/docs/scoring/contribute-evaluation-data, read 2026-12-20):
  - preference_pair needs non-empty prompt, truth, chosen, rejected; chosen != rejected and
    truth != rejected (identical_answers); intent_id must match the upload intent
  - prompt 16..16,000 characters; truth, chosen, rejected 8..32,000; a row at most 64 KiB;
    lengths count characters after normalisation (Unicode NFC, whitespace collapsed)
  - near_duplicate: a prompt 85% or more similar to another question is rejected
  - duplicate_case: the same normalised prompt as a row already in the pool
  - the judge reads only the first 400 characters of prompt and 700 of truth
  - source_kind llm/synthetic/generated/model forces provenance "unverified"
Our gates on top:
  - every row has an https source_url and a sidecar meta with fetch time and sha256 (provenance)
  - prompts < 85% similar to each other AND to every prompt we publish (data/, any split)
  - no CVE id or prompt shared with anything tracked in the repository (hidden half stays hidden)
  - rendered row (Task / Reference / Answer, as the node renders it) fits in 512 tokens, so the
    decisive fact is inside the window (CLAUDE.md rule 6); checked with the foundation tokenizer
  - the decisive fact sits in the first 400 characters of each answer
  - length can't tell the answers apart: ratio <= 1.25, and 'pick the longer (or shorter)' at most
    65% with ties as half (the official kit's measure)
  - flaw kinds and prompt templates are balanced (none above 40% of the batch)

    python tools/material/check_batch.py data/private/p2/<file>.pool.jsonl [--intent X]
Exit 1 on any failure; prints a summary either way.
"""
from __future__ import annotations

import argparse
import difflib
import json
import re
import subprocess
import sys
import unicodedata
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools"))
from common import row_id  # noqa: E402

CVE = re.compile(r"CVE-\d{4}-\d{4,7}")
BAD_KINDS = {"llm", "synthetic", "generated", "model"}


def norm(s: str) -> str:
    return " ".join(unicodedata.normalize("NFC", s).split())


def similar(a: str, b: str) -> float:
    m = difflib.SequenceMatcher(None, a, b, autojunk=False)
    if m.real_quick_ratio() < 0.85 or m.quick_ratio() < 0.85:
        return 0.0
    return m.ratio()


def published_prompts() -> list[str]:
    out = []
    for p in (ROOT / "data").rglob("*.jsonl"):
        if "private" in p.parts:
            continue
        for line in p.read_text(encoding="utf-8").splitlines():
            if line.strip():
                r = json.loads(line)
                if isinstance(r.get("prompt"), str):
                    out.append(norm(r["prompt"]))
    return out


def tracked_ids() -> set[str] | None:
    """CVE ids in the files git tracks here; None outside a git checkout (e.g. a reviewer's copy)."""
    try:
        files = subprocess.run(["git", "ls-files", "-z"], cwd=ROOT, capture_output=True, check=True).stdout.split(b"\0")
    except (OSError, subprocess.CalledProcessError):
        return None
    ids: set[str] = set()
    for f in files:
        p = ROOT / f.decode()
        if f and p.is_file() and p.stat().st_size < 20_000_000:
            ids.update(CVE.findall(p.read_text(errors="ignore")))
    return ids


def token_lengths(rows: list[dict]) -> list[int] | None:
    sys.path.insert(0, str(ROOT / "tools"))
    try:
        import rehearse_batch as rb
        from tokenizers import Tokenizer
    except ImportError:
        return None
    path, _, _ = rb.TOKENIZERS["ref"]
    if not path.is_file():
        return None
    tok = Tokenizer.from_file(str(path))
    tok.no_truncation()
    return [max(len(tok.encode(rb.render_with_ref(r["prompt"], r["truth"], r[s])).ids) for s in ("chosen", "rejected"))
            for r in rows]


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("file")
    ap.add_argument("--intent")
    ap.add_argument("--skip-public", action="store_true", help="skip the slow comparison with published prompts")
    a = ap.parse_args(argv)
    path = Path(a.file)
    rows = [json.loads(l) for l in path.read_text(encoding="utf-8").splitlines() if l.strip()]
    meta_path = path.with_name(path.name.replace(".pool.jsonl", ".pool.meta.jsonl"))
    metas = {m["row_id"]: m for m in map(json.loads, meta_path.read_text().splitlines())} if meta_path.exists() else {}
    intent = a.intent or (rows[0].get("intent_id") if rows else None)
    fail: list[str] = []
    bad = lambda n, msg: fail.append(f"row {n}: {msg}")  # noqa: E731

    for n, r in enumerate(rows, 1):
        line = json.dumps(r, ensure_ascii=False)
        if len(line.encode()) > 64 * 1024:
            bad(n, "row over 64 KiB")
        if r.get("label_kind") != "preference_pair":
            bad(n, f"label_kind {r.get('label_kind')}")
        if r.get("intent_id") != intent:
            bad(n, "intent_id mismatch")
        for k, lo, hi in (("prompt", 16, 16000), ("truth", 8, 32000), ("chosen", 8, 32000), ("rejected", 8, 32000)):
            v = norm(r.get(k) or "")
            if not lo <= len(v) <= hi:
                bad(n, f"{k} length {len(v)} outside {lo}..{hi}")
        if norm(r["chosen"]) == norm(r["rejected"]) or norm(r["truth"]) == norm(r["rejected"]):
            bad(n, "identical_answers")
        if len(r["prompt"]) > 400:
            bad(n, f"prompt {len(r['prompt'])} chars: the judge reads only 400")
        if len(r["truth"]) > 700:
            bad(n, f"truth {len(r['truth'])} chars: the judge reads only 700")
        prov = r.get("provenance") or {}
        if not str(prov.get("source_url", "")).startswith("https://"):
            bad(n, "no https source_url")
        if prov.get("source_kind") in BAD_KINDS:
            bad(n, f"source_kind {prov.get('source_kind')} makes the row unverified")
        m = metas.get(row_id(r["prompt"], r["chosen"], r["rejected"]))
        if not m:
            bad(n, "no sidecar meta")
        elif not all(s.get("fetched_at") and s.get("sha256") for s in m.get("sources", [])) or not m.get("sources"):
            bad(n, "meta lacks fetch time or sha256")
        elif m.get("decisive_fact") is None:
            bad(n, "meta lacks the decisive fact")
        diff_at = next((i for i, (x, y) in enumerate(zip(r["chosen"], r["rejected"])) if x != y),
                       min(len(r["chosen"]), len(r["rejected"])))
        if diff_at > 400:
            bad(n, f"chosen and rejected first differ at character {diff_at}, too late in the answer")

    prompts = [norm(r["prompt"]) for r in rows]
    if len(set(prompts)) != len(prompts):
        fail.append("duplicate prompts inside the batch (duplicate_case)")
    worst = 0.0
    for i in range(len(prompts)):
        for j in range(i + 1, len(prompts)):
            s = similar(prompts[i], prompts[j])
            worst = max(worst, s)
            if s >= 0.85:
                fail.append(f"rows {i + 1} and {j + 1}: prompts {s:.0%} similar (near_duplicate)")
    pub_worst = 0.0
    if not a.skip_public:
        pub = published_prompts()
        for i, p in enumerate(prompts):
            for q in pub:
                s = similar(p, q)
                pub_worst = max(pub_worst, s)
                if s >= 0.85:
                    fail.append(f"row {i + 1}: prompt {s:.0%} similar to a published prompt")
        tracked = tracked_ids()
        if tracked is None:
            print("note: not a git checkout, so the check against CVE ids in published files was skipped")
        shared = {c for r in rows for c in CVE.findall(r["prompt"])} & (tracked or set())
        if shared:
            fail.append(f"CVE ids also in tracked files: {sorted(shared)[:5]}")

    ratio = [max(len(r["chosen"]), len(r["rejected"])) / max(1, min(len(r["chosen"]), len(r["rejected"]))) for r in rows]
    # Length tell, measured the way the official kit's dataset gate does: a rule that picks the
    # longer (or the shorter) answer, ties counted as half, must stay at or under 65%.
    longer = sum(len(r["chosen"]) > len(r["rejected"]) for r in rows)
    shorter = sum(len(r["chosen"]) < len(r["rejected"]) for r in rows)
    ties = len(rows) - longer - shorter
    length_rule = max(longer, shorter) + ties / 2
    if max(ratio, default=1) > 1.25:
        fail.append(f"length ratio {max(ratio):.2f} > 1.25")
    if rows and length_rule / len(rows) > 0.65:
        fail.append(f"picking the {'longer' if longer >= shorter else 'shorter'} answer is right on "
                    f"{length_rule / len(rows):.0%} of rows (> 65%)")

    flaws = Counter(m.get("flaw") for m in metas.values())
    if rows and max(flaws.values(), default=0) > 0.4 * len(rows):
        fail.append(f"one flaw kind is over 40% of the batch: {dict(flaws)}")

    toks = token_lengths(rows)
    if toks is None:
        fail.append("tokenizer unavailable (pip install 'tokenizers<1'; scripts/setup_foundation_ref.sh)")
    else:
        over = [i + 1 for i, t in enumerate(toks) if t > 512]
        if over:
            fail.append(f"{len(over)} rows render over 512 tokens (first: row {over[0]})")

    print(f"{path.name}: {len(rows)} rows, intent {intent}")
    print(f"  flaw kinds {dict(flaws)}")
    print(f"  max prompt similarity: in batch {worst:.0%}, vs published {pub_worst:.0%}")
    print(f"  length: max ratio {max(ratio, default=1):.2f}; chosen longer {longer}, shorter {shorter}, equal {ties}; "
          f"length rule right on {length_rule / max(1, len(rows)):.0%} (limit 65%)")
    if toks:
        print(f"  rendered tokens: max {max(toks)}, mean {sum(toks) / len(toks):.0f} (limit 512)")
    print(f"  reviewed {sum(bool(m.get('reviewed')) for m in metas.values())} of {len(metas)}")
    for f in fail[:40]:
        print("FAIL", f)
    print("PASS" if not fail else f"{len(fail)} failures")
    return 0 if not fail else 1


if __name__ == "__main__":
    sys.exit(main())
