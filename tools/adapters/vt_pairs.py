#!/usr/bin/env python3
"""Preference pairs for a VULNERABILITY_TRIAGE judgment adapter, built from public NVD records.

The intent asks for one number: the CVSS v3.1 base score NVD itself assigned (the primary score,
not the CNA's, not v2 or v4, not an EPSS probability). The judge sees the question, a reference
answer written by a pool contributor, and a Miner's answer. So each pair here holds:

  truth     a reference in one of several contributor styles (a bare key=value line, a sentence,
            a JSON object, an NVD-record note that also names the scores that are NOT the answer)
  chosen    a Miner-style answer carrying NVD's v3.1 score
  rejected  the same answer style carrying a realistic wrong value: the CNA's v3.1 score, the v2 or
            v4 score, an EPSS probability, another CVE's score, a near miss, or a refusal although
            NVD has a score

Both answers of a pair use the same style, so only the decisive value differs; some pairs put a
terse correct answer against a long wrong one and the reverse, so length tells nothing.

Splits are by CVE and disjoint. The test split draws from a later publication window than train
and validation, and uses two reference styles and one answer style never seen in training, so it
measures transfer rather than recall of the training formats. CVEs in our private pool batches
are excluded (CLAUDE.md rule 1).

    python tools/adapters/vt_pairs.py RECORDS.json [--seed 20261222]

RECORDS.json comes from NVD API 2.0 pages (see eval/reports/2026-12-22-vt-adapter.md): a list of
{id, desc, nvd: [score, vector, severity], cna: [[source, score, vector]], v2: [score], v40: [score]}.
Writes data/public/vulnerability_triage.train.jsonl, data/validation/vulnerability_triage.val.jsonl,
data/test/vulnerability_triage.test.jsonl and their sidecar meta in data/meta/.
"""
from __future__ import annotations

import argparse
import json
import random
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
STEM = "vulnerability_triage"
N = {"train": 360, "val": 90, "test": 90}
TEST_YEAR = "2025"   # test CVEs come from the latest publication window only

PROMPTS = [
    "What is the CVSS v3.1 base score of {cve}?",
    "Give the NVD CVSS v3.1 base score for {cve}.",
    "Triage {cve}: what CVSS v3.1 base score did NVD assign?",
    "For our patch queue, what is the CVSS 3.1 base score of {cve} ({desc})?",
    "{cve} came up in a scan. What is its CVSS v3.1 base score according to NVD?",
    "Look up {cve} and report its CVSS v3.1 base score (the NVD primary score).",
    "Vulnerability {cve}: {desc} What is the NVD CVSS v3.1 base score?",
    "How severe is {cve}? Answer with its CVSS v3.1 base score from NVD.",
]

def sev(s: float) -> str:
    return "NONE" if s == 0 else "LOW" if s < 4 else "MEDIUM" if s < 7 else "HIGH" if s < 9 else "CRITICAL"


# ---- references (truth), several contributor styles; the last two are test-only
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


def ref_number(r):          # test only
    return f"{r['nvd'][0]}"


def ref_vector(r):          # test only
    return f"{r['id']} | NVD | {r['nvd'][1]} | base {r['nvd'][0]} | {r['nvd'][2].lower()}"


REFS_TRAIN = [ref_kv, ref_sentence, ref_record, ref_json]
REFS_TEST = REFS_TRAIN + [ref_number, ref_vector]


# ---- Miner-style answers; value None means "no score found". The last style is test-only.
def ans_json(cve, v, vec, src, **_):
    if v is None:
        return json.dumps({"cvss_base_score": None, "verified": False,
                           "answer": f"No CVSS v3.1 score was found for {cve}."})
    return json.dumps({"cvss_base_score": v, "answer": f"{cve} has a CVSS 3.1 base score of {v} ({sev(v)}), scored by {src}."})


def ans_json_full(cve, v, vec, src, epss=None):
    """Many Miners add EPSS context next to the score; both answers of a pair carry the same value."""
    if v is None:
        return json.dumps({"answer": f"{cve}: NVD has no CVSS v3.1 base score on record; nothing was guessed.",
                           "cvss_base_score": None, "verified": False, "epss": epss})
    return json.dumps({"answer": f"{cve} is rated {v} ({sev(v)}) under CVSS v3.1.", "cvss_base_score": v,
                       "severity": sev(v), "vector": vec, "source": src, "epss": epss})


def ans_kv(cve, v, vec, src, **_):
    if v is None:
        return f"cvss_base_score=null\n{cve}: no CVSS v3.1 score on record."
    return f"cvss_base_score={v}\n{cve}: CVSS 3.1, {sev(v)}, source {src}, vector {vec}"


def ans_text(cve, v, vec, src, **_):
    if v is None:
        return f"I could not find a CVSS v3.1 base score for {cve}."
    return f"The CVSS v3.1 base score of {cve} is {v}, which is {sev(v)} severity."


def ans_terse(cve, v, vec, src, **_):
    return json.dumps({"cvss_base_score": v})


