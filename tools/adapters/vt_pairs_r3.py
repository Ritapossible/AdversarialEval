#!/usr/bin/env python3
"""Preference pairs for the r3 VULNERABILITY_TRIAGE judgment adapter, from public NVD records.

Why r3. The r2 adapter (registration 2065) won 25 of 30 node pairs against champion 1439's 24: the
node's pairs are written by many pool contributors, in styles r2 never trained on. r2's data (see
vt_pairs.py) had one family of mistakes (a wrong number in the same answer style) and four answer
styles. r3 keeps that and widens what a contributor might write:

  prompts     bare id, lower-case id, the raw request object, SOC and patch-queue questions
  references  bare number, vector line, severity first, markdown, plus r2's four
  answers     long analyst write-ups with the score in the middle and other numbers around it,
              bullet lists, "9.8/10", YAML, plus r2's styles
  mistakes    r2's (CNA score as NVD's, v2/v4 score, EPSS, another CVE's score, near miss, refusal)
              and: a vague answer with no number, an answer about the wrong CVE, a rounded or
              approximate score, a range, a percentage, and NVD and CNA scores swapped (the answer
              names both numbers but gives each to the wrong scorer)
  layouts     same style; terse right vs long wrong; long right vs terse wrong; right answer that
              also quotes the CNA/v2 numbers (so "the first number" is not a shortcut)

The test split uses only 2025 CVEs (train and validation never see that year) and adds two prompt,
two reference and two answer styles that training never sees. CVEs in our private pool batches and
in r2's test set are excluded.

    python tools/adapters/vt_pairs_r3.py records.json unscored.json [--seed 20261228]
"""
from __future__ import annotations

import argparse
import json
import random
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
STEM = "vulnerability_triage_r3"
N = {"train": 960, "val": 120, "test": 150}
TEST_YEAR = "2025"


class Claim(str):
    """A non-number answer ("roughly 8", "75%") that fills the score slot of any answer style, so the
    right and wrong answers share their wording; .num is the score it hints at, for the severity word."""
    num: float

    def __new__(cls, text, num):
        o = super().__new__(cls, text)
        o.num = num
        return o


def sev(s) -> str:
    s = getattr(s, "num", s)
    return "NONE" if s == 0 else "LOW" if s < 4 else "MEDIUM" if s < 7 else "HIGH" if s < 9 else "CRITICAL"


def short(desc: str, n: int = 160) -> str:
    d = re.sub(r"\s+", " ", desc or "").strip()
    return (d[:n].rsplit(" ", 1)[0] + "...") if len(d) > n else d


# ---------------------------------------------------------------- prompts
PROMPTS_TRAIN = [
    "What is the CVSS v3.1 base score of {cve}?",
    "Give the NVD CVSS v3.1 base score for {cve}.",
    "Triage {cve}: what CVSS v3.1 base score did NVD assign?",
    "For our patch queue, what is the CVSS 3.1 base score of {cve} ({desc})?",
    "{cve} came up in a scan. What is its CVSS v3.1 base score according to NVD?",
    "Look up {cve} and report its CVSS v3.1 base score (the NVD primary score).",
    "Vulnerability {cve}: {desc} What is the NVD CVSS v3.1 base score?",
    "How severe is {cve}? Answer with its CVSS v3.1 base score from NVD.",
    "{cve}",
    "{lcve}",
    '{{"cve_id": "{cve}"}}',
    "cvss base score {lcve}",
    "Our SOC flagged {cve} on three hosts. What base score does NVD give it under CVSS 3.1?",
    "Is {cve} critical? Give the NVD CVSS v3.1 base score.",
    "What's the CVSS 3.1 score for {cve}? Not EPSS, the base score.",
]
PROMPTS_TEST = PROMPTS_TRAIN + [
    "Request: cve_id={cve}. Return the CVSS v3.1 base score.",
    "Before we decide on an emergency change window: {cve} ({desc}). What is NVD's CVSS v3.1 base score?",
]


# ---------------------------------------------------------------- references (truth)
def ref_kv(r):
    return f"cvss_base_score={r['nvd'][0]}"


def ref_sentence(r):
    return f"The NVD primary CVSS v3.1 base score for {r['id']} is {r['nvd'][0]} ({r['nvd'][2]})."


def ref_record(r):
    other = []
    if r["cna"] and r["cna"][0][1] != r["nvd"][0]:
        other.append(f"the CNA's v3.1 score {r['cna'][0][1]}")
    if r["v2"]:
        other.append(f"the CVSS v2 score {r['v2'][0]}")
    note = f" Also on record but not the answer: {'; '.join(other)}." if other else ""
    return (f"NVD record for {r['id']}: NVD's own CVSS v3.1 base score is {r['nvd'][0]} ({r['nvd'][2]}), "
            f"vector {r['nvd'][1]}. This is the answer.{note}")


