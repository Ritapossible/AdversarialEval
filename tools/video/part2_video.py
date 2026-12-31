#!/usr/bin/env python3
"""Build the Part 2 demo video (Season II Part 2 submission, 31 Dec 2026).

    python tools/video/part2_video.py --piper piper --voice en_US-lessac-medium.onnx --live <dir of live answers> \
        --work <dir> --out site/videos/part2-demo.mp4

Same pipeline and house voice as realdata_video.py: HTML slides rendered by Playwright, Piper narration,
captions are the narration's sentences, ffmpeg assembles. The Miner answers shown are real responses saved
from the live endpoints on 31 Dec 2026 (--live); every other number comes from the node API or the
committed reports (eval/reports/2026-12-31-vt-adapter-r5.md, MEMORY.md 12-31 rows).
"""
from __future__ import annotations

import argparse
import html
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import realdata_video as R  # noqa: E402

R.CSS += """
.term{font:400 15px/1.5 'JetBrains Mono',monospace;background:#111;color:#e8e8e8;padding:14px 18px;margin-top:16px;max-width:1144px;white-space:pre-wrap;word-break:break-word}
.term .q{color:#f0a37f}
.term .ok{color:#8fd19e}
.term .bad{color:#ff8a80}
table.t{border-collapse:collapse;margin-top:18px;font:400 17px 'JetBrains Mono',monospace}
table.t td,table.t th{padding:6px 14px 6px 0;text-align:left;border-bottom:1px solid #e6e5e2}
table.t th{color:#767676;font-weight:400;font-size:14px;text-transform:uppercase;letter-spacing:.04em}
table.t td.hot{color:#e2552b}
"""
LIVE: dict[str, dict] = {}


def page(body: str, caption: str) -> str:
    cap = f'<div class="cap"><span>{caption}</span></div>' if caption else ""
    return f"<!doctype html><html><head><meta charset='utf-8'><style>{R.CSS}</style></head><body><div class='pad'>" \
           f"<div class='brand'>AdversarialEval <b>×</b> Telegraph · Season II Part 2 · testnet</div>{body}</div>{cap}</body></html>"


def term(q: str, key: str, field: str = "answer", cls: str = "ok") -> str:
    a = LIVE[key].get(field) or LIVE[key].get("error") or ""
    return f"<div class='term'><span class='q'>$ {html.escape(q)}</span>\n<span class='{cls}'>{html.escape(a)}</span></div>"