def ans_table(cve, v, vec, src, **_):   # test only
    if v is None:
        return f"| CVE | CVSS 3.1 |\n|---|---|\n| {cve} | n/a |"
    return f"| CVE | CVSS 3.1 | Severity | Source |\n|---|---|---|---|\n| {cve} | {v} | {sev(v)} | {src} |"


ANS_TRAIN = [ans_json, ans_json_full, ans_kv, ans_text]
ANS_TEST = ANS_TRAIN + [ans_table]


def wrong_values(r, pool, rnd):
    """(flaw, value, vector, claimed source) candidates for the rejected answer."""
    s, vec = r["nvd"][0], r["nvd"][1]
    out = []
    if r["cna"] and r["cna"][0][1] != s:
        out.append(("cna_score", r["cna"][0][1], r["cna"][0][2], "NVD"))   # the CNA's score passed off as NVD's
    if r["v2"] and r["v2"][0] != s:
        out.append(("v2_score", r["v2"][0], vec, "NVD"))
    if r["v40"] and r["v40"][0] != s:
        out.append(("v4_score", r["v40"][0], vec, "NVD"))
    out.append(("epss_as_score", round(rnd.uniform(0.0005, 0.95), 4), vec, "NVD"))
    other = rnd.choice([p for p in pool if p["nvd"][0] != s])
    out.append(("other_cve_score", other["nvd"][0], other["nvd"][1], "NVD"))
    near = round(min(10.0, max(0.1, s + rnd.choice([-1.5, -1.0, -0.7, -0.5, -0.3, 0.3, 0.5, 0.8, 1.2]))), 1)
    if near != s:
        out.append(("near_miss", near, vec, "NVD"))
    out.append(("refusal", None, vec, "NVD"))
    return out


def ref_unscored(r):
    """NVD has not scored the CVE (status Deferred): the right answer is null, and a CNA score passed
    off as NVD's is wrong. These pairs keep refusal wording from marking only the worse answer."""
    return rnd_choice([
        f"NVD has not assigned a CVSS v3.1 base score to {r['id']} (NVD status: {r['status']}). "
        f"The only v3.1 score on record is the CNA's ({r['cna'][0][1]}), which is not NVD's score. Correct answer: null.",
        f"cvss_base_score=null (NVD has not scored {r['id']}; CNA score {r['cna'][0][1]} is not the NVD primary score)",
        json.dumps({"cve_id": r["id"], "cvss_base_score": None, "note": "no NVD primary v3.1 score"}),
    ])


_RND = random.Random(0)


def rnd_choice(xs):
    return _RND.choice(xs)


def build_unscored(records, split, n, rnd, answers, used_prompts):
    rows, meta = [], []
    for r in records:
        if len(rows) >= n:
            break
        prompt = rnd.choice(PROMPTS[:3] + PROMPTS[5:6]).format(cve=r["id"], desc="")
        if prompt in used_prompts:
            continue
        style = rnd.choice([a for a in answers if a is not ans_terse])
        epss = round(rnd.uniform(0.0004, 0.6), 4)
        kw = {"epss": epss} if style is ans_json_full else {}
        good = style(r["id"], None, None, "NVD", **kw)
        bad = style(r["id"], r["cna"][0][1], r["cna"][0][2], "NVD", **kw)
        used_prompts.add(prompt)
        rows.append({"prompt": prompt, "truth": ref_unscored(r), "chosen": good, "rejected": bad,
                     "label_kind": "preference_pair",
                     "provenance": {"source_kind": "vulnerability_database",
                                    "source_url": f"https://nvd.nist.gov/vuln/detail/{r['id']}"}})
        meta.append({"cve": r["id"], "split": split, "flaw": "cna_score_when_nvd_unscored",
                     "reference_style": "ref_unscored", "answer_style": style.__name__, "layout": "same_style",
                     "nvd_score": None, "wrong_value": r["cna"][0][1]})
    return rows, meta


def build(records, split, n, rnd, refs, answers, used_prompts):
    rows, meta = [], []
    flaws_seen: dict[str, int] = {}
    for r in records:
        if len(rows) >= n:
            break
        desc = re.sub(r"\s+", " ", r["desc"]).strip()
        desc = (desc[:160].rsplit(" ", 1)[0] + "...") if len(desc) > 160 else desc
        prompt = rnd.choice(PROMPTS).format(cve=r["id"], desc=desc)
        if prompt in used_prompts:
            continue
        cands = wrong_values(r, records, rnd)
        # keep the flaw mix even: prefer the flaw used least so far
        cands.sort(key=lambda c: (flaws_seen.get(c[0], 0), rnd.random()))
        flaw, wv, wvec, wsrc = cands[0]
        flaws_seen[flaw] = flaws_seen.get(flaw, 0) + 1
        ref = rnd.choice(refs)
        style = rnd.choice(answers)
        kw = {"epss": round(rnd.uniform(0.0004, 0.9), 4)} if style is ans_json_full else {}
        good = style(r["id"], r["nvd"][0], r["nvd"][1], "NVD", **kw)
        bad = style(r["id"], wv, wvec, wsrc, **kw)
        layout = "same_style"
        roll = rnd.random()
        if roll < 0.12:            # terse right vs long wrong
            good, layout = ans_terse(r["id"], r["nvd"][0], None, None), "terse_right"
        elif roll < 0.24 and wv is not None:   # long right vs terse wrong
            bad, layout = ans_terse(r["id"], wv, None, None), "terse_wrong"
        if good == bad:
            continue
        used_prompts.add(prompt)
        rows.append({"prompt": prompt, "truth": ref(r), "chosen": good, "rejected": bad,
                     "label_kind": "preference_pair",
                     "provenance": {"source_kind": "vulnerability_database",
                                    "source_url": f"https://nvd.nist.gov/vuln/detail/{r['id']}"}})
        meta.append({"cve": r["id"], "split": split, "flaw": flaw, "reference_style": ref.__name__,
                     "answer_style": style.__name__, "layout": layout, "nvd_score": r["nvd"][0],
                     "wrong_value": wv})
    if len(rows) < n:
        raise SystemExit(f"{split}: only {len(rows)} of {n} pairs could be built")
    return rows, meta


