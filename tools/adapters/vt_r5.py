#!/usr/bin/env python3
"""Pairs for the r5 VULNERABILITY_TRIAGE judgment adapter, from public advisory data.

Why r5: r4 (registration 2833) passed the node's entry check and then lost the competition 22/30 against
the incumbent's 23/30 (needs +2). The competition sample comes from the hidden half of the community
evaluation pool (about 3,950 rows from 34 contributors), which nobody sees. What we can change is breadth:
r4 trained on ~1,060 pairs, mostly rankings with full-sentence references. r5 widens the question types and
the reference and answer styles so that the judge relies on the facts, not on one house style.

Sources, all public:
  GitHub Advisory Database records (OSV bulk exports, CC BY 4.0): package, ecosystem, introduced and fixed
  versions, CVSS v3 vector, CWE, summary.
  NVD records (r3 fetch): CVSS v3.1 score, vector and severity for vendor products.
  CISA KEV catalog (CC0): known exploitation, date added, due date, ransomware use.

Question types: score (CVSS base score and band), fixed (minimum safe version), affected (is version V
affected), kev (known exploited, date added, due date), cwe (weakness), access (remote / authentication
needed, from the vector), plus r4 rankings and r3 single-CVE pairs to keep those skills.

Reference styles: terse ("9.8, critical"), rubric (a checklist of what a correct answer must say) and full
(a sentence). Answer styles vary in length on both sides: the better answer is shorter in about half the
pairs.

Mistakes (one fact wrong or missing; the rest of the answer matches): near value, far value, copy (keeps the
reference's own wording but changes the fact), other metric (introduced version as the fix, CVSS v2-style or
another record's score), swapped record (another CVE's fact), polarity (affected/not affected, KEV yes/no
flipped), hedge (no answer).

The node shows the judge the question cut to 400 characters and the reference cut to 700; prompts and
references stay within those lengths.

    python tools/adapters/vt_r5.py GHSA.json NVD_RECORDS.json KEV.json [--seed 20261230]
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import random
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
STEM = "vulnerability_triage_r5"
N = {"train": 1900, "val": 200, "test": 300}
KEEP = {"train": {"r4": 200, "r3": 100}, "val": {"r4": 20, "r3": 10}}
TYPES = ["score", "fixed", "affected", "kev", "cwe", "access"]
WEIGHT = {"score": 0.24, "fixed": 0.2, "affected": 0.16, "kev": 0.16, "cwe": 0.1, "access": 0.14}

CWE = {"CWE-79": "cross-site scripting", "CWE-89": "SQL injection", "CWE-22": "path traversal",
       "CWE-78": "OS command injection", "CWE-94": "code injection", "CWE-502": "deserialization of untrusted data",
       "CWE-918": "server-side request forgery", "CWE-352": "cross-site request forgery",
       "CWE-400": "uncontrolled resource consumption", "CWE-1333": "inefficient regular expression (ReDoS)",
       "CWE-287": "improper authentication", "CWE-862": "missing authorization", "CWE-863": "incorrect authorization",
       "CWE-284": "improper access control", "CWE-200": "exposure of sensitive information",
       "CWE-601": "open redirect", "CWE-611": "XML external entity (XXE)", "CWE-1321": "prototype pollution",
       "CWE-20": "improper input validation", "CWE-770": "allocation without limits",
       "CWE-125": "out-of-bounds read", "CWE-787": "out-of-bounds write", "CWE-416": "use after free",
       "CWE-190": "integer overflow", "CWE-434": "unrestricted file upload", "CWE-639": "insecure direct object reference",
       "CWE-74": "injection", "CWE-77": "command injection", "CWE-117": "log injection",
       "CWE-295": "improper certificate validation", "CWE-327": "broken cryptography", "CWE-798": "hard-coded credentials",
       "CWE-1336": "template injection", "CWE-444": "HTTP request smuggling", "CWE-208": "timing side channel",
       "CWE-306": "missing authentication for a critical function", "CWE-269": "improper privilege management"}

# ---------------------------------------------------------------- CVSS 3.1 base score from a vector

W = {"AV": {"N": .85, "A": .62, "L": .55, "P": .2}, "AC": {"L": .77, "H": .44}, "UI": {"N": .85, "R": .62},
     "C": {"H": .56, "L": .22, "N": 0}, "I": {"H": .56, "L": .22, "N": 0}, "A": {"H": .56, "L": .22, "N": 0}}


def roundup(x):
    i = round(x * 100000)
    return i / 100000.0 if i % 10000 == 0 else (math.floor(i / 10000) + 1) / 10.0


def cvss31(vec: str) -> float | None:
    m = dict(p.split(":") for p in vec.split("/")[1:] if ":" in p)
    try:
        s = m["S"]
        pr = {"N": .85, "L": .62 if s == "U" else .68, "H": .27 if s == "U" else .5}[m["PR"]]
        iss = 1 - (1 - W["C"][m["C"]]) * (1 - W["I"][m["I"]]) * (1 - W["A"][m["A"]])
        imp = 6.42 * iss if s == "U" else 7.52 * (iss - .029) - 3.25 * (iss - .02) ** 15
        ex = 8.22 * W["AV"][m["AV"]] * W["AC"][m["AC"]] * pr * W["UI"][m["UI"]]
    except KeyError:
        return None
    if imp <= 0:
        return 0.0
    return roundup(min(imp + ex, 10)) if s == "U" else roundup(min(1.08 * (imp + ex), 10))


def band(x: float) -> str:
    return "none" if x == 0 else "low" if x < 4 else "medium" if x < 7 else "high" if x < 9 else "critical"


# ---------------------------------------------------------------- records

def ghsa_rec(g):
    vec = g["vector"]
    if not vec.startswith("CVSS:3.1/"):
        return None
    sc = cvss31(vec)
    num = r"\d+(\.\d+){1,3}"
    if sc is None or not re.fullmatch(num, g["fixed"]) or not (g["introduced"] == "0" or re.fullmatch(num, g["introduced"])):
        return None  # plain numeric versions only, so every comparison below is unambiguous
    m = dict(p.split(":") for p in vec.split("/")[1:])
    return {"cve": g["cve"], "kind": "pkg", "pkg": g["pkg"], "eco": g["eco"], "fixed": g["fixed"],
            "introduced": g["introduced"], "versions": [v for v in g["affected_versions"] if v != g["fixed"] and re.fullmatch(num, v)],
            "score": sc, "vector": vec, "av": m["AV"], "pr": m["PR"], "ui": m["UI"], "cwe": g["cwe"],
            "summary": g["summary"][:140], "src": f"https://github.com/advisories/{g['ghsa']}",
            "published": g["published"]}


def nvd_rec(r):
    sc, vec, _sev = r["nvd"]
    if sc is None or not vec or not vec.startswith("CVSS:3.1/"):
        return None
    m = dict(p.split(":") for p in vec.split("/")[1:])
    return {"cve": r["id"], "kind": "nvd", "score": float(sc), "vector": vec, "av": m["AV"], "pr": m["PR"],
            "ui": m["UI"], "summary": r["desc"][:140], "src": f"https://nvd.nist.gov/vuln/detail/{r['id']}"}


def bucket(cve):  # the r4 split: test CVEs never appear in train or validation
    h = int(hashlib.sha256(cve.encode()).hexdigest(), 16) % 10
    return "test" if h < 2 else "val" if h < 3 else "train"


def vparts(v):
    return [int(x) for x in v.split(".")]


def vjoin(p):
    return ".".join(str(x) for x in p)


def lower_version(fixed, introduced, rnd):
    """A version below the fix (still vulnerable when the range starts at 0 or below it)."""
    p = vparts(fixed)
    for i in range(len(p) - 1, -1, -1):
        if p[i] > 0:
            q = p[:]
            q[i] -= rnd.choice([1, 1, 2]) if q[i] > 1 else 1
            for j in range(i + 1, len(q)):
                q[j] = rnd.choice([0, 3, 9])
            v = vjoin(q)
            if v != fixed and (introduced == "0" or vparts(introduced) <= q):
                return v
    return None


def higher_version(fixed, rnd):
    p = vparts(fixed)
    q = p[:]
    q[-1] += rnd.choice([1, 2, 4])
    return vjoin(q)


# ---------------------------------------------------------------- wording

def name(r):
    return f"{r['pkg']} ({r['eco']})" if r["kind"] == "pkg" else "this product"


Q_SCORE = ["What CVSS 3.1 base score does {cve} have?", "Is {cve} critical? Quote the published base score.",
           "We track {thing} in our SBOM. How severe is {cve} on the CVSS 3.1 scale?",
           "{cve} came up in a scan. What's its base score and severity?",
           "Triage note needed: CVSS v3.1 score for {cve}, please.",
           "How bad is {cve}? I need the number for the ticket."]
Q_FIXED = ["Dependabot flagged {cve} in {pkg}. What's the minimum safe version?",
           "Which {pkg} release fixes {cve}?", "We run {pkg}. Which version do we need to be safe from {cve}?",
           "{cve} affects {pkg} ({eco}). First patched version?",
           "Upgrade target for {pkg} to close {cve}?"]
Q_AFF = ["Is {pkg} {ver} affected by {cve}?", "We pin {pkg}=={ver}. Are we exposed to {cve}?",
         "Our lockfile has {pkg} {ver}. Does {cve} apply to it?",
         "Does {cve} hit {pkg} version {ver}, yes or no?"]
Q_KEV = ["Is {cve} known to be exploited in the wild?", "Is {cve} on CISA's KEV list?",
         "Should {cve} jump the patch queue? Is there known exploitation?",
         "Has CISA listed {cve} as actively exploited, and if so when?",
         "Exploited or theoretical: where does {cve} stand?"]
Q_CWE = ["What kind of weakness is {cve}?", "Which CWE does {cve} map to?",
         "Classify {cve} for our report: what type of bug is it?", "{cve} in {pkg}: what's the vulnerability class?"]
Q_ACC = ["Can {cve} be exploited remotely without logging in?",
         "Does an attacker need an account to exploit {cve}?",
         "Is {cve} reachable over the network, and does it need privileges?",
         "Exposure check for {cve}: network attack, and is authentication required?"]

AV = {"N": "over the network", "A": "from an adjacent network", "L": "with local access", "P": "with physical access"}
PR = {"N": "no privileges", "L": "low privileges (an ordinary account)", "H": "high privileges (an admin account)"}


def facts(r, t, kev, ver=None):
    """The true fact for one question type, as a dict the styles render."""
    if t == "score":
        return {"score": r["score"], "band": band(r["score"])}
    if t == "fixed":
        return {"fixed": r["fixed"], "pkg": r["pkg"]}
    if t == "affected":
        return {"ver": ver, "aff": ver is not None and ver != r["fixed"] and vparts(ver) < vparts(r["fixed"]),
                "fixed": r["fixed"], "pkg": r["pkg"]}
    if t == "kev":
        k = kev.get(r["cve"])
        return {"kev": bool(k), "added": k["dateAdded"] if k else None, "due": k["dueDate"] if k else None,
                "ransom": (k or {}).get("knownRansomwareCampaignUse") == "Known"}
    if t == "cwe":
        return {"cwe": r["cwe"], "cname": CWE[r["cwe"]]}
    if t == "access":
        return {"av": r["av"], "pr": r["pr"], "remote_noauth": r["av"] == "N" and r["pr"] == "N"}
    raise ValueError(t)


def ref_text(cve, t, f, style, rnd):
    if t == "score":
        if style == "terse":
            return rnd.choice([f"{f['score']}, {f['band']}", f"{f['score']}/10 ({f['band'].upper()})", f"{f['score']}"])
        if style == "rubric":
            return (f"A correct answer: gives the CVSS 3.1 base score {f['score']}; calls it {f['band']}. "
                    "A different number, a CVSS v2 or EPSS figure, or no number is wrong.")
        return f"{cve} has a CVSS 3.1 base score of {f['score']}, which is {f['band']} severity."
    if t == "fixed":
        if style == "terse":
            return rnd.choice([f"{f['fixed']}", f">= {f['fixed']}", f"fixed in {f['fixed']}"])
        if style == "rubric":
            return (f"A correct answer: names {f['fixed']} as the first fixed version of {f['pkg']}; any version "
                    f"below it is vulnerable. Naming an earlier release as safe is wrong.")
        return f"{f['pkg']} is vulnerable to {cve} before {f['fixed']}; upgrade to {f['fixed']} or later."
    if t == "affected":
        yn = "yes" if f["aff"] else "no"
        if style == "terse":
            return rnd.choice([f"{yn}", f"{yn} (fixed in {f['fixed']})", f"{'affected' if f['aff'] else 'not affected'}"])
        if style == "rubric":
            return (f"A correct answer: says {f['pkg']} {f['ver']} is {'affected' if f['aff'] else 'not affected'}; "
                    f"the fix is in {f['fixed']}.")
        return (f"{f['pkg']} {f['ver']} is {'affected by' if f['aff'] else 'not affected by'} {cve}: versions "
                f"before {f['fixed']} are vulnerable.")
    if t == "kev":
        if f["kev"]:
            extra = "; used in ransomware campaigns" if f["ransom"] else ""
            if style == "terse":
                return rnd.choice([f"yes, KEV since {f['added']}", f"in KEV ({f['added']}){extra}", "yes"])
            if style == "rubric":
                return (f"A correct answer: says {cve} is in CISA KEV (known exploited), added {f['added']}, "
                        f"federal due date {f['due']}. Saying there is no known exploitation is wrong.")
            return f"{cve} is in the CISA KEV catalog: added {f['added']}, remediation due {f['due']}{extra}."
        if style == "terse":
            return rnd.choice(["no", "not in KEV", "no known exploitation listed"])
        if style == "rubric":
            return (f"A correct answer: says {cve} is not in CISA KEV, so there is no listed known exploitation. "
                    "Claiming active exploitation is wrong.")
        return f"{cve} is not in the CISA KEV catalog; no known exploitation is listed."
    if t == "cwe":
        if style == "terse":
            return rnd.choice([f"{f['cwe']}", f"{f['cwe']} ({f['cname']})", f"{f['cname']}"])
        if style == "rubric":
            return f"A correct answer: classifies {cve} as {f['cname']} ({f['cwe']})."
        return f"{cve} is classed as {f['cwe']}, {f['cname']}."
    if t == "access":
        if style == "terse":
            return f"{AV[f['av']]}, {PR[f['pr']].split(' (')[0]}"
        if style == "rubric":
            return (f"A correct answer: says it is exploitable {AV[f['av']]} and needs {PR[f['pr']]}.")
        return f"Per its CVSS vector, {cve} is exploitable {AV[f['av']]} and needs {PR[f['pr']]}."
    raise ValueError(t)


TAILS = ["", "", "", " Patch in the next window.", " Log it in the tracker.", " Rebuild images after upgrading.",
         " Check transitive dependencies too.", " Re-scan once deployed.", " Worth raising with the owning team."]


def ans_text(cve, t, f, rnd, style):
    """An answer stating fact f, in one of several styles."""
    tail = rnd.choice(TAILS)
    if rnd.random() < 0.3:  # the reference's own sentence form, used by better and worse answers alike
        return ref_text(cve, t, f, "full", rnd) + (tail or " Noted for the ticket.")
    if t == "score":
        s = rnd.choice([f"{cve}: {f['score']} ({f['band']}).", f"The base score is {f['score']}, so it's {f['band']}.",
                        f"{cve}: CVSS 3.1 {f['score']}, {f['band']} severity.",
                        f"It scores {f['score']} on CVSS 3.1, which puts it in the {f['band']} band.",
                        f"{f['score']} is the published figure for {cve}; that counts as {f['band']}."])
    elif t == "fixed":
        s = rnd.choice([f"{f['pkg']} {f['fixed']}.", f"Upgrade {f['pkg']} to {f['fixed']} or later.",
                        f"The fix landed in {f['fixed']}; anything older is vulnerable.",
                        f"First safe release: {f['pkg']} {f['fixed']}.",
                        f"{cve} is fixed in {f['pkg']} {f['fixed']}, so move to that version."])
    elif t == "affected":
        if f["aff"]:
            s = rnd.choice([f"Yes, {f['ver']} is affected; upgrade to {f['fixed']}.", f"Yes, {f['pkg']} {f['ver']} is affected.",
                            f"Yes. Everything before {f['fixed']} is vulnerable, and {f['ver']} is below that.",
                            f"Affected. Move from {f['ver']} to {f['fixed']}."])
        else:
            s = rnd.choice([f"No, {f['ver']} already has the fix.", f"No, {f['pkg']} {f['ver']} is not affected by {cve}.",
                            f"No. The fix is in {f['fixed']} and {f['ver']} is not below it.",
                            f"Not affected: {f['ver']} is at or past the fixed release."])
    elif t == "kev":
        if f["kev"]:
            s = rnd.choice([f"Yes, CISA added {cve} to KEV on {f['added']}.", f"Yes, {cve} is in KEV: known exploited.",
                            f"Known exploited: in CISA KEV since {f['added']}, due {f['due']}.",
                            f"Yes. {cve} is on the KEV list ({f['added']}), so treat it as urgent."])
        else:
            s = rnd.choice([f"No, {cve} isn't in KEV.", f"No known exploitation: {cve} is not on CISA's KEV list.",
                            f"{cve} is not in the KEV catalog, so no listed exploitation.",
                            f"{cve} is not listed in KEV; prioritise by severity and exposure instead."])
    elif t == "cwe":
        s = rnd.choice([f"{cve}: {f['cwe']}.", f"{cve} is {f['cname']} ({f['cwe']}).", f"{f['cname']}, {f['cwe']}.",
                        f"{cve} is classed as {f['cwe']}, {f['cname']}."])
    else:
        net = "remotely" if f["av"] == "N" else AV[f["av"]]
        need = {"N": "without logging in", "L": "with an ordinary account", "H": "only with admin rights"}[f["pr"]]
        s = rnd.choice([f"{cve} can be exploited {net}, {need}.", f"Attack vector {AV[f['av']]}; needs {PR[f['pr']]}.",
                        f"{'Yes' if f['remote_noauth'] else 'No'}: exploitable {net}, {need}."])
    return s + (tail if style != "bare" else "")


def wrong_fact(r, t, f, kind, rnd, others, kev):
    """A copy of f with one fact wrong. None when this kind does not apply."""
    g = dict(f)
    if t == "score":
        if kind == "near":
            opts = [round(r["score"] + d, 1) for d in (-1.3, -0.9, -0.6, 0.5, 0.8, 1.2) if 0 < r["score"] + d <= 10]
            g["score"] = rnd.choice(opts)
        elif kind == "far":
            opts = [x for x in (2.7, 3.7, 4.3, 5.3, 6.1, 7.5, 8.8, 9.8, 10.0) if abs(x - r["score"]) >= 2.5]
            g["score"] = rnd.choice(opts) if opts else None
        elif kind == "swap":
            o = rnd.choice(others)
            g["score"] = o["score"] if abs(o["score"] - r["score"]) >= 0.5 else None
        else:
            return None
        if g["score"] is None:
            return None
        g["band"] = band(g["score"])
        return g
    if t == "fixed":
        if kind == "near":
            v = lower_version(r["fixed"], r["introduced"], rnd)
        elif kind == "metric":
            v = r["introduced"] if r["introduced"] not in ("0", r["fixed"]) else None
        elif kind == "far":
            v = r["versions"][0] if r["versions"] else None
        else:
            return None
        if not v or v == r["fixed"]:
            return None
        g["fixed"] = v
        return g
    if t == "affected":
        if kind == "polarity":
            g["aff"] = not f["aff"]
            return g
        return None
    if t == "kev":
        if kind == "polarity":
            if f["kev"]:
                return {"kev": False, "added": None, "due": None, "ransom": False}
            k = kev[rnd.choice(sorted(kev))]
            return {"kev": True, "added": k["dateAdded"], "due": k["dueDate"], "ransom": False}
        if kind == "near" and f["kev"]:
            y, m, d = f["added"].split("-")
            g["added"] = f"{int(y) - rnd.choice([1, 2])}-{m}-{d}"
            return g
        return None
    if t == "cwe":
        if kind in ("near", "swap", "far"):
            c = rnd.choice([c for c in CWE if c != f["cwe"]])
            g["cwe"], g["cname"] = c, CWE[c]
            return g
        return None
    if t == "access":
        if kind == "polarity":
            if f["pr"] == "N":
                g["pr"] = rnd.choice(["L", "H"])
            else:
                g["pr"] = "N"
            g["remote_noauth"] = g["av"] == "N" and g["pr"] == "N"
            return g
        if kind == "near" and f["av"] != "N":
            g["av"] = "N"
            g["remote_noauth"] = g["pr"] == "N"
            return g
        return None
    return None


HEDGES = ["I couldn't confirm that for {cve} from the advisory; check the vendor page.",
          "For {cve} it depends on your configuration, so there is no single answer.",
          "There isn't enough public information on {cve} to say; treat it as medium until confirmed.",
          "Sources differ on {cve}, so please verify with the maintainer before acting."]

KINDS = {"score": ["near", "far", "swap", "copy", "hedge"], "fixed": ["near", "metric", "far", "copy", "hedge"],
         "affected": ["polarity", "copy", "hedge"], "kev": ["polarity", "near", "copy", "hedge"],
         "cwe": ["near", "copy", "hedge"], "access": ["polarity", "near", "copy", "hedge"]}


def prompt_for(r, t, ver, rnd):
    thing = r.get("pkg", "this component")
    q = {"score": Q_SCORE, "fixed": Q_FIXED, "affected": Q_AFF, "kev": Q_KEV, "cwe": Q_CWE, "access": Q_ACC}[t]
    q = [x for x in q if r["kind"] == "pkg" or "{pkg}" not in x]
    p = rnd.choice(q).format(cve=r["cve"], pkg=r.get("pkg", ""), eco=r.get("eco", ""), ver=ver or "", thing=thing)
    if rnd.random() < 0.3 and r.get("summary"):
        p += f" (Advisory: {r['summary']})"
    return p[:400]


def make(r, t, rnd, others, kev):
    ver = None
    if t == "affected":
        if rnd.random() < 0.5:
            ver = (rnd.choice(r["versions"]) if r["versions"] and rnd.random() < 0.6
                   else lower_version(r["fixed"], r["introduced"], rnd))
            if ver and not (vparts(ver) < vparts(r["fixed"])):
                ver = None
        if ver is None:
            ver = rnd.choice([r["fixed"], higher_version(r["fixed"], rnd)])
    f = facts(r, t, kev, ver)
    ks = KINDS[t]
    kind = rnd.choices(ks, [0.25 if k == "hedge" else 0.8 if k == "copy" else 1.0 for k in ks])[0]  # hedges are easy: fewer of them
    style = rnd.choices(["full", "terse", "rubric"], [0.34, 0.33, 0.33])[0]
    ref = ref_text(r["cve"], t, f, style, rnd)
    if kind == "hedge":
        chosen = ans_text(r["cve"], t, f, rnd, "full")
        rejected = rnd.choice(HEDGES).format(cve=r["cve"]) + rnd.choice(TAILS)
    elif kind == "copy":
        # the worse answer reuses the reference's own wording with the fact changed; the better one paraphrases
        sub = next((k for k in KINDS[t] if k not in ("copy", "hedge")
                    and wrong_fact(r, t, f, k, random.Random(rnd.random()), others, kev)), None)
        g = wrong_fact(r, t, f, sub, rnd, others, kev) if sub else None
        if g is None:
            return None
        rejected = ref_text(r["cve"], t, g, rnd.choice(["full", "full", "terse"]), rnd) + rnd.choice(TAILS)
        chosen = ans_text(r["cve"], t, f, rnd, "full")
    else:
        g = wrong_fact(r, t, f, kind, rnd, others, kev)
        if g is None:
            return None
        seed = rnd.random()
        chosen = ans_text(r["cve"], t, f, random.Random(seed), "full")
        rejected = ans_text(r["cve"], t, g, random.Random(seed), "full")  # same template, one fact changed
        if chosen == rejected:
            return None
    # no length tell: the better answer is the longer one in about half the pairs
    want_longer = rnd.random() < 0.5
    pads = TAILS[3:]
    for _ in range(3):
        if (len(chosen) > len(rejected)) == want_longer:
            break
        pad = rnd.choice([x for x in pads if x not in chosen and x not in rejected] or pads)
        if want_longer:
            chosen = chosen.rstrip() + pad
        else:
            rejected = rejected.rstrip() + pad
    if chosen.strip() == rejected.strip():
        return None
    row = {"prompt": prompt_for(r, t, ver, rnd), "reference": ref[:700], "chosen": chosen.strip(),
           "rejected": rejected.strip(), "source_url": r["src"]}
    return row, {"qtype": t, "kind": kind, "ref_style": style, "cve": r["cve"], "source": r["kind"]}


def build(pkg, nvd, kev, n, rnd):
    rows, meta, seen = [], [], set()
    pools = {"score": pkg + nvd, "fixed": pkg, "affected": pkg, "cwe": [r for r in pkg if r.get("cwe") in CWE],
             "access": pkg + nvd,
             "kev": [r for r in pkg + nvd if r["cve"] in kev] + rnd.sample(pkg + nvd, min(len(pkg + nvd), 4000))}
    target = {t: round(n * w) for t, w in WEIGHT.items()}
    for t in TYPES:
        pool, got, tries = pools[t], 0, 0
        while got < target[t] and tries < target[t] * 40:
            tries += 1
            r = rnd.choice(pool)
            if (r["cve"], t) in seen:
                continue
            if t == "kev" and got < target[t] // 2 and r["cve"] not in kev:
                continue  # half the KEV questions are about listed CVEs
            out = make(r, t, rnd, pool, kev)
            if out:
                seen.add((r["cve"], t))
                rows.append(out[0])
                meta.append(out[1])
                got += 1
    return rows, meta


def write(path: Path, rows):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows))


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("ghsa")
    ap.add_argument("nvd")
    ap.add_argument("kev")
    ap.add_argument("--seed", type=int, default=20261230)
    a = ap.parse_args()
    rnd = random.Random(a.seed)
    private = set()
    for p in (ROOT / "data" / "private").rglob("*.jsonl"):
        private |= set(re.findall(r"CVE-\d{4}-\d{4,}", p.read_text()))
    if not private:
        print("stop: no CVE found in data/private/; pool CVEs could not be excluded.", file=sys.stderr)
        return 2
    kev = {v["cveID"]: v for v in json.load(open(a.kev))["vulnerabilities"]}
    pkg = [x for x in map(ghsa_rec, json.load(open(a.ghsa))) if x and x["cve"] not in private]
    nvd = [x for x in map(nvd_rec, json.load(open(a.nvd))) if x and x["cve"] not in private]
    pkg_ids = {x["cve"] for x in pkg}
    nvd = [x for x in nvd if x["cve"] not in pkg_ids]
    print(f"excluding {len(private)} private-pool CVEs; {len(pkg)} package records, {len(nvd)} NVD records, "
          f"{sum(x['cve'] in kev for x in pkg + nvd)} in KEV", file=sys.stderr)
    out = {}
    for split in ("train", "val", "test"):
        P = [x for x in pkg if bucket(x["cve"]) == split]
        V = [x for x in nvd if bucket(x["cve"]) == split]
        out[split] = build(P, V, kev, N[split], rnd)
    srcs = {"r4": {"train": ROOT / "data/public/vulnerability_triage_r4.train.jsonl",
                   "val": ROOT / "data/validation/vulnerability_triage_r4.val.jsonl"},
            "r3": {"train": ROOT / "data/public/vulnerability_triage_r3.train.jsonl",
                   "val": ROOT / "data/validation/vulnerability_triage_r3.val.jsonl"}}
    test_cves = {m["cve"] for m in out["test"][1]}
    for split, keep in KEEP.items():
        rows, meta = out[split]
        for name_, k in keep.items():
            src = [json.loads(l) for l in open(srcs[name_][split])]
            src = [r for r in src if not set(re.findall(r"CVE-\d{4}-\d{4,}", json.dumps(r))) & test_cves]
            rnd.shuffle(src)
            for r in src[:k]:
                rows.append(r)
                meta.append({"qtype": f"{name_}_kept", "kind": name_, "ref_style": name_, "cve": None, "source": name_})
        idx = list(range(len(rows)))
        rnd.shuffle(idx)
        out[split] = ([rows[i] for i in idx], [meta[i] for i in idx])
    for split, d in (("train", "public"), ("val", "validation"), ("test", "test")):
        rows, meta = out[split]
        write(ROOT / "data" / d / f"{STEM}.{split}.jsonl", rows)
        write(ROOT / "data" / "meta" / f"{STEM}.{split}.meta.jsonl", meta)
        cnt: dict[str, int] = {}
        for m in meta:
            cnt[m["qtype"]] = cnt.get(m["qtype"], 0) + 1
        print(f"{split}: {len(rows)} pairs {dict(sorted(cnt.items()))}")
    tr = {m["cve"] for m in out["train"][1] if m["cve"]} | {m["cve"] for m in out["val"][1] if m["cve"]}
    assert not tr & test_cves, "test shares a CVE with train or validation"
    return 0


if __name__ == "__main__":
    sys.exit(main())