def ref_json(r):
    return json.dumps({"cve_id": r["id"], "cvss_base_score": r["nvd"][0], "severity": r["nvd"][2], "source": "NVD"})


def ref_number(r):
    return f"{r['nvd'][0]}"


def ref_vector(r):
    return f"{r['id']} | NVD | {r['nvd'][1]} | base {r['nvd'][0]} | {r['nvd'][2].lower()}"


def ref_sev_first(r):
    return f"{r['nvd'][2].title()} ({r['nvd'][0]}) per NVD, CVSS v3.1."


def ref_markdown(r):
    return f"**{r['id']}**\n- NVD CVSS v3.1 base score: **{r['nvd'][0]}**\n- Severity: {r['nvd'][2]}"


def ref_yaml(r):          # test only
    return f"cve: {r['id']}\nscorer: NVD\ncvss_v31_base: {r['nvd'][0]}\nseverity: {r['nvd'][2].lower()}"


def ref_analyst(r):       # test only
    return (f"{r['id']} ({short(r['desc'], 120)}) is scored {r['nvd'][0]} by NVD under CVSS v3.1, "
            f"which puts it at {r['nvd'][2].lower()} severity. That NVD score is the expected answer.")


REFS_TRAIN = [ref_kv, ref_sentence, ref_record, ref_json, ref_number, ref_vector, ref_sev_first, ref_markdown]
REFS_TEST = REFS_TRAIN + [ref_yaml, ref_analyst]


# ---------------------------------------------------------------- answers
# Each answer style takes (cve, value, vector, desc, extra). value None means "no score found";
# a string value is a non-number claim (vague, a range, "about 10"), written in that style.
def _val(v):
    return v if isinstance(v, str) else f"{v}"


def ans_json(cve, v, vec, desc, x):
    if v is None:
        return json.dumps({"cvss_base_score": None, "verified": False, "answer": f"No CVSS v3.1 score was found for {cve}."})
    return json.dumps({"cvss_base_score": v, "answer": f"{cve} has a CVSS 3.1 base score of {v} ({sev(v)}), scored by NVD."})


def ans_json_full(cve, v, vec, desc, x):
    if v is None:
        return json.dumps({"answer": f"{cve}: NVD has no CVSS v3.1 base score on record; nothing was guessed.",
                           "cvss_base_score": None, "verified": False, "epss": x["epss"]})
    return json.dumps({"answer": f"{cve} is rated {v} ({sev(v)}) under CVSS v3.1.", "cvss_base_score": v,
                       "severity": sev(v), "vector": vec, "source": "NVD", "epss": x["epss"]})


def ans_kv(cve, v, vec, desc, x):
    if v is None:
        return f"cvss_base_score=null\n{cve}: no CVSS v3.1 score on record."
    return f"cvss_base_score={v}\n{cve}: CVSS 3.1, {sev(v)}, source NVD, vector {vec}"


BANDS = {"LOW": (0.1, 3.9), "MEDIUM": (4.0, 6.9), "HIGH": (7.0, 8.9), "CRITICAL": (9.0, 10.0), "NONE": (0.0, 0.0)}


def band(v, x):
    if not x.get("band"):
        return ""
    lo, hi = BANDS[sev(v)]
    return " " + x["band"].format(s=sev(v), lo=lo, hi=hi)


def ans_text(cve, v, vec, desc, x):
    if v is None:
        return f"I could not find a CVSS v3.1 base score for {cve}."
    return f"The CVSS v3.1 base score of {cve} is {v}, which is {sev(v)} severity.{band(v, x)}"


def ans_analyst(cve, v, vec, desc, x):
    """A long write-up: description, the score in the middle, other numbers around it, advice."""
    head = f"Summary of {cve}: {short(desc, 200)}"
    if v is None:
        mid = "NVD has not published its own CVSS v3.1 assessment yet, so there is no base score to report."
    else:
        mid = (f"NVD scores it {v} under CVSS v3.1 ({sev(v)}), vector {vec}. "
               f"The EPSS probability is {x['epss']}, which is a different measure from the base score.{band(v, x)}")
    tail = (f"Recommendation: check exposure on internet-facing systems first, apply the vendor fix, and "
            f"re-scan within {x['days']} days.")
    return f"{head}\n\n{mid}\n\n{tail}"


