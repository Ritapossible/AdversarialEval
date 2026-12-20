"""One paid Telegraph check for a GitHub workflow, answered by a named Miner.

Used by ../action.yml. Standard library only, so it runs on any GitHub runner as is.
It asks Anjoman once with the caller's own API key, never retries a paid request
(a retry after a timeout pays twice), and turns the answer into pass, fail or
unverified. The answer, its evidence, the signal hash and the payment receipt go
to the job summary so a reviewer can check them on the node.
"""
from __future__ import annotations

import json
import os
import re
import secrets
import sys
import urllib.error
import urllib.request

ASK_URL = "https://backend.telegraphprotocol.com/engine/ask"

# check name -> (intent, request builder, default Miner, decide(result, threshold) -> pass/fail/unverified)
CVE_RE = re.compile(r"CVE-\d{4}-\d{4,}", re.I)
HEX = re.compile(r"0x[0-9a-fA-F]{64}")
# Everything below comes from a remote Miner and is untrusted. It must never be able to write an
# output of its own (GITHUB_OUTPUT delimiter injection) or run a workflow command (a log line
# starting with "::"), or it could turn its own verdict into a pass.
CONTROL = re.compile(r"[\x00-\x08\x0b-\x1f\x7f]")


def clean(text: str, limit: int) -> str:
    """One line of untrusted text: control characters and newlines removed, length capped."""
    return CONTROL.sub(" ", " ".join(str(text).split()))[:limit]


def _cve(target: str) -> dict:
    m = CVE_RE.search(target)
    if not m:
        raise ValueError(f"no CVE id in {target!r}")
    return {"cve_id": m.group(0).upper()}


def _email(target: str) -> dict:
    domain, _, rtype = target.strip().partition(" ")
    return {"domain": domain, "record_type": (rtype.strip() or "DMARC").upper()}


def _decide_cve(r: dict, threshold: float) -> tuple[str, str]:
    s = r.get("cvss_base_score")
    if not isinstance(s, (int, float)) or isinstance(s, bool):
        return "unverified", "no CVSS score in the answer"
    return ("fail" if s >= threshold else "pass"), f"CVSS {s:g} (fails at {threshold:g} or above)"


def _decide_bool(field: str):
    def decide(r: dict, _t: float) -> tuple[str, str]:
        v = r.get(field)
        if v is True:
            return "pass", f"{field} is true"
        if v is False:
            return "fail", f"{field} is false"
        return "unverified", f"{field} was not answered"
    return decide


CHECKS = {
    "cve": ("VULNERABILITY_TRIAGE_GENERAL", _cve, "6493", _decide_cve),
    "tls": ("SSL_VERIFICATION_CERT", lambda t: {"host": t.strip()}, "6494", _decide_bool("certificate_valid")),
    "email": ("EMAIL_SECURITY_GENERAL", _email, "6494", _decide_bool("lookup_ok")),
    "ci": ("CODE_PATCH_VERIFY_GENERAL", lambda t: {"patch": t.strip()}, "6499", _decide_bool("passed")),
}


def ask(url: str, key: str, intent: str, params: dict, timeout: float) -> dict:
    """POST once. Returns the decoded body, or {'error': ...}. Never retried: each call is paid."""
    req = urllib.request.Request(url, json.dumps({"intent": intent, "params": params}).encode(), method="POST",
                                 headers={"Content-Type": "application/json", "Authorization": f"Bearer {key}",
                                          "User-Agent": "adversarialeval-telegraph-check/1"})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return json.loads(r.read() or b"{}")
    except urllib.error.HTTPError as e:
        try:
            body = json.loads(e.read() or b"{}")
        except ValueError:
            body = {}
        msg = body.get("message") or body.get("error") or ""
        msg = "; ".join(msg) if isinstance(msg, list) else str(msg)
        return {"error": f"Anjoman HTTP {e.code}: {msg}"[:300]}
    except (urllib.error.URLError, TimeoutError, OSError, ValueError) as e:
        return {"error": f"Anjoman unreachable or slow: {str(e)[:200]}. The ask may still be billed; "
                         "check GET /agent/spend before running again."}


