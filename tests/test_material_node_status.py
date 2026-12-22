"""tools/material/node_status.py: the row hash follows the node's documented stored form."""
import json
import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "tools", "material"))
import node_status as ns  # noqa: E402


class NodeStatus(unittest.TestCase):
    def test_stored_form_order_normalisation_and_escaping(self):
        row = {"truth": "  NVD  8.8 ", "rejected": "b", "chosen": "a <x> & y", "prompt": "Q\u0301 \n\t two", "intent_id": "X"}
        self.assertEqual(ns.stored_form(row),
                         '{"prompt":"Q\u0301 two","chosen":"a \\u003cx\\u003e \\u0026 y","rejected":"b","truth":"NVD 8.8"}')
        # NFC composes e + combining acute into one code point
        self.assertEqual(ns.normalise("e\u0301"), "\u00e9")
        self.assertNotIn("truth", ns.stored_form({"prompt": "p", "chosen": "c", "rejected": "r"}))

    def test_known_keccak(self):
        self.assertEqual(ns.keccak256(b""), "c5d2460186f7233c927e7db2dcc703c0e500b653ca82273b7bfad8045d85a470")

    def test_match_and_offline_report(self):
        rows = [{"prompt": "p1", "chosen": "c", "rejected": "r", "truth": "t"},
                {"prompt": "p2", "chosen": "c", "rejected": "r", "truth": "t"}]
        mine = {"rows": [{"row_hash": "0x" + ns.row_hash(rows[0]), "status": "eligible", "reason_code": None}]}
        pairs = ns.match(rows, mine["rows"])
        self.assertEqual([m and m["status"] for _, m in pairs], ["eligible", None])
        with tempfile.TemporaryDirectory() as d:
            b, m, o = (os.path.join(d, x) for x in ("b.jsonl", "mine.json", "out.jsonl"))
            open(b, "w").write("\n".join(json.dumps(r) for r in rows) + "\n")
            json.dump(mine, open(m, "w"))
            self.assertEqual(ns.main([b, "--mine", m, "--out", o]), 0)
            out = [json.loads(l) for l in open(o)]
            self.assertEqual([x["status"] for x in out], ["eligible", None])


if __name__ == "__main__":
    unittest.main()
