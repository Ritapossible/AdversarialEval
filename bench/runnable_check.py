#!/usr/bin/env python3
"""Send a validator-shaped batch (15 pairs, 30 texts) of OUR OWN test pairs to a runnable URL,
twice, and check: identity echoed, scores bit-identical across runs, pair order, and time.
    python bench/runnable_check.py URL PAIRS.jsonl KIT_DIR TOKENIZER_DIR
"""
import json, struct, sys, time, urllib.request
url, pairs_path, kit, tokdir = sys.argv[1:5]
sys.path.insert(0, kit)
from float_runtime.train_adapter import render_with_ref, load_foundation_tokenizer
tok = load_foundation_tokenizer(tokdir)
rows = [json.loads(l) for l in open(pairs_path)][:15]
texts = []
for r in rows:
    texts += [render_with_ref(r["prompt"], r["truth"], r["chosen"]), render_with_ref(r["prompt"], r["truth"], r["rejected"])]
ids = [tok(t, truncation=True, max_length=512)["input_ids"] for t in texts]
body = json.dumps({"batch": [{"tokens": x} for x in ids]}).encode()
runs = []
for k in range(2):
    t0 = time.time()
    req = urllib.request.Request(url, body, {"Content-Type": "application/json"})
    out = json.load(urllib.request.urlopen(req, timeout=1900))
    dt = time.time() - t0
    bits = [r["score"] for r in out["results"]]
    runs.append(bits)
    f = [struct.unpack("<f", struct.pack("<I", b))[0] for b in bits]
    right = sum(f[2 * i] > f[2 * i + 1] for i in range(len(rows)))
    print(f"run {k+1}: {dt:.1f} s, {right} of {len(rows)} pairs in the right order, "
          f"adapter {out.get('adapter_hash','')[:18]}, foundation {out.get('foundation_hash','')[:12]}, input_root {str(out.get('input_root'))[:12]}")
print("bit-identical across runs:", runs[0] == runs[1])
