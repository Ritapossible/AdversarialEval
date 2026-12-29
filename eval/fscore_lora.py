"""Float scorer for lora-v2 packages: merge the package deltas into the foundation training base and
score pairs as the node renders them (task + reference + answer). Analysis only; reproduces the reference
executor on the r3 test (r3 150/150, champion 1439 123/150). Usage: --pkg A.safetensors ... --data pairs.jsonl ... [--out scores.json]"""
import json, sys, copy, time, argparse
from pathlib import Path
import torch
from safetensors.numpy import load_file
from safetensors import safe_open
KIT = Path('/home/user/adversarialeval/third_party/minicheck/kit')
sys.path.insert(0, str(KIT / 'float_runtime'))
import train_adapter as T
from transformers import AutoModelForSequenceClassification
BASE = '/home/user/adversarialeval/third_party/minicheck/foundation-ref/training-base'
NAME = {"attn.query": "attention.self.query_proj", "attn.key": "attention.self.key_proj",
        "attn.value": "attention.self.value_proj", "attn.out": "attention.output.dense"}
ap = argparse.ArgumentParser(); ap.add_argument('--pkg', nargs='+'); ap.add_argument('--data', nargs='+')
ap.add_argument('--limit', type=int, default=0); ap.add_argument('--out')
a = ap.parse_args()
torch.set_num_threads(4)
tok = T.load_foundation_tokenizer(BASE)
base = AutoModelForSequenceClassification.from_pretrained(BASE, num_labels=2, torch_dtype=torch.float32, attn_implementation="eager").eval()
orig = {k: v.clone() for k, v in base.state_dict().items()}
pairs = []
for d in a.data:
    rows = [json.loads(l) for l in open(d)]
    if a.limit: rows = rows[:a.limit]
    for i, r in enumerate(rows):
        pairs.append((f"{Path(d).stem}:{i}", r))
def text(r, ans):
    ref = r.get('truth') or r.get('reference') or ''
    return T.render_with_ref(r['prompt'], ref, ans) if ref else T.render(r['prompt'], ans)
@torch.no_grad()
def score(m, s):
    enc = tok(s, truncation=True, max_length=512, return_tensors='pt')
    lg = m(**enc).logits[0]
    return float(lg[1] - lg[0])
res = {}
for p in a.pkg:
    base.load_state_dict(orig)
    md = safe_open(p, 'np').metadata(); t = load_file(p); s = float(md['alpha']) / int(md['rank'])
    sd = base.state_dict()
    for k, v in t.items():
        if k.startswith('lora.') and k.endswith('.A'):
            _, l, a1, a2, _ = k.split('.'); tgt = f"{a1}.{a2}"
            B = t[k[:-1] + 'B']
            W = f"deberta.encoder.layer.{l}.{NAME[tgt]}.weight"
            sd[W] += s * torch.from_numpy(A_B := (v @ B)).T
    sd['classifier.weight'] = torch.from_numpy(t['head.weight']).T.contiguous()
    sd['classifier.bias'] = torch.from_numpy(t['head.bias'])
    base.load_state_dict(sd)
    t0 = time.time(); out = []
    for pid, r in pairs:
        c, j = score(base, text(r, r['chosen'])), score(base, text(r, r['rejected']))
        out.append({'id': pid, 'c': c, 'r': j, 'ok': c > j})
    res[p] = out
    by = {}
    for o in out: by.setdefault(o['id'].split(':')[0], []).append(o['ok'])
    print(Path(p).parent.name, {k: f"{sum(v)}/{len(v)}" for k, v in by.items()}, f"{time.time()-t0:.0f}s", flush=True)
if a.out: json.dump(res, open(a.out, 'w'))