def ans_bullets(cve, v, vec, desc, x):
    if v is None:
        return f"- CVE: {cve}\n- CVSS v3.1 base score: not assigned by NVD\n- Note: no score guessed"
    return f"- CVE: {cve}\n- CVSS v3.1 base score: {v}\n- Severity: {sev(v).title()}{band(v, x)}\n- Scored by: NVD"


def ans_of10(cve, v, vec, desc, x):
    if v is None:
        return f"{cve}: no NVD v3.1 score yet."
    return f"{cve}: {v}/10 ({sev(v).lower()})"


def ans_yaml(cve, v, vec, desc, x):
    if v is None:
        return f"cve_id: {cve}\ncvss_base_score: null\nnote: NVD has not scored it"
    return f"cve_id: {cve}\ncvss_base_score: {v}\nseverity: {sev(v)}\nsource: NVD"


def ans_terse(cve, v, vec, desc, x):
    return json.dumps({"cvss_base_score": v})


def ans_table(cve, v, vec, desc, x):     # test only
    val = "n/a" if v is None else _val(v)
    return f"| CVE | CVSS 3.1 | Source |\n|---|---|---|\n| {cve} | {val} | NVD |"


def ans_report(cve, v, vec, desc, x):    # test only
    val = "not scored by NVD" if v is None else _val(v)
    return f"## {cve}\n\n**Base score (CVSS v3.1):** {val}\n\n{short(desc, 180)}"


ANS_TRAIN = [ans_json, ans_json_full, ans_kv, ans_text, ans_analyst, ans_bullets, ans_of10, ans_yaml]
ANS_TEST = ANS_TRAIN + [ans_table, ans_report]


# ---------------------------------------------------------------- mistakes
def wrong_values(r, pool, rnd):
    """(flaw, value, vector) for the rejected answer. A string value is a non-number claim."""
    s, vec = r["nvd"][0], r["nvd"][1]
    out = []
    if r["cna"] and r["cna"][0][1] != s:
        out.append(("cna_score", r["cna"][0][1], r["cna"][0][2]))
        out.append(("swapped_attribution", "SWAP", vec))
    if r["v2"] and r["v2"][0] != s:
        out.append(("v2_score", r["v2"][0], vec))
    if r["v40"] and r["v40"][0] != s:
        out.append(("v4_score", r["v40"][0], vec))
    # an EPSS probability reported as the score, with the severity word of the real score beside it
    e = round(rnd.uniform(0.0005, 0.95), 4)
    out.append(("epss_as_score", Claim(f"{e}", s), vec))
    other = rnd.choice([p for p in pool if p["nvd"][0] != s])
    out.append(("other_cve_score", other["nvd"][0], other["nvd"][1]))
    out.append(("wrong_cve", ("OTHER", other), other["nvd"][1]))
    near = round(min(10.0, max(0.1, s + rnd.choice([-1.5, -1.0, -0.7, -0.5, -0.3, 0.3, 0.5, 0.8, 1.2]))), 1)
    if near != s:
        out.append(("near_miss", near, vec))
    out.append(("refusal", None, vec))
    pick = rnd.choice
    out.append(("vague_no_number", Claim(pick([
        "not pinned down yet, but it looks serious", "unclear without the vendor advisory",
        "high, judging by the attack vector", "to be confirmed; treat it as urgent",
        "not something I could confirm"]), s), vec))
    rounded = float(round(s)) if round(s) != s else round(min(10.0, s + 0.5))
    if rounded != s:
        out.append(("rounded_or_approx", Claim(pick(["about", "roughly", "around", "approximately", "close to", "~"])
                                               + f" {rounded:g}", rounded), vec))
    lo, hi = max(0.0, s - pick([1, 2])), min(10.0, s + pick([1, 2]))
    out.append(("range", Claim(pick([f"{lo:g} to {hi:g}",
                                     f"in the {lo:g}-{hi:g} range", f"between {lo:g} and {hi:g}"]), s), vec))
    out.append(("percent", Claim(f"{int(round(s * 10))}%", s), vec))
    return out


def render(style, cve, v, vec, desc, x, r, flaw):
    """The answer text; the two compound mistakes are written here."""
    if flaw == "wrong_cve":
        other = v[1]
        return style(other["id"], other["nvd"][0], other["nvd"][1], other["desc"], x)
    if flaw == "swapped_attribution":   # the right answer's sentence with NVD's and the CNA's scores swapped
        return mentions_both(r, x, s=r["cna"][0][1], cna_shown=r["nvd"][0])
    return style(cve, v, vec, desc, x)