def evaluate(check: str, body: dict, threshold: float, expect_miner: str = "") -> dict:
    """Turn an Anjoman body into the Action's outputs. Pure, so it is unit tested.
    With expect_miner, an answer from any other Miner is never a pass or fail: it is unverified."""
    out = {"verdict": "unverified", "reason": "", "answer": "", "miner": "", "signal": "", "receipt": "",
           "cost": "", "evidence": []}
    if "error" in body:
        out["reason"] = body["error"]
        return out
    top = body.get("result") or {}
    res = top.get("result") or {}
    if not isinstance(res, dict):
        res = {}
    out["miner"] = clean(top.get("miner_id") or "", 40)
    sig = top.get("signal_hash")
    out["signal"] = sig if isinstance(sig, str) and HEX.fullmatch(sig) else ""
    pays = top.get("payments") or []
    rc = (body.get("receipt") or {}).get("receipt_hash") or (pays[0].get("receipt_hash") if pays else None)
    out["receipt"] = rc if isinstance(rc, str) and HEX.fullmatch(rc) else ""
    cost = top.get("cost_usd_total", top.get("cost_usd"))
    out["cost"] = f"{float(cost):g}" if isinstance(cost, (int, float)) else ""
    out["answer"] = clean(res.get("answer") or res.get("reason") or "", 600)
    out["evidence"] = [clean(e["url"], 300) for e in res.get("evidence") or []
                       if isinstance(e, dict) and isinstance(e.get("url"), str)
                       and re.match(r"https?://", e["url"])][:5]
    if not isinstance(body.get("result"), dict):
        out["reason"] = "Anjoman returned no result"
        return out
    if expect_miner and out["miner"] != expect_miner:
        out["reason"] = f"answered by Miner {out['miner'] or '?'}, not the requested Miner {expect_miner}"
        return out
    out["verdict"], out["reason"] = CHECKS[check][3](res, threshold)
    out["reason"] = clean(out["reason"], 300)
    return out


def summary(check: str, target: str, o: dict) -> str:
    lines = [f"### Telegraph {check} check: {o['verdict']}", "",
             f"Target: `{target}`  ", f"Why: {o['reason']}  "]
    if o["answer"]:
        lines.append(f"Answer: {o['answer']}  ")
    if o["miner"]:
        lines.append(f"Miner: {o['miner']}, cost ${o['cost'] or '?'}  ")
    if o["signal"]:
        lines.append(f"Signal: `{o['signal']}`  ")
    if o["receipt"]:
        lines.append(f"Receipt: `{o['receipt']}`  ")
    lines += [f"- {u}" for u in o["evidence"]]
    return "\n".join(lines) + "\n"


def output_block(key: str, value: str) -> str:
    """A GITHUB_OUTPUT entry with a fresh random delimiter that the value cannot contain."""
    while True:
        delim = f"TG_{secrets.token_hex(16)}"
        if delim not in value:
            return f"{key}<<{delim}\n{value}\n{delim}\n"


def log_untrusted(text: str) -> None:
    """Print text that holds remote content with workflow commands switched off around it."""
    token = secrets.token_hex(16)
    print(f"::stop-commands::{token}")
    print(text)
    print(f"::{token}::")


def _write(name: str, text: str) -> None:
    path = os.environ.get(name)
    if path:
        with open(path, "a", encoding="utf-8") as f:
            f.write(text)


def main() -> int:
    env = os.environ
    check = env.get("INPUT_CHECK", "").strip().lower()
    target = env.get("INPUT_TARGET", "").strip()
    key = env.get("INPUT_KEY", "").strip()
    if check not in CHECKS:
        print(f"::error::check must be one of {', '.join(CHECKS)}")
        return 2
    if not key:
        print("::error::anjoman-api-key is empty: add your Anjoman API key as a repository secret")
        return 2
    intent, build, default_miner, _ = CHECKS[check]
    try:
        params = build(target)
        threshold = float(env.get("INPUT_THRESHOLD") or 7.0)
    except ValueError as e:
        print(f"::error::{e}")
        return 2
    miner = (env.get("INPUT_MINER") or "").strip() or default_miner
    if miner.lower() == "ranked":
        miner = ""  # no id in the path: the node picks a Miner by its own ranking
    elif not miner.isdigit():
        print("::error::miner must be a numeric Miner id, or 'ranked' for the node's own routing")
        return 2
    endpoint = (env.get("INPUT_ENDPOINT") or ASK_URL).rstrip("/")
    if not endpoint.startswith("https://"):
        print("::error::endpoint must be an https:// URL (the API key is sent to it)")
        return 2
    url = endpoint + (f"/{miner}" if miner else "")
    body = ask(url, key, intent, params, float(env.get("INPUT_TIMEOUT") or 300))
    o = evaluate(check, body, threshold, expect_miner=miner)
    _write("GITHUB_OUTPUT", "".join(output_block(k, o[k]) for k in
                                     ("verdict", "reason", "answer", "miner", "signal", "receipt", "cost")))
    _write("GITHUB_STEP_SUMMARY", summary(check, target, o))
    log_untrusted(summary(check, target, o))
    fail_on = {v.strip() for v in (env.get("INPUT_FAIL_ON") or "fail").split(",") if v.strip()}
    if o["verdict"] in fail_on:
        print(f"::error::Telegraph {check} check: {o['verdict']}: {clean(o['reason'], 300)}")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
