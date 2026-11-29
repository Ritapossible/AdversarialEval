# Nemotron Security Reviewer on the benchmark (29 Nov 2026)

NVIDIA use cases 16, 17 and 18. The question was whether a `SECURITY_REVIEW_GENERAL` miner that
grounds an NVIDIA Nemotron model in OSV answers better than the miners already on the network, and
whether a small Nemotron model is enough.

**Rule:** [`bench/RULE-nemotron.md`](../../bench/RULE-nemotron.md), frozen in `e5fce66` before any
run. Amendment 1 (`ead8a3b`) was made after arm N0 and before any model arm, because NVIDIA had
retired the model the rule first named.

## Config

- **Cases:** the 46 cases of `bench/cases-v2.json` (24 package, 12 code, 8 format variants, 2
  unknown), unchanged.
- **Grader:** `bench/benchlib.py` `grade()`, unchanged.
- **Endpoint:** the public deployment, `POST https://adversarialeval.vercel.app/api/miner`, one call
  per case. Calls ran from a cloud container on 29 Nov, between 11:40 and 12:40 UTC.
- **Arms:**

  | Arm | Model | Temperature |
  |---|---|---|
  | N0 | none: fixed rules on OSV | |
  | N1 | `nvidia/nemotron-3.5-bolt-e4b` | 0 |
  | N2 | `nvidia/nemotron-3-ultra-550b-a55b` | 0 |

- **Code:** `verify/miner.py` at `ead8a3b`.
- **Cost:** $0. NVIDIA's free hosted tier (trial terms: prototyping), and no Telegraph payment.
- **Raw records:** `bench/out/nemotron/{N0,N1,N2}/calls.ndjson`.

## Results

| Arm | Answerable correct | 95% CI (Wilson) | Code | Package | Format variants | Median time | Non-200 |
|---|---|---|---|---|---|---|---|
| N0, no model | 24/36 (67%) | 50 to 80% | 0/12 | 24/24 | 8/8 | 0.3 s | 12 |
| **N1, Nemotron 3.5 Bolt** | **33/36 (92%)** | 78 to 97% | **9/12** | 24/24 | 8/8 | **1.1 s** | 0 |
| N2, Nemotron 3 Ultra | 33/36 (92%) | 78 to 97% | 9/12 | 24/24 | 8/8 | 9.5 s | 1 |

The live default, by the rule fixed in amendment 1: N1 and N2 tie on code (9 each) and on
answerable cases (33 each), so the default is **N1**, the smaller and faster model.

**Every miss was a false alarm on fixed code.** Both model arms caught all 6 vulnerable snippets.

| Arm | Fixed snippet flagged | What it named |
|---|---|---|
| N1 | XSS fixed | `textContent`, CWE-79 |
| N1 | path fixed | `basename` plus `root`, CWE-22 |
| N1 | deserialisation fixed | `json.loads`, CWE-200 |
| N2 | command fixed | an argument list, CWE-918 and CWE-20 |
| N2 | deserialisation fixed | CWE-345 and CWE-642 |
| N2 | path fixed | no usable answer (HTTP 503) |

**The 2 unknown cases** (a package that doesn't exist, and a version that doesn't exist) were
graded "no answer" in every arm. The miner answered "Needs changes" with no advisories and said
the version isn't published. It never called them "Secure" and never invented an advisory.

## Beside the network's miners (rounds 2 to 4, 22 Nov, same cases and grader)

| Miner | Code | Package | All | Median time |
|---|---|---|---|---|
| **Nemotron Bolt (N1)** | **9/12 (75%)** | 24/24 | **92%** | **1.2 s** |
| a1-preflight, the best existing miner | 25/36 (69%) | 65/72 | 83% | 9.1 s |
| free OSV lookup | 0/36 | 72/72 | 67% | |
| telegraph-verity-intelligence | 24/36 (67%) | 0/72 | 22% | 5.2 s |
| auto-routed (Telegraph's default route) | 6/36 | 17/72 | 21% | 7.7 s |

The other miners were each called once per case in 3 rounds, so they show 36 code and 72 package
calls. Ours is a single round.

## Reading, with the limits

- **Package cases favour any miner that reads OSV,** because the truth came from OSV, as the rule
  said in advance. Our 24/24 is the same as the free OSV lookup's, and is not a model result.
- **Code cases are the fair test.** On code, Bolt's 75% is level with the best existing miners,
  69% and 67%. On 12 cases that difference is well inside the noise.
- **The clear differences are elsewhere:**
  - **speed:** 1.2 s against 9.1 s for the best existing miner;
  - **reliability:** no errors in 46 calls for N1;
  - **one miner for both kinds:** no existing miner was strong on both package and code questions.
- **The small model matched the 550B one** at about an eighth of the time. That is the evidence
  for use case 18 (a smaller specialised model against a large general one), on this sample.
- **This was one run, a week after the other miners' rounds.** OSV changed in between. All 24
  package cases still matched the frozen truth.
- **Testnet only.** No Telegraph payment was involved. The NVIDIA free tier is for prototyping, so
  production use would need a paid NVIDIA endpoint or self-hosting.
