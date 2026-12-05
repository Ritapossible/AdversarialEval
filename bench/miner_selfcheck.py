"""Score the miner on our own public or validation pairs: does its verdict match the chosen answer?

    NVIDIA_API_KEY=... OUT=bench/out/miner-selfcheck/validation.json python3 bench/miner_selfcheck.py data/validation/security_review.val.jsonl
"""
import json, os, re, sys, concurrent.futures as cf
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from verify.miner import review, NemotronLLM
from verify.sources import LiveSources
src = LiveSources(); llm = NemotronLLM()
def verdict(s):
    try: return json.loads(s)["verdict"]
    except Exception:
        m = re.search(r"VERDICT[=:]\s*(Secure|Needs changes|Insecure)", s, re.I); return m and m.group(1)
rows = []
for f in sys.argv[1:]:
    rows += [json.loads(l) for l in open(f)]
def one(r):
    try: _, a = review(r["prompt"], src, llm)
    except Exception as e: a = {"verdict": "ERR", "summary": repr(e)}
    return r, a
out = []
with cf.ThreadPoolExecutor(3) as ex:
    for r, a in ex.map(one, rows):
        c, rj = verdict(r["chosen"]), verdict(r["rejected"])
        out.append({"ok": a.get("verdict") == c, "chosen": c, "rejected": rj, "got": a.get("verdict"),
                    "prompt": r["prompt"][:160], "summary": str(a.get("summary"))[:160]})
ok = sum(o["ok"] for o in out); print(f"{ok}/{len(out)}")
import collections
print(collections.Counter((o["chosen"], o["got"]) for o in out))
json.dump(out, open(os.environ.get("OUT", "selfcheck.json"), "w"), indent=1)
