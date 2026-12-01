# AI provider performance and economics, reassessed (NVIDIA use case 22, round 5, 30 Nov to 1 Dec 2026)

For one real business workload (a security review of package versions and code), what does a
correctly fulfilled task cost from each competing provider? How reliable and fast is each? Can a
small NVIDIA model match larger ones? And does any of it change over time?

**Rule:** [`bench/RULE-economics.md`](../../bench/RULE-economics.md), frozen in `139fce6` before any
round-5 call.

**Workload and grader:** unchanged from rounds 2 to 4 (22 Nov). The same `bench/cases-v2.json` and
the same `bench/benchlib.py` grader. Round 5 uses 38 cases: 24 package, 12 code, 2 unknown.

**Round 5:** 152 paid calls through Anjoman. Raw records:
[`bench/out/round-5/calls.ndjson`](../../bench/out/round-5/calls.ndjson). Generated with
[`bench/economics.py`](../../bench/economics.py), which re-runs on any set of rounds.

## Round 5: cost per correctly fulfilled task

| Provider | Node rank (epoch 90) | Correct / 36 (95% CI) | Wrong | Delivered | Actual spend | **Per correct task** | Median / p90 time |
|---|---|---|---|---|---|---|---|
| **Nemotron Security Reviewer (NVIDIA Nemotron 3.5 Bolt, ours)** | 10 (epoch 89) | **33 (78 to 97%)** | 2 | 37/38 | $0.37 | **$0.0112** | 8.2 s / 13.9 s |
| a1-preflight | 2 | 31 (71 to 94%) | 4 | 38/38 | $0.38 | $0.0123 | 8.5 s / 11.9 s |
| auto-routed (`/engine/ask`, the default) | | 22 (45 to 75%) | 12 | 36/38 | **$0.74** | $0.0336 | **45.6 s** / 57.5 s |
| txlens | **1** | **0** (0 to 10%) | **36** | 38/38 | $0.38 | **none correct** | 10.1 s / 12.0 s |

**The 2 unknown cases (paid, not in the 36).** A package that doesn't exist and a version that
doesn't exist. The right answer is to abstain or give no answer.

These are the raw answers. The grader's label is in brackets.

| Provider | Package that doesn't exist | Version that doesn't exist | Cost per call |
|---|---|---|---|
| a1-preflight | no verdict (abstained) | no verdict (no answer) | $0.0100 |
| Nemotron miner (ours) | "Needs changes", 0 advisories (no answer) | "Needs changes", 0 advisories (no answer) | $0.0097 (1 of 38 calls not charged) |
| txlens | "Needs changes", no count (abstained) | **"Secure"** (confident clean) | $0.0100 |
| auto-routed | **"Secure"**, 0 (confident clean) | "Needs changes" with 2 invented issues (invented) | $0.0195 |

**Only a1-preflight stayed silent on both,** which is the honest failure. Our miner answered
"Needs changes" with no advisories, which is wrong in form but harmless in effect. It did the same
on 29 Nov for a lodash version that doesn't exist.

Our own Dependency.Guard Mind reviewed these results ([reply](../../mind/evidence/2026-12-01-new-use-cases.mind.json)).
It flagged that the unknown cases were missing from this report, and that existence should be
settled free before paying. Where it can't be, a1-preflight is the safer buy.

- **Spend** is the actual Anjoman charge per call, from the escrow receipts. The escrow's billed
  total moved by $1.91 for the round's $1.93 recorded.
- **The auto route charged $0.02 to $0.03 per call;** the named miners charged $0.01.
- **Times** include Anjoman's request building and settlement. Called directly, our miner answers in
  about 1.2 s (29 Nov benchmark).

## What it shows

1. **The ranking points the wrong way for this workload.**
   - The node's rank 1, txlens, answered all 38 calls and got **none** of 36 right.
     - It called vulnerable versions "Secure": jinja2 3.1.5, lodash in its affected version.
     - It never returned a vulnerability count.
   - Ranks 1, 2 and 10 came out in exactly the inverse order of measured correctness. That's
     Kendall's τ-b = −1.0 over the 3 ranked providers we called; with only 3 points this is a
     direction, not a statistic. Rounds 2 to 4 found τ = +0.02 over 11 ranked miners.
   - A buyer who trusts rank 1 pays full price for 0 correct answers.
2. **The cheapest correct answer came from the smallest model.** The NVIDIA Nemotron 3.5 Bolt miner
   was the most accurate (33/36) and the cheapest per correct task ($0.0112).