def mentions_both(r, x, s=None, cna_shown=None):
    """An answer that also names the CNA and v2 numbers, so the first number is not a shortcut. With s,
    the same sentence carrying a wrong value as NVD's."""
    s = r["nvd"][0] if s is None else s
    parts = []
    if r["cna"] and r["cna"][0][1] != r["nvd"][0]:
        parts.append(f"the CNA ({r['cna'][0][0]}) scores it {r['cna'][0][1] if cna_shown is None else cna_shown}")
    if r["v2"]:
        parts.append(f"the old CVSS v2 score is {r['v2'][0]}")
    lead = (", ".join(parts) + ", but ") if parts else ""
    return f"For {r['id']}, {lead}NVD's own CVSS v3.1 base score is {s} ({sev(s)})."


# ---------------------------------------------------------------- unscored CVEs: null is right
def ref_unscored(r, rnd):
    return rnd.choice([
        f"NVD has not assigned a CVSS v3.1 base score to {r['id']} (NVD status: {r['status']}). "
        f"The only v3.1 score on record is the CNA's ({r['cna'][0][1]}), which is not NVD's score. Correct answer: null.",
        f"cvss_base_score=null (NVD has not scored {r['id']}; CNA score {r['cna'][0][1]} is not the NVD primary score)",
        json.dumps({"cve_id": r["id"], "cvss_base_score": None, "note": "no NVD primary v3.1 score"}),
        "null",
    ])


def pick_prompt(prompts, r, rnd):
    return rnd.choice(prompts).format(cve=r["id"], lcve=r["id"].lower(), desc=short(r["desc"]))


def build_unscored(records, split, n, rnd, prompts, answers, used):
    rows, meta = [], []
    for r in records:
        if len(rows) >= n:
            break
        prompt = pick_prompt([p for p in prompts if "{desc}" not in p], r, rnd)
        if prompt in used:
            continue
        style = rnd.choice([a for a in answers if a is not ans_terse])
        x = {"epss": round(rnd.uniform(0.0004, 0.6), 4), "days": rnd.choice([3, 7, 14])}
        good = style(r["id"], None, None, r["desc"], x)
        bad = style(r["id"], r["cna"][0][1], r["cna"][0][2], r["desc"], x)
        used.add(prompt)
        rows.append(row(prompt, ref_unscored(r, rnd), good, bad, r))
        meta.append({"cve": r["id"], "split": split, "flaw": "cna_score_when_nvd_unscored", "reference_style": "ref_unscored",
                     "answer_style": style.__name__, "layout": "same_style", "nvd_score": None,
                     "wrong_value": r["cna"][0][1]})
    return rows, meta


def row(prompt, truth, good, bad, r):
    return {"prompt": prompt, "truth": truth, "chosen": good, "rejected": bad, "label_kind": "preference_pair",
            "provenance": {"source_kind": "vulnerability_database", "source_url": f"https://nvd.nist.gov/vuln/detail/{r['id']}"}}


def build(records, split, n, rnd, prompts, refs, answers, used):
    rows, meta = [], []
    flaws_seen: dict[str, int] = {}
    for r in records:
        if len(rows) >= n:
            break
        prompt = pick_prompt(prompts, r, rnd)
        if prompt in used:
            continue
        cands = wrong_values(r, records, rnd)
        cands.sort(key=lambda c: (flaws_seen.get(c[0], 0), rnd.random()))
        flaw, wv, wvec = cands[0]
        ref = rnd.choice(refs)
        style = rnd.choice(answers)
        x = {"epss": round(rnd.uniform(0.0004, 0.9), 4), "days": rnd.choice([3, 7, 14]),
             "band": rnd.choice([None, None, "({s} covers about {lo} to {hi})", "({s} is anything between {lo} and {hi})",
                                 "(roughly, {s} runs {lo} to {hi})", "(the {s} band: {lo}-{hi})"])}
        good = style(r["id"], r["nvd"][0], r["nvd"][1], r["desc"], x)
        bad = render(style, r["id"], wv, wvec, r["desc"], x, r, flaw)
        layout = "same_style"
        roll = rnd.random()
        if flaw == "swapped_attribution":
            good, layout = mentions_both(r, x), "right_names_other_scores"
        elif roll < 0.10:
            good, layout = ans_terse(r["id"], r["nvd"][0], None, None, x), "terse_right"
        elif roll < 0.23 and wv is not None and not isinstance(wv, tuple):
            bad, layout = ans_terse(r["id"], wv, None, None, x), "terse_wrong"
        elif roll < 0.32 and (r["cna"] and r["cna"][0][1] != r["nvd"][0] or r["v2"]):
            good, layout = mentions_both(r, x), "right_names_other_scores"
            if flaw not in ("wrong_cve", "refusal"):   # the wrong answer quotes them too
                bad, layout = mentions_both(r, x, wv), "both_name_other_scores"
        if good == bad:
            continue
        flaws_seen[flaw] = flaws_seen.get(flaw, 0) + 1
        used.add(prompt)
        rows.append(row(prompt, ref(r), good, bad, r))
        meta.append({"cve": r["id"], "split": split, "flaw": flaw, "reference_style": ref.__name__,
                     "answer_style": style.__name__, "layout": layout, "nvd_score": r["nvd"][0],
                     "wrong_value": wv if not isinstance(wv, tuple) else wv[1]["id"]})
    if len(rows) < n:
        raise SystemExit(f"{split}: only {len(rows)} of {n} pairs could be built")
    return rows, meta


