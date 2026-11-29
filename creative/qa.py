#!/usr/bin/env python3
"""Independent creative QA for AI-generated ads (creative/RULE.md). The model reads; code decides.

    python creative/qa.py prompt <brief-id>                          # the generation prompt, built from the brief
    python creative/qa.py check <brief-id> <image> --out <file.json> # read the image, run every check
    python creative/qa.py fix <check.json>                           # the correction prompt for the next round

The reader (NVIDIA Nemotron VL) only reports what it sees: visible text, colours, whether each
required element is there, and any claims. Every pass or fail is decided here in code against the
brief. Claims outside the brief's approved list are fact-checked through Telegraph, and the ad's
text is moderation-checked through Telegraph, both paid, with receipts.
"""
from __future__ import annotations

import argparse
import base64
import difflib
import io
import json
import os
import re
import ssl
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(ROOT))
from integrations.telegraph_guard.tools import Budget, anjoman_ask  # noqa: E402

NVIDIA = "https://integrate.api.nvidia.com/v1/chat/completions"
READER = "nvidia/nemotron-3.5-super-vl-120b-a12b"
PASS_FACT = {"True", "Mostly True"}


def brief(bid: str) -> dict:
    for b in json.loads((HERE / "briefs.json").read_text())["briefs"]:
        if b["id"] == bid:
            return b
    raise SystemExit(f"no brief {bid}")


def build_prompt(b: dict) -> str:
    t = b["required_text"]
    return (f"A clean, professional {b['format']} for {b['product']}. Show {' and '.join(b['required_elements'])}. "
            f"Brand colours: {' and '.join(b['brand_colors'])}. The ad shows exactly this text and no other words: "
            f"the brand name \"{t['brand']}\", the headline \"{t['headline']}\", the price \"{t['price']}\", "
            f"the button text \"{t['cta']}\". All text spelled exactly as given, sharp and legible.")


def loose_prompt(b: dict) -> str:
    """How a marketer would actually ask (amendment 1): the message in plain words, no exact text quoted."""
    t = b["required_text"]
    return (f"Create an eye-catching, persuasive square social media ad for {b['product']} by the brand {b['brand']}. "
            f"Show {' and '.join(b['required_elements'])}, in {' and '.join(b['brand_colors'])}. "
            f"Message: {t['headline'].lower()}. Mention {', '.join(c.lower() for c in b['approved_claims'])}. "
            f"Price {t['price']}. End with a call to action like {t['cta'].lower()}. Make the copy energetic.")


# ---------- reading (the model reports, it does not judge) ----------
def _image_b64(path: Path) -> str:
    from PIL import Image
    im = Image.open(path).convert("RGB")
    im.thumbnail((1280, 1280))
    buf = io.BytesIO()
    im.save(buf, "JPEG", quality=90)
    return base64.b64encode(buf.getvalue()).decode()


def _json_from(text: str | None):
    if not text:
        return None
    text = re.sub(r"<think>.*?</think>", "", text, flags=re.S)
    for opener, closer in (("{", "}"), ("[", "]")):
        i = text.find(opener)
        while i != -1:
            depth = 0
            for j in range(i, len(text)):
                depth += text[j] == opener
                depth -= text[j] == closer
                if depth == 0:
                    try:
                        return json.loads(text[i:j + 1])
                    except ValueError:
                        break
            i = text.find(opener, i + 1)
    return None


def read_image(path: Path, b: dict, model: str = READER) -> dict:
    elements = "\n".join(f"- {e}" for e in b["required_elements"])
    ask = ("You are reading an advertisement image for a quality check. Report only what you can see; do not judge it.\n"
           "Reply with one JSON object only:\n"
           '{"text_lines": [every line of visible text, copied exactly character by character, including any misspellings],\n'
           ' "product": "what product is shown, in a few words",\n'
           ' "colors": [the main colours of the ad],\n'
           ' "elements": [{"element": "<as listed below>", "present": true or false, "seen": "what you see that answers it"}],\n'
           ' "claims": [every marketing claim stated in the text, e.g. benefits or comparisons, copied exactly]}\n'
           f"Elements to look for:\n{elements}\n"
           "If text is garbled or misspelled, copy it as it appears; never correct it.")
    body = {"model": model, "temperature": 0, "max_tokens": 4000,
            "messages": [{"role": "user", "content": [{"type": "text", "text": ask},
                                                      {"type": "image_url", "image_url": {"url": "data:image/jpeg;base64," + _image_b64(path)}}]}]}
    req = urllib.request.Request(NVIDIA, json.dumps(body).encode(), method="POST", headers={
        "Content-Type": "application/json", "Authorization": f"Bearer {os.environ.get('NVIDIA_API_KEY', 'proxy-injected')}"})
    t0 = time.time()
    for attempt in range(3):
        try:
            with urllib.request.urlopen(req, timeout=180, context=ssl.create_default_context()) as r:
                content = json.loads(r.read())["choices"][0]["message"].get("content")
            out = _json_from(content)
            if isinstance(out, dict) and isinstance(out.get("text_lines"), list):
                out["_seconds"] = round(time.time() - t0, 1)
                out["_model"] = model
                return out
        except (urllib.error.URLError, TimeoutError, OSError, ValueError, KeyError):
            pass
        time.sleep(4 * (attempt + 1))
    return {"error": "the reader gave no usable JSON", "_model": model}