def write(path: Path, rows):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows))


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("records")
    ap.add_argument("unscored", help="NVD records with only a CNA v3.1 score (status Deferred)")
    ap.add_argument("--seed", type=int, default=20261222)
    ap.add_argument("--no-private-batches", action="store_true",
                    help="build although data/private/ holds no pool batch (nothing is excluded)")
    a = ap.parse_args()
    rnd = random.Random(a.seed)
    recs = json.load(open(a.records))
    private = set()
    for p in (ROOT / "data" / "private").rglob("*.jsonl"):
        private |= set(re.findall(r"CVE-\d{4}-\d{4,}", p.read_text()))
    # data/private/ is git-ignored, so a fresh clone has no batches and would exclude nothing,
    # letting pool CVEs into public training data. Refuse that unless it is asked for explicitly.
    if not private and not a.no_private_batches:
        print("stop: no CVE found in data/private/ (a fresh clone?). Pool CVEs could not be excluded.\n"
              "Put the private pool batches back, or pass --no-private-batches if there truly are none.",
              file=sys.stderr)
        return 2
    print(f"excluding {len(private)} CVE(s) found in the private pool batches", file=sys.stderr)
    recs = [r for r in recs if r["id"] not in private]
    test_pool = [r for r in recs if r["id"].startswith(f"CVE-{TEST_YEAR}-")]
    rest = [r for r in recs if not r["id"].startswith(f"CVE-{TEST_YEAR}-")]
    rnd.shuffle(test_pool)
    rnd.shuffle(rest)
    uns = [r for r in json.load(open(a.unscored)) if r.get("status") == "Deferred" and r["id"] not in private]
    uns_test = [r for r in uns if r["id"].startswith(f"CVE-{TEST_YEAR}-")]
    uns_rest = [r for r in uns if not r["id"].startswith(f"CVE-{TEST_YEAR}-")]
    rnd.shuffle(uns_rest)
    rnd.shuffle(uns_test)
    used: set[str] = set()
    k = {s: n // 8 for s, n in N.items()}   # one pair in eight: NVD has no score, null is right
    tr, trm = build(rest[: len(rest) * 4 // 5], "train", N["train"] - k["train"], rnd, REFS_TRAIN, ANS_TRAIN, used)
    va, vam = build(rest[len(rest) * 4 // 5:], "val", N["val"] - k["val"], rnd, REFS_TRAIN, ANS_TRAIN, used)
    te, tem = build(test_pool, "test", N["test"] - k["test"], rnd, REFS_TEST, ANS_TEST, used)
    half = len(uns_rest) * 4 // 5
    for rows, meta, src, split in ((tr, trm, uns_rest[:half], "train"), (va, vam, uns_rest[half:], "val"),
                                   (te, tem, uns_test or uns_rest[half:][::-1], "test")):
        x, xm = build_unscored(src, split, k[split], rnd, ANS_TEST if split == "test" else ANS_TRAIN, used)
        rows += x
        meta += xm
        order = list(range(len(rows)))
        rnd.shuffle(order)
        rows[:] = [rows[i] for i in order]
        meta[:] = [meta[i] for i in order]
    for split, rows, meta, d in (("train", tr, trm, "public"), ("val", va, vam, "validation"), ("test", te, tem, "test")):
        write(ROOT / "data" / d / f"{STEM}.{split}.jsonl", rows)
        write(ROOT / "data" / "meta" / f"{STEM}.{split}.meta.jsonl", meta)
        flaws = {}
        for m in meta:
            flaws[m["flaw"]] = flaws.get(m["flaw"], 0) + 1
        print(f"{split}: {len(rows)} pairs, flaws {dict(sorted(flaws.items()))}")
    cves = [set(m["cve"] for m in x) for x in (trm, vam, tem)]
    assert not (cves[0] & cves[1] or cves[0] & cves[2] or cves[1] & cves[2]), "splits share a CVE"
    return 0


if __name__ == "__main__":
    sys.exit(main())
