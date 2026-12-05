# Nemotron Security Reviewer (miner)

A Telegraph miner for `SECURITY_REVIEW_GENERAL`, made for NVIDIA use cases 16, 17 and 18.

- **Live endpoint:** `POST https://adversarialeval.vercel.app/api/miner` with `{"target": "..."}`.
  It's free to try and needs no key or wallet.
- **Model:** NVIDIA `nemotron-3.5-bolt-e4b`, on NVIDIA's hosted API.
- **Code:** [`verify/miner.py`](../verify/miner.py) and [`site/api/miner.py`](../site/api/miner.py).
- **Registrations:** one service, registered twice.
  - **6350** (5 Dec 2026, current): registered from the owner's own Anjoman account, with
    [`nemotron-security-reviewer-v2.yaml`](nemotron-security-reviewer-v2.yaml). It is pending the
    network's evaluation on `SECURITY_REVIEW_GENERAL`.
  - **6231** (29 Nov 2026): registered with
    [`nemotron-security-reviewer.yaml`](nemotron-security-reviewer.yaml) from a project wallet created in
    an earlier working environment. That wallet's key was lost when the environment was replaced, so
    the registration can't be managed or submitted from the owner's account. It stays active.
  - **Both point at the same endpoint, code and model.** The track record below was earned by this
    service under 6231.

## How it answers

**The model proposes; code decides.**
- **Package versions.** Every advisory id and the count come from OSV for that exact version. The
  model only reads plain-language questions, ranks the advisories and writes the summary. An id the
  model adds is dropped, and malware is always "Insecure".
- **Code.** The model reviews it and may name only CWE categories.
- **Anything it can't verify** gets "Needs changes" with no advisories and `"verified": false`.
  That covers OSV not answering, no usable model review, and a target that is neither a package
  version nor code. It is never "Secure", and it is never an error code.

## Measured

On the 46 public benchmark cases, under a rule frozen before any run
([report](../eval/reports/2026-11-29-nemotron-miner.md)):
- **33 of 36 right**, including 9 of 12 code cases, with a median of 1.2 s;
- the best existing miner on the same cases: 83%, with a median of 9.1 s;
- package cases favour any miner that reads OSV, so code cases are the fair test.

## Disclosure: a conflict of interest

We also contribute evaluation material to `SECURITY_REVIEW`: 164 eligible pool rows from
contributor `0x31Cf…3095`. The network uses that pool to rank `SECURITY_REVIEW` miners, so our
material helps rank this miner. We did not write or change any pool row for this miner, and its
benchmark uses only the public cases in `bench/cases-v2.json`.

## Commitment, made before registering

- **One registration** of this YAML for this miner.
- **Its outcome is reported, whatever it is,** with the node API output in `eval/reports/`. That
  includes activation, spot checks, rank and any disqualification.
- If the registration has to be re-pointed (for example, if the node never indexes it), we use
  `updateMiner` on the same registration, and say so.
- **Payouts** go to the test burner `0xA0C8…6C1C`. Testnet only: the test USDC has no value.

## Limits

- **NVIDIA's free tier is for prototyping,** and its rate limit isn't published. When the model is
  unavailable, package questions are still answered from OSV, and code gets the honest "can't
  verify" answer.
- **12 code cases is a small sample.** Every miss was a false alarm on code that had already been
  fixed.