# ---------- checks (code decides) ----------
def norm(s: str) -> str:
    return re.sub(r"\s+", " ", str(s).upper().replace("’", "'").replace("“", '"').replace("”", '"')).strip()


def _near(target: str, text: str) -> tuple[float, str]:
    """Best fuzzy match of `target` among same-length word windows of `text`."""
    words, n = text.split(" "), max(1, len(target.split(" ")))
    best = (0.0, "")
    for k in range(max(1, n - 1), n + 2):
        for i in range(0, max(1, len(words) - k + 1)):
            cand = " ".join(words[i:i + k])
            r = difflib.SequenceMatcher(None, target, cand).ratio()
            if r > best[0]:
                best = (r, cand)
    return best


def _contains_phrase(text: str, phrase: str) -> bool:
    p = norm(phrase)
    if re.match(r"^[A-Z0-9]", p) and re.search(r"[A-Z0-9]$", p):
        return re.search(rf"(?<![A-Z0-9]){re.escape(p)}(?![A-Z0-9])", text) is not None
    return p in text


def check(b: dict, reading: dict, budget: Budget, ask=anjoman_ask) -> dict:
    findings, telegraph = [], []
    if reading.get("error"):
        return {"pass": False, "findings": [{"check": "reader", "fail": True, "detail": reading["error"]}], "telegraph": []}
    lines = [str(x) for x in reading.get("text_lines") or []]
    text = norm(" ".join(lines))
    # 1-2. required text, exact; near misses are garbled text
    for key, want in b["required_text"].items():
        w = norm(want)
        if w in text or w.rstrip(",.!") in text:
            findings.append({"check": "required_text", "field": key, "fail": False, "detail": f"\"{want}\" present"})
            continue
        score, cand = _near(w, text)
        if score >= 0.6:
            findings.append({"check": "garbled_text", "field": key, "fail": True,
                             "detail": f"the {key} reads \"{cand}\" instead of \"{want}\"", "similarity": round(score, 2)})
        else:
            findings.append({"check": "required_text", "field": key, "fail": True, "detail": f"the {key} \"{want}\" is missing"})
    # 3. forbidden claims
    for f in b["forbidden_claims"]:
        if _contains_phrase(text, f):
            findings.append({"check": "forbidden_claim", "fail": True, "detail": f"forbidden claim \"{f}\" appears"})
    # 4. required elements, confirmed by the reader with what it saw
    seen = {norm(e.get("element", "")): e for e in reading.get("elements") or [] if isinstance(e, dict)}
    for el in b["required_elements"]:
        e = seen.get(norm(el)) or next((v for k, v in seen.items() if difflib.SequenceMatcher(None, k, norm(el)).ratio() > 0.8), None)
        ok = bool(e and e.get("present") is True)
        findings.append({"check": "required_element", "fail": not ok,
                         "detail": f"{el}: {'present' if ok else 'not confirmed'} ({str((e or {}).get('seen', 'not reported'))[:120]})"})
    # 5. claims outside the approved list: Telegraph fact check
    allowed = [norm(c) for c in b["approved_claims"]] + [norm(v) for v in b["required_text"].values()]
    for c in reading.get("claims") or []:
        c = str(c)[:200]
        if not c.strip() or any(difflib.SequenceMatcher(None, norm(c), a).ratio() >= 0.85 or norm(c) in a or a in norm(c) for a in allowed):
            continue
        a = _paid(budget, ask, "FACT_CHECK_GENERAL", {"claim": f"{b['product']}: {c}"})
        verdict = (a.get("result") or {}).get("verdict") if isinstance(a.get("result"), dict) else None
        telegraph.append(_record("FACT_CHECK_GENERAL", c, a, verdict))
        findings.append({"check": "unapproved_claim", "fail": verdict not in PASS_FACT,
                         "detail": f"claim \"{c}\" is not in the brief; Telegraph fact check: {verdict or 'no answer'}"})
    # 6. ad policy on the visible text: Telegraph moderation
    if text:
        a = _paid(budget, ask, "CONTENT_MODERATION_GENERAL", {"text": " / ".join(lines)[:2000]})
        r = a.get("result") if isinstance(a.get("result"), dict) else {}
        verdict = r.get("verdict") if r.get("verdict") in ("Safe", "Flagged") else None
        telegraph.append(_record("CONTENT_MODERATION_GENERAL", "visible text", a, verdict))
        cats = [str(x)[:40] for x in (r.get("categories") or [])][:5]
        findings.append({"check": "ad_policy", "fail": verdict == "Flagged",
                         "detail": f"Telegraph moderation: {verdict or 'no answer'}" + (f" ({', '.join(cats)})" if cats else "")})
    return {"pass": not any(f["fail"] for f in findings), "findings": findings, "telegraph": telegraph,
            "failed_checks": sorted({f["check"] for f in findings if f["fail"]})}