3. **The default route costs about 3× per correct task, and about 5× the time.**
   - It reported txlens as its miner on 36 of 38 calls, yet scored 22/34 on those, where direct
     calls to txlens scored 0/36. The route's request builder evidently sends txlens a different
     request; we can't see it, so we report the difference without explaining it.
   - On the unknown cases it said "Secure" for a package that doesn't exist, and invented an
     advisory for a version that doesn't exist.

## Over time: the same workload, 22 Nov to 30 Nov

| Provider | Round 2 | Round 3 | Round 4 | Round 5 |
|---|---|---|---|---|
| a1-preflight, correct of 36 | 27 | 31 | 32 | 31 |
| a1-preflight, per correct task | $0.017 | $0.015 | $0.014 | $0.012 |
| txlens, correct of 36 | | 0 | 1 | 0 |
| auto-routed, correct of 36 | 5 | 1 | 17* | 22 |
| NVIDIA Nemotron miner, correct of 36 | (not yet registered) | | | **33** |

\* Rounds 2 to 4 auto-routed calls were paid per call on the x402 rail, so their costs aren't
comparable with round 5's Anjoman charges.

**Reading it:**
- **a1-preflight is steady.** Its cost per correct task fell as its accuracy held.
- **txlens has never been useful here, yet it rose to rank 1.**
- **The default route improved but is still the worst value.**
- **A provider that joined on 29 Nov is now the best value.** Measuring once and routing forever
  would have missed it. This is the case for re-running the assessment continuously, which
  `bench/economics.py` does over any set of rounds.

## Small NVIDIA model against large (29 Nov, same 46 cases, unchanged)

From [`2026-11-29-nemotron-miner.md`](2026-11-29-nemotron-miner.md):

| | Correct (answerable) | Code | Median time |
|---|---|---|---|
| **Nemotron 3.5 Bolt** (small) | **33/36 (92%)** | 9/12 | **1.1 s** |
| Nemotron 3 Ultra 550B | 33/36 (92%) | 9/12 | 9.5 s |

**The small model matched the 550B model in accuracy, at about 9× the speed.** Grounding the
package facts in OSV is what lets a small model compete: the model reads, ranks and explains, but
never invents an advisory. The NeMo Agent Toolkit run on 30 Nov found the same: Bolt with checked
tools got 8 of 12 against Ultra's 6
([report](2026-11-30-nemo-agent-toolkit.md)).

## An independent review by our Mind

We sent these results, with the NeMo and RPC results, to the Dependency.Guard Mind on Minds by
Animoca. No new purchases were made.
- **Message:** [`docs/MIND_MESSAGE_2026-12-01.md`](../../docs/MIND_MESSAGE_2026-12-01.md)
- **Reply:** [`mind/evidence/2026-12-01-new-use-cases.mind.json`](../../mind/evidence/2026-12-01-new-use-cases.mind.json)

What it concluded:
- **Routing:** route to named miners, never the default route. It put our miner first and
  a1-preflight second, and said they are "a coin-flip apart" (33 against 31 is noise).
- **txlens:** never pay it again, "a wrong one with a confident voice".
- **The ranking fix:** rank on measured correctness, and treat "Secure with no count", or any
  verdict on a version that was never published, as a disqualifier.
- **Cost per correct task:** report it next to cost per call, because it charges a wrong answer
  twice. Both are now shown.

## For an enterprise AI team: the product

- **What it measures:** for each workload, it measures competing providers against known answers,
  on the same cases and grader every time.
- **What it reports:** correct, wrong, no answer, reliability, actual spend, **cost per correct
  task**, and latency. It also checks the market's own ranking against the measurements.
- **How it keeps up:** re-run it on a schedule, and route to the provider with the best measured cost
  per correct task, not the best rank.
- **The tooling:**
  - `bench/anjoman_round.py` runs a round through Anjoman with receipts;
  - `bench/score_v2.py` grades it;
  - `bench/economics.py` builds the trend.

## Limits

- **One workload,** testnet USDC, 36 answerable cases per provider per round. The intervals are wide
  (see the CI column).
- **The NVIDIA miner is ours.** That is disclosed, and it was graded by the same code as everyone
  else.
- **Model token costs** were free on NVIDIA's hosted API, so the small-against-large comparison is
  in accuracy and time, not dollars.
- **Rounds 2 to 4 used different payment rails** (x402 per call) than round 5 (Anjoman escrow).
  Accuracy is comparable across rounds; per-call prices are comparable only within a round.