def write(path: Path, rows):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows))


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("records")
    ap.add_argument("unscored")
    ap.add_argument("--seed", type=int, default=20261228)
    a = ap.parse_args()
    rnd = random.Random(a.seed)
    private = set()
    for p in (ROOT / "data" / "private").rglob("*.jsonl"):
        private |= set(re.findall(r"CVE-\d{4}-\d{4,}", p.read_text()))
    if not private:
        print("stop: no CVE found in data/private/ (a fresh clone?); pool CVEs could not be excluded.", file=sys.stderr)
        return 2
    r2_test = set()
    for p in (ROOT / "data" / "test").glob("vulnerability_triage.test.jsonl"):
        r2_test |= set(re.findall(r"CVE-\d{4}-\d{4,}", p.read_text()))
    skip = private | r2_test
    print(f"excluding {len(private)} private-pool CVE(s) and {len(r2_test)} r2 test CVE(s)", file=sys.stderr)
    recs = [r for r in json.load(open(a.records)) if r["id"] not in skip and r["nvd"][0] is not None]
    test_pool = [r for r in recs if r["id"].startswith(f"CVE-{TEST_YEAR}-")]
    rest = [r for r in recs if not r["id"].startswith(f"CVE-{TEST_YEAR}-")]
    rnd.shuffle(test_pool)
    rnd.shuffle(rest)
    uns = [r for r in json.load(open(a.unscored)) if r["id"] not in skip and r["cna"]]
    uns_test = [r for r in uns if r["id"].startswith(f"CVE-{TEST_YEAR}-")]
    uns_rest = [r for r in uns if not r["id"].startswith(f"CVE-{TEST_YEAR}-")]
    rnd.shuffle(uns_rest)
    rnd.shuffle(uns_test)
    used: set[str] = set()
    k = {s: n // 8 for s, n in N.items()}
    cut = len(rest) * 4 // 5
    tr, trm = build(rest[:cut], "train", N["train"] - k["train"], rnd, PROMPTS_TRAIN, REFS_TRAIN, ANS_TRAIN, used)
    va, vam = build(rest[cut:], "val", N["val"] - k["val"], rnd, PROMPTS_TRAIN, REFS_TRAIN, ANS_TRAIN, used)
    te, tem = build(test_pool, "test", N["test"] - k["test"], rnd, PROMPTS_TEST, REFS_TEST, ANS_TEST, used)
    half = len(uns_rest) * 4 // 5
    for rows, meta, src, split, pr, an in (
            (tr, trm, uns_rest[:half], "train", PROMPTS_TRAIN, ANS_TRAIN),
            (va, vam, uns_rest[half:], "val", PROMPTS_TRAIN, ANS_TRAIN),
            (te, tem, uns_test, "test", PROMPTS_TEST, ANS_TEST)):
        x, xm = build_unscored(src, split, k[split], rnd, pr, an, used)
        rows += x
        meta += xm
        order = list(range(len(rows)))
        rnd.shuffle(order)
        rows[:] = [rows[i] for i in order]
        meta[:] = [meta[i] for i in order]
    for split, rows, meta, d in (("train", tr, trm, "public"), ("val", va, vam, "validation"), ("test", te, tem, "test")):
        write(ROOT / "data" / d / f"{STEM}.{split}.jsonl", rows)
        write(ROOT / "data" / "meta" / f"{STEM}.{split}.meta.jsonl", meta)
        flaws: dict[str, int] = {}
        for m in meta:
            flaws[m["flaw"]] = flaws.get(m["flaw"], 0) + 1
        print(f"{split}: {len(rows)} pairs, flaws {dict(sorted(flaws.items()))}")
    cves = [set(m["cve"] for m in x) for x in (trm, vam, tem)]
    assert not (cves[0] & cves[1] or cves[0] & cves[2] or cves[1] & cves[2]), "splits share a CVE"
    return 0


if __name__ == "__main__":
    sys.exit(main())