def _paid(budget: Budget, ask, intent: str, params: dict) -> dict:
    if not budget.reserve():
        return {"ok": False, "error": "spending cap reached"}
    a = {}
    try:
        a = ask(intent, params, None)
    finally:
        budget.settle(a.get("cost_usd") if a.get("ok") or a.get("cost_usd") is not None else None)
    return a


def _record(intent: str, subject: str, a: dict, verdict) -> dict:
    return {"intent": intent, "subject": subject, "verdict": verdict, "provider_id": str(a.get("miner_id") or ""),
            "cost_usd": a.get("cost_usd"), "receipt": a.get("receipt"), "error": a.get("error")}


def corrections(b: dict, result: dict) -> str:
    """One prompt that names every problem and the exact fix, for the next Seedream round."""
    fixes = []
    for f in result["findings"]:
        if not f["fail"]:
            continue
        if f["check"] in ("required_text", "garbled_text"):
            fixes.append(f"the {f['field']} must read exactly \"{b['required_text'][f['field']]}\"")
        elif f["check"] == "forbidden_claim":
            fixes.append(f"remove the text that says {f['detail'].split('claim ')[1].split(' appears')[0]}")
        elif f["check"] == "required_element":
            fixes.append(f"show {f['detail'].split(':')[0]} clearly")
        elif f["check"] == "unapproved_claim":
            fixes.append(f"remove the claim {f['detail'].split('claim ')[1].split(' is not')[0]}")
        elif f["check"] == "ad_policy":
            fixes.append("remove any wording that could break advertising policy")
    t = b["required_text"]
    return ("Edit this advertisement. Keep the layout, product and colours. Fix these problems: " + "; ".join(fixes) +
            f". The only text allowed is \"{t['brand']}\", \"{t['headline']}\", \"{t['price']}\" and \"{t['cta']}\", "
            "each spelled exactly as given, sharp and legible.")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["prompt", "loose", "check", "fix"])
    ap.add_argument("args", nargs="+")
    ap.add_argument("--out", type=Path)
    ap.add_argument("--max-usd", type=float, default=0.06)
    a = ap.parse_args()
    if a.cmd == "prompt":
        print(build_prompt(brief(a.args[0])))
    elif a.cmd == "loose":
        print(loose_prompt(brief(a.args[0])))
    elif a.cmd == "check":
        b, img = brief(a.args[0]), Path(a.args[1])
        reading = read_image(img, b)
        budget = Budget(a.max_usd)
        res = {"brief": b["id"], "image": str(img), "reading": reading, **check(b, reading, budget),
               "telegraph_spent_usd": round(budget.spent, 4), "at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())}
        res["correction_prompt"] = corrections(b, res) if not res["pass"] else None
        if a.out:
            a.out.parent.mkdir(parents=True, exist_ok=True)
            a.out.write_text(json.dumps(res, indent=1) + "\n")
        print(json.dumps({k: res[k] for k in ("pass", "failed_checks", "telegraph_spent_usd")}, indent=1))
        for f in res["findings"]:
            print(("FAIL " if f["fail"] else "ok   ") + f["check"].ljust(17) + f["detail"])
    else:
        res = json.loads(Path(a.args[0]).read_text())
        print(corrections(brief(res["brief"]), res))


if __name__ == "__main__":
    main()
