"""tools/material/check_batch.py: the pool-row gates, on small hand-made batches (no network)."""
import json
import os
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from io import StringIO
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
sys.path.insert(0, str(ROOT / "tools" / "material"))
import check_batch  # noqa: E402
from common import row_id  # noqa: E402

TOPICS = ["kernel scheduler", "image decoder", "TLS handshake", "JSON parser", "package manager", "web server",
          "database driver", "font renderer", "archive extractor", "mail client", "VPN daemon", "PDF viewer"]


def row(i, **kw):
    r = {"intent_id": "X_GENERAL", "label_kind": "preference_pair",
         "prompt": f"Question {i} about the {TOPICS[i % len(TOPICS)]} issue number {i * 7919}, case {chr(65 + i)}",
         "truth": f"Reference value for case {i} is {i}.", "chosen": f"The value is {i} (case {i}).",
         "rejected": f"The value is {(i + 5) % 10 + 10 * (i // 10)} (case {i}).",
         "provenance": {"source_kind": "vulnerability_database", "source_url": f"https://example.org/{i}"}}
    r.update(kw)
    return r


def run(rows, metas=None):
    with tempfile.TemporaryDirectory() as d:
        p = Path(d) / "x_general.t.pool.jsonl"
        p.write_text("".join(json.dumps(r) + "\n" for r in rows))
        metas = metas if metas is not None else [
            {"row_id": row_id(r["prompt"], r["chosen"], r["rejected"]), "flaw": f"k{n % 3}", "decisive_fact": "x",
             "sources": [{"url": "https://example.org", "fetched_at": "2026-12-20T00:00:00Z", "sha256": "ab"}]}
            for n, r in enumerate(rows)]
        p.with_name("x_general.t.pool.meta.jsonl").write_text("".join(json.dumps(m) + "\n" for m in metas))
        out = StringIO()
        with redirect_stdout(out):
            code = check_batch.main([str(p), "--skip-public"])
        return code, out.getvalue()


class Gates(unittest.TestCase):
    def setUp(self):
        self._tok = check_batch.token_lengths
        check_batch.token_lengths = lambda rows: [100] * len(rows)   # the tokenizer is not needed here

    def tearDown(self):
        check_batch.token_lengths = self._tok

    def test_clean_batch_passes(self):
        code, out = run([row(i) for i in range(12)])
        self.assertEqual(code, 0, out)

    def test_identical_answers_and_truth_equal_rejected(self):
        code, out = run([row(0, rejected=row(0)["chosen"]), row(1, truth=row(1)["rejected"])] + [row(i) for i in range(2, 6)])
        self.assertEqual(code, 1)
        self.assertEqual(out.count("identical_answers"), 2)

    def test_near_duplicate_prompts(self):
        a = row(0)
        b = row(1, prompt=a["prompt"].replace("case A", "case B"))
        code, out = run([a, b] + [row(i) for i in range(2, 6)])
        self.assertIn("near_duplicate", out)

    def test_judge_window_and_missing_provenance(self):
        code, out = run([row(0, prompt="Q " * 250), row(1, truth="t" * 701),
                         row(2, provenance={"source_kind": "llm", "source_url": "http://x"})] + [row(i) for i in range(3, 6)])
        for s in ("judge reads only 400", "judge reads only 700", "no https source_url", "unverified"):
            self.assertIn(s, out)

    def test_length_rule(self):
        rows = [row(i, chosen=f"The value is {i} (case {i}), confirmed against the record.") for i in range(30)]
        code, out = run(rows)
        self.assertIn("picking the longer answer", out)

    def test_meta_needs_fetch_time_and_hash(self):
        rows = [row(i) for i in range(6)]
        metas = [{"row_id": row_id(r["prompt"], r["chosen"], r["rejected"]), "flaw": "k", "decisive_fact": "x",
                  "sources": [{"url": "https://e.org"}]} for r in rows]
        code, out = run(rows, metas)
        self.assertIn("lacks fetch time or sha256", out)


if __name__ == "__main__":
    unittest.main()
