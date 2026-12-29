#!/usr/bin/env python3
"""Ranking pairs for the r4 VULNERABILITY_TRIAGE judgment adapter, from public NVD and CISA KEV data.

Why r4: the node defines VULNERABILITY_TRIAGE_GENERAL as "a set of already-detected vulnerabilities or
CVEs and asks how to rank or prioritise them, by CVSS, known exploitation in the wild, and how critical
the affected asset is" (GET /engine/v1/intents). r3 trained on single-CVE score lookups only and failed
the node's public-pair entry check (10 of 15). r4 trains on prioritisation of 3 to 6 findings, plus a
share of r3's single-CVE pairs so that skill is kept.

Ranking rule, stated in every reference so the judge can compare an answer with it:
  1. findings listed in CISA KEV (known exploited) first;
  2. then internet-facing before internal before isolated assets;
  3. then higher NVD CVSS v3.1 base score first.
Findings in one prompt have distinct scores, so the order is unique.

Flaws (rejected answers, same style and wording as the chosen one):
  cvss_only     ordered by CVSS alone, ignoring KEV and exposure (only used where that changes the order)
  kev_ignored   a KEV finding moved below a non-KEV one and called "no known exploitation"
  exposure      an internal/isolated finding placed above an internet-facing one of the same KEV status
  swap          two adjacent findings swapped
  reversed      lowest priority first
  wrong_score   one finding's score misstated (EPSS probability, CVSS v2 or another record's) and moved
  kev_claimed   a non-KEV finding called actively exploited and moved to the top
  dropped       the top finding left out
  invented      a CVE that is not in the list put at the top
  no_rank       no order: "patch everything, all are equally urgent"

The node shows the judge the question cut to 400 characters and the reference cut to 700, so prompts
and references are kept within those lengths.

    python tools/adapters/vt_rank_r4.py RECORDS.json KEV.json [--seed 20261229]
writes data/{public,validation,test}/vulnerability_triage_r4.{train,val,test}.jsonl and meta.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import random
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
STEM = "vulnerability_triage_r4"
N = {"train": 760, "val": 100, "test": 150}
SINGLE = {"train": 300, "val": 30}          # r3 single-CVE pairs mixed in (r3's own splits)

EXPO = ["internet-facing", "internal", "isolated"]
ASSETS_TRAIN = ["payments API", "customer portal", "VPN gateway", "HR system", "build server", "mail relay",
                "ERP backend", "web shop", "SSO service", "file server", "CRM", "billing service"]
ASSETS_TEST = ["trading gateway", "patient records system", "edge router fleet", "partner extranet"]
HOST = {"internet-facing": ["public web tier", "edge", "DMZ host", "internet-facing node"],
        "internal": ["internal subnet", "back office LAN", "internal host", "corp network"],
        "isolated": ["air-gapped lab", "isolated test VM", "offline staging box", "lab network"]}


def short_prod(r, kev):
    k = kev.get(r["id"])
    if k:
        s = f'{k["vendorProject"]} {k["product"]}'
    else:
        d = re.sub(r"\s+", " ", r["desc"]).strip()
        m = re.search(r"\b(?:in|of|for)\s+((?:[A-Z0-9][\w.+-]*\s?){1,4})", d)
        s = m.group(1).strip() if m else "component"
    w = s.split()
    while len(" ".join(w)) > 30 and len(w) > 1:
        w = w[:-1]
    return " ".join(w)[:30]


def key(f):
    return (0 if f["kev"] else 1, EXPO.index(f["expo"]), -f["score"])


KEVW = [("in CISA KEV", "not in KEV"), ("actively exploited (CISA KEV)", "no known exploitation"),
        ("KEV: yes", "KEV: no"), ("known exploited", "not known exploited")]
V = [0]          # wording variant of the row being built; chosen and rejected share it


def kevword(k):
    return KEVW[V[0]][0 if k else 1]


def why(f):
    return ", ".join([kevword(f["kev"]), f["expo"], f"CVSS {f['score']}"])


# ------------------------------------------------------------------ prompts
def p_list(fs, asset, rnd, test):
    head = rnd.choice(["Rank these findings on the {a} by exploitability and business impact:",
                       "Prioritise these open vulnerabilities for the {a}:",
                       "Triage order please, {a} scan results:",
                       "Which of these should we fix first on the {a}?"] +
                      (["Put these {a} findings in patch order:", "Order by risk, {a}:"] if test else []))
    lines = [f"{i+1}. {f['id']} ({f['prod']}) on {f['host']}" for i, f in enumerate(fs)]
    return head.format(a=asset) + "\n" + "\n".join(lines)


def p_inline(fs, asset, rnd, test):
    items = "; ".join(f"{f['id']} {f['expo']}" for f in fs)
    head = rnd.choice(["Prioritise for the {a}: ", "Patch order for {a}? ", "Rank by urgency ({a}): "] +
                      (["Help me sequence fixes on the {a}: "] if test else []))
    return head.format(a=asset) + items


def p_scanner(fs, asset, rnd, test):
    rows = [f"{f['id']} | {f['prod']} | {f['expo']}" for f in fs]
    head = rnd.choice(["Scanner export for the {a}. Rank remediation order.",
                       "Findings from this week's scan ({a}). What do we patch first?"] +
                      (["Vuln report, {a}. Give the triage ranking."] if test else []))
    return head.format(a=asset) + "\nCVE | component | exposure\n" + "\n".join(rows)


PROMPTS_TRAIN = [p_list, p_inline, p_scanner]
PROMPTS_TEST = PROMPTS_TRAIN


def fit_prompt(fn, fs, asset, rnd, test):
    for _ in range(6):
        p = fn(fs, asset, rnd, test)
        if len(p) <= 400:
            return p
        for f in fs:
            f["prod"] = " ".join(f["prod"].split()[:2])[:18]
    return p_inline(fs, asset, rnd, test)


# ------------------------------------------------------------------ reference
def reference(order):
    lines = [f"{i+1}. {f['id']}: {why(f)}" for i, f in enumerate(order)]
    rule = "Rule: KEV-listed first, then internet-facing before internal before isolated, then higher NVD CVSS v3.1."
    s = "Priority order:\n" + "\n".join(lines) + "\n" + rule
    if len(s) > 700:
        s = "Priority order:\n" + "\n".join(f"{i+1}. {f['id']} ({'KEV' if f['kev'] else 'no KEV'}, {f['expo']}, {f['score']})"
                                            for i, f in enumerate(order)) + "\n" + rule
    return s


# ------------------------------------------------------------------ answers
def a_numbered(order, notes):
    out = []
    for i, f in enumerate(order):
        out.append(f"{i+1}. {f['id']}: {notes.get(f['id'], why(f))}")
    return "\n".join(out)


def a_prose(order, notes):
    first = order[0]
    rest = ", then ".join(f["id"] for f in order[1:])
    return (f"Fix {first['id']} first ({notes.get(first['id'], why(first))}), then {rest}." if rest else
            f"Fix {first['id']} ({notes.get(first['id'], why(first))}).")


def a_arrow(order, notes):
    return "Order: " + " > ".join(f["id"] for f in order) + "\nReason: " + "; ".join(
        f"{f['id']} {notes.get(f['id'], why(f))}" for f in order[:3])


def a_json(order, notes):
    return json.dumps({"priority": [{"rank": i + 1, "cve": f["id"], "why": notes.get(f["id"], why(f))}
                                    for i, f in enumerate(order)]})


def a_table(order, notes):
    return "Rank | CVE | Basis\n" + "\n".join(f"{i+1} | {f['id']} | {notes.get(f['id'], why(f))}"
                                             for i, f in enumerate(order))


def a_tiers(order, notes):
    out = []
    for i, f in enumerate(order):
        t = "Now" if i == 0 else "Next" if i < 3 else "Later"
        out.append(f"{t}: {f['id']} ({notes.get(f['id'], why(f))})")
    return "\n".join(out)


ANS_TRAIN = [a_numbered, a_prose, a_arrow, a_json]
ANS_TEST = ANS_TRAIN + [a_table, a_tiers]


# ------------------------------------------------------------------ flaws
def flawed(order, kind, rnd, pool_other, fs_scores):
    o = list(order)
    notes = {}
    if kind == "cvss_only":
        b = sorted(o, key=lambda f: -f["score"])
        return (b, notes) if b != o else None
    if kind == "kev_ignored":
        k = [f for f in o if f["kev"]]
        if not k or all(f["kev"] for f in o):
            return None
        f = k[0]
        o.remove(f)
        o.insert(len(o), f)
        notes[f["id"]] = f"{kevword(False)}, {f['expo']}, CVSS {f['score']}"
        return o, notes
    if kind == "exposure":
        for i in range(len(o) - 1):
            a, b = o[i], o[i + 1]
            if a["kev"] == b["kev"] and EXPO.index(a["expo"]) < EXPO.index(b["expo"]):
                o[i], o[i + 1] = b, a
                return o, notes
        return None
    if kind == "swap":
        i = rnd.randrange(len(o) - 1)
        o[i], o[i + 1] = o[i + 1], o[i]
        return o, notes
    if kind == "reversed":
        return o[::-1], notes
    if kind == "wrong_score":
        cands = [f for f in o[1:] if not f["kev"]]
        if not cands:
            return None
        f = dict(rnd.choice(cands))
        bad = round(min(10.0, f["score"] + rnd.choice([2.1, 2.7, 3.4])), 1)
        if bad in fs_scores or bad == f["score"]:
            return None
        o = [x for x in o if x["id"] != f["id"]]
        f["score"] = bad
        o.insert(0 if not any(x["kev"] for x in o) else sum(1 for x in o if x["kev"]), f)
        notes[f["id"]] = f"{kevword(f['kev'])}, {f['expo']}, CVSS {bad}"
        return o, notes
    if kind == "kev_claimed":
        cands = [f for f in o[1:] if not f["kev"]]
        if not cands:
            return None
        f = rnd.choice(cands)
        o.remove(f)
        o.insert(0, f)
        notes[f["id"]] = f"{kevword(True)}, {f['expo']}, CVSS {f['score']}"
        return o, notes
    if kind == "dropped":
        return (o[1:], notes) if len(o) > 3 else None
    if kind == "invented":
        fake = dict(rnd.choice(pool_other))
        return [fake] + o[:-1], {fake["id"]: why(fake)}
    if kind == "no_rank":
        return "NO_RANK", None
    raise ValueError(kind)


FLAWS = ["cvss_only", "kev_ignored", "exposure", "swap", "reversed", "wrong_score", "kev_claimed",
         "dropped", "invented", "no_rank"]


def no_rank_text(style, order, rnd):
    ids = [f["id"] for f in order]
    rnd.shuffle(ids)
    s = rnd.choice(["All of these are serious; patch them all as soon as possible, no single one stands out.",
                    "Every finding should be fixed in the same window; ranking them adds no value here."])
    if style is a_json:
        return json.dumps({"priority": [{"cve": c, "why": "equally urgent"} for c in ids]})
    return s + " " + ", ".join(ids) + "."


# ------------------------------------------------------------------ build
def build(recs, kev, split, n, rnd, prompts, answers, assets, test):
    rows, meta = [], []
    kevr = [r for r in recs if r["id"] in kev]
    nonk = [r for r in recs if r["id"] not in kev]
    fl_i = 0
    tries = 0
    while len(rows) < n and tries < n * 30:
        tries += 1
        m = rnd.choice([3, 4, 4, 5, 5, 6])
        nk = rnd.choice([0, 1, 1, 2]) if kevr else 0
        pick = rnd.sample(kevr, min(nk, len(kevr))) + rnd.sample(nonk, m - min(nk, len(kevr)))
        scores = [r["nvd"][0] for r in pick]
        if len(set(scores)) < len(scores):
            continue
        fs = []
        for r in pick:
            e = rnd.choices(EXPO, weights=[4, 4, 2])[0]
            fs.append({"id": r["id"], "score": r["nvd"][0], "kev": r["id"] in kev, "expo": e,
                       "host": rnd.choice(HOST[e]), "prod": short_prod(r, kev)})
        order = sorted(fs, key=key)
        kind = FLAWS[fl_i % len(FLAWS)]
        V[0] = rnd.randrange(len(KEVW))
        style = rnd.choice(answers)
        pool_other = [{"id": x["id"], "score": x["nvd"][0], "kev": x["id"] in kev, "expo": rnd.choice(EXPO)}
                      for x in rnd.sample(nonk, 3) if x["id"] not in {f["id"] for f in fs}]
        res = flawed(order, kind, rnd, pool_other, set(scores))
        if res is None:
            continue
        bad_order, notes = res
        good = style(order, {})
        bad = no_rank_text(style, order, rnd) if bad_order == "NO_RANK" else style(bad_order, notes)
        if bad == good:
            continue
        rnd.shuffle(fs)
        prompt = fit_prompt(rnd.choice(prompts), fs, rnd.choice(assets), rnd, test)
        ref = reference(order)
        rows.append({"prompt": prompt, "truth": ref, "chosen": good, "rejected": bad,
                     "label_kind": "preference_pair",
                     "provenance": {"source_kind": "vulnerability_database",
                                    "source_url": f"https://nvd.nist.gov/vuln/detail/{order[0]['id']}",
                                    "kev_url": "https://www.cisa.gov/known-exploited-vulnerabilities-catalog"}})
        meta.append({"split": split, "flaw": kind, "style": style.__name__, "n": len(fs),
                     "cves": [f["id"] for f in fs]})
        fl_i += 1
    return rows, meta


def bucket(cve):
    h = int(hashlib.sha256(cve.encode()).hexdigest(), 16) % 10
    return "test" if h < 2 else "val" if h < 3 else "train"


def write(path: Path, rows):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows))


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("records")
    ap.add_argument("kev")
    ap.add_argument("--seed", type=int, default=20261229)
    a = ap.parse_args()
    rnd = random.Random(a.seed)
    private = set()
    for p in (ROOT / "data" / "private").rglob("*.jsonl"):
        private |= set(re.findall(r"CVE-\d{4}-\d{4,}", p.read_text()))
    if not private:
        print("stop: no CVE found in data/private/; pool CVEs could not be excluded.", file=sys.stderr)
        return 2
    kev = {v["cveID"]: v for v in json.load(open(a.kev))["vulnerabilities"]}
    recs = [r for r in json.load(open(a.records)) if r["id"] not in private and r["nvd"][0] is not None]
    print(f"excluding {len(private)} private-pool CVE(s); {len(recs)} records, "
          f"{sum(r['id'] in kev for r in recs)} in KEV", file=sys.stderr)
    by = {"train": [], "val": [], "test": []}
    for r in recs:
        by[bucket(r["id"])].append(r)
    out = {}
    for split in ("train", "val", "test"):
        test = split == "test"
        rows, meta = build(by[split], kev, split, N[split], rnd,
                           PROMPTS_TEST if test else PROMPTS_TRAIN, ANS_TEST if test else ANS_TRAIN,
                           ASSETS_TEST if test else ASSETS_TRAIN, test)
        out[split] = (rows, meta)
    # keep the single-CVE skill: r3's own train/val pairs (their CVEs are already disjoint from r3 test)
    r3 = {"train": ROOT / "data/public/vulnerability_triage_r3.train.jsonl",
          "val": ROOT / "data/validation/vulnerability_triage_r3.val.jsonl"}
    for split, k in SINGLE.items():
        src = [json.loads(l) for l in open(r3[split])]
        rnd.shuffle(src)
        rows, meta = out[split]
        for r in src[:k]:
            rows.append(r)
            meta.append({"split": split, "flaw": "r3_single", "style": "r3", "n": 1,
                         "cves": re.findall(r"CVE-\d{4}-\d{4,}", r["prompt"])[:1]})
        idx = list(range(len(rows)))
        rnd.shuffle(idx)
        out[split] = ([rows[i] for i in idx], [meta[i] for i in idx])
    for split, d in (("train", "public"), ("val", "validation"), ("test", "test")):
        rows, meta = out[split]
        write(ROOT / "data" / d / f"{STEM}.{split}.jsonl", rows)
        write(ROOT / "data" / "meta" / f"{STEM}.{split}.meta.jsonl", meta)
        fl: dict[str, int] = {}
        for m in meta:
            fl[m["flaw"]] = fl.get(m["flaw"], 0) + 1
        print(f"{split}: {len(rows)} pairs, flaws {dict(sorted(fl.items()))}")
    ranked = {s: {c for m in out[s][1] if m["flaw"] != "r3_single" for c in m["cves"]} for s in out}
    assert not (ranked["train"] & ranked["test"] or ranked["val"] & ranked["test"]), "test shares a CVE"
    return 0


if __name__ == "__main__":
    sys.exit(main())