show = R.show
SCENES = [
    {"say": ["This is AdversarialEval's work for Telegraph Season Two, Part Two.",
             "Fifteen new Miners, a new evaluator adapter, five hundred thirty-two items of evaluation material, and a private smart contract review."],
     "body": lambda s: (
         "<div class='kick'>Season II Part 2 · 17 Dec to 1 Jan</div>"
         "<h1>Answers you can check.<br>Judges you can test.</h1>"
         + show(s, 1, "<span class='chip hot'>15 new Miners</span><span class='chip'>1 evaluator adapter, 5 versions</span>"
                      "<span class='chip'>532 pool items</span><span class='chip'>1 private security report</span>"))},
    {"say": ["Every Miner is built on one shared kit.",
             "It cannot be registered until it passes its own truth cases, every answer starts with a plain sentence and carries its sources, and when the facts cannot be checked it says so instead of guessing.",
             "All fifteen are active. Nineteen of their twenty-one intents passed the network's graded check, and the other two are routed without questions."],
     "body": lambda s: (
         "<div class='kick'>Miners</div><h1 class='s'>One kit, fifteen Miners, twenty-one intents</h1>"
         + show(s, 1, "<div class='sub'>Truth cases before registration · a plain sentence first · sources on every answer · "
                      "null instead of a guess</div>")
         + show(s, 2, "<table class='t'><tr><th>Miner</th><th>Intent</th><th>Rank, epoch 319</th></tr>"
                      "<tr><td>7055 asx-company-facts</td><td>FINANCIAL_DATA</td><td class='hot'>2 of 16</td></tr>"
                      "<tr><td>6499 ci-check-verifier</td><td>CODE_PATCH_VERIFY</td><td class='hot'>2 of 19</td></tr>"
                      "<tr><td>6678 company-register-check</td><td>CORPORATE_REGISTRY</td><td class='hot'>3 of 21</td></tr>"
                      "<tr><td>7043 asx-share-price</td><td>STOCK_PRICE_ASX (new intent)</td><td class='hot'>3 of 13</td></tr>"
                      "<tr><td>7130 fx-now-usd</td><td>FX_NOW_SEK</td><td>4 of 32</td></tr></table>"))},
    {"say": ["Here are real answers from today.",
             "Sanctions: Rosneft is found on the OFAC, Canadian and UK lists, with the list entry for each.",
             "A made-up bakery is checked against all six lists and comes back clean."],
     "body": lambda s: (
         "<div class='kick'>Live · sanctions-list-screen (6677)</div><h1 class='s'>Six official lists, read from the publishers</h1>"
         + show(s, 1, term('screen {"name":"Rosneft"}', "sanc_listed"))
         + show(s, 2, term('screen {"name":"Northwind Bakery Pty Ltd"}', "sanc_clean")))},
    {"say": ["Company registers: asked for Tencent in Hong Kong, it finds the real legal entity and says plainly that it is registered in the Cayman Islands, not where it was asked.",
             "Vulnerabilities: the xz backdoor gets NVD's own score, ten point zero, never a vendor's or an older version's."],
     "body": lambda s: (
         "<div class='kick'>Live · company-register-check (6678) · cve-cvss-nvd (7128)</div>"
         "<h1 class='s'>Right entity, right score, stated plainly</h1>"
         + term('company {"company":"Tencent Holdings Limited","jurisdiction":"Hong Kong"}', "reg_tencent")
         + show(s, 1, term('cvss {"cve_id":"CVE-2024-3094"}', "cvss")))},
    {"say": ["Prices come from several sources at once.",
             "The euro rate is the median of five feeds, and an ASX price is checked against a second source.",
             "Error cases are explicit. A network we do not read, like the retired Holesky testnet, gets no number at all.",
             "A request with no CVE identifier is refused with the field it expected."],
     "body": lambda s: (
         "<div class='kick'>Live · fx-now-usd (7130) · asx-share-price (7043) · error cases</div>"
         "<h1 class='s'>Several sources, and honest failures</h1>"
         + term('eur {}', "fx", "reason")
         + show(s, 1, term('price {"ticker":"BHP"}', "asx", "reason"))
         + show(s, 2, "<div class='term'><span class='q'>$ gas {\"chain\":\"holesky\"}</span>\n<span class='bad'>gas_price_gwei: null · verified: false · "
                      "No supported chain found in the request. Supported: ethereum, base, arbitrum, …</span></div>")
         + show(s, 3, term('cvss {}', "nocve", "error", "bad")))},
    {"say": ["Costs. Calling a Miner directly is free. Through Telegraph each answer costs one cent, the price floor we set.",
             "We used the official Telegraph MCP server, version two point four point four, under a five dollar daily limit.",
             "Limitations: this is testnet, ranks move every round because each round asks one question, and our gas Miner still scores near zero although its numbers match the leader's."],
     "body": lambda s: (
         "<div class='kick'>Costs · MCP · limitations</div><h1 class='s'>What it costs, and what it can't do</h1>"
         "<div class='cols'>"
         "<div class='col hot'><div class='lab'>price per answer</div><div class='big hot'>$0.01</div><div class='note'>free when called directly</div></div>"
         + show(s, 1, "<div class='col'><div class='lab'>official Telegraph MCP</div><div class='big'>2.4.4</div>"
                      "<div class='note'>$5 a day limit; 847 asks, $8.44 in total</div></div>")
         + "</div>"
         + show(s, 2, "<div class='sub'>Testnet only · one question per scoring round, so ranks swing · gas-price-rpc: correct numbers, "
                      "score 0.002 (rank 9 of 36)</div>"))},
    {"say": ["Evaluator adapters. We built a new judge for VULNERABILITY_TRIAGE, the family that checks CVE answers.",
             "Each version followed a rule written before training, with held-out tests and baselines run under the same conditions.",
             "Version five beats the current champion on every public test we have: two hundred sixty-five of two hundred sixty-seven on our test, against two hundred twenty-three.",
             "It was registered today as evaluator thirty-four ninety-seven, served from our own server, which passed a validator-style check fifteen out of fifteen."],
     "body": lambda s: (
         "<div class='kick'>Evaluator Adapters · VULNERABILITY_TRIAGE</div><h1 class='s'>A judge for CVE answers, tested before it ships</h1>"
         + show(s, 1, "<div class='sub'>Frozen rule per version · held-out tests · same-conditions baselines · export twice, identical bytes</div>")
         + show(s, 2, "<table class='t'><tr><th>Test set</th><th>r5 (ours)</th><th>2851 champion</th><th>2388 previous</th></tr>"
                      "<tr><td>our r5 test, 267</td><td class='hot'>265</td><td>223</td><td>263</td></tr>"
                      "<tr><td>champion's hand set, 40</td><td class='hot'>40</td><td>34</td><td>39</td></tr>"
                      "<tr><td>champion's later set, 300</td><td class='hot'>263</td><td>220</td><td>292</td></tr>"
                      "<tr><td>our r4 test, 150</td><td class='hot'>144</td><td>139</td><td>130</td></tr></table>")
         + show(s, 3, "<span class='chip hot'>registered as 3497 · 31 Dec</span><span class='chip'>health check 15 / 15</span>"))},
    {"say": ["We report the failures too.",
             "Version two lost twenty-five to twenty-four when it needed twenty-six. Version three failed the entry check, ten of fifteen. Version four lost twenty-two to twenty-three.",
             "Offline wins have not always held on the network's hidden sample, so thirty-four ninety-seven is a real chance, not a promise."],
     "body": lambda s: (
         "<div class='kick'>Evaluator Adapters · the record</div><h1 class='s'>Every result, including the losses</h1>"
         + show(s, 1, "<table class='t'><tr><th>Registration</th><th>Version</th><th>Network result</th></tr>"
                      "<tr><td>2065</td><td>r2</td><td>lost 25 vs 24 (needed +2)</td></tr>"
                      "<tr><td>2323</td><td>r3</td><td>entry check 10 of 15 (needed 70%)</td></tr>"
                      "<tr><td>2833</td><td>r4</td><td>lost 22 vs 23</td></tr>"
                      "<tr><td class='hot'>3497</td><td class='hot'>r5</td><td class='hot'>waiting for judging</td></tr></table>")
         + show(s, 2, "<div class='sub'>Offline leads have not always held on the hidden 30-pair sample.</div>"))},
    {"say": ["Evaluation material: five hundred thirty-two items across four question pools and three truth sources.",
             "Every item cites a public source, and the rows stay private because they can become hidden test questions.",
             "Sixty-one sanctions pairs are eligible with none rejected. All three truth sources are eligible.",
             "One hundred eighteen triage pairs were rejected as off-intent by the automated check. We think that is a mistake and asked for a review, rather than uploading them again."],
     "body": lambda s: (
         "<div class='kick'>Evaluation Pool Material</div><h1 class='s'>532 items, provenance on every one</h1>"
         + show(s, 1, "<div class='sub'>Public sources only (NVD, GHSA, OSV, the sanctions publishers, GitLab CI). Rows private; counts public.</div>")
         + show(s, 2, "<table class='t'><tr><th>Batch</th><th>Items</th><th>Node status, 31 Dec</th></tr>"
                      "<tr><td>Sanctions pairs</td><td>135</td><td class='hot'>61 eligible · 74 in review · 0 rejected</td></tr>"
                      "<tr><td>Truth sources: ASX, CVE, temperature</td><td>3</td><td class='hot'>3 eligible</td></tr>"
                      "<tr><td>Code-patch pairs</td><td>94</td><td>87 in review · 7 rejected</td></tr>"
                      "<tr><td>Vulnerability triage pairs</td><td>300</td><td>15 eligible · 167 in review · 118 off-intent</td></tr></table>")
         + show(s, 3, "<div class='sub'>Re-review asked for the off-intent calls; no re-upload of the same questions.</div>"))},
    {"say": ["We also built Telegraph Cascade, which maps who else is exposed when an Australian company is hacked, asking Telegraph Miners at every step.",
             "We tested the community version's final release on desktop and phone, and found a smart contract issue that we reported only through Telegraph's private advisory."],
     "body": lambda s: (
         "<div class='kick'>Apps · community · security</div><h1 class='s'>Cascade, testing, and a private report</h1>"
         "<div class='sub'>Cascade: exposure graph, map, money trail, 6-hourly watcher, scored forecasts, every answer asked through Telegraph.</div>"
         + show(s, 1, "<span class='chip'>community Cascade final release: tested, GO</span>"
                      "<span class='chip hot'>smart contract finding: private advisory, 23 Dec</span>"))},
    {"say": ["Everything is open source with the reports behind every number.",
             "Thank you for watching."],
     "body": lambda s: (
         "<div class='kick'>AdversarialEval</div><h1>Answers you can check.<br>Judges you can test.</h1>"
         + show(s, 1, "<div class='links'>github.com/Ritapossible/AdversarialEval<br>adversarialeval.vercel.app</div>"))},
]


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--piper", required=True)
    ap.add_argument("--voice", required=True)
    ap.add_argument("--live", type=Path, required=True)
    ap.add_argument("--work", type=Path, required=True)
    ap.add_argument("--out", type=Path, required=True)
    a, _ = ap.parse_known_args()
    for f in a.live.glob("*.txt"):
        LIVE[f.stem] = json.loads(f.read_text().rsplit("\n", 1)[0])
    R.SCENES[:] = SCENES
    R.page = page
    sys.argv = [sys.argv[0], "--piper", a.piper, "--voice", a.voice, "--work", str(a.work), "--out", str(a.out)]
    R.main()


if __name__ == "__main__":
    main()
