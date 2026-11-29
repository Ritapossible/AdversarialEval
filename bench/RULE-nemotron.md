# Rule: Nemotron Security Reviewer on the benchmark (frozen 2026-11-29, before any run)

The question for NVIDIA use cases 16 and 17: does a miner that grounds an NVIDIA Nemotron model
in OSV answer `SECURITY_REVIEW_GENERAL` questions better than the miners already on the network,
and what does the model add over fixed rules?

## Setup

- **Cases:** the 46 cases in `bench/cases-v2.json`: 24 package, 12 code, 8 format variants and 2
  unknown. These are the cases the 37 existing miners were scored on in rounds 2 to 4. No case is
  added, removed or edited.
- **Grader:** `bench/benchlib.py` `grade()` and `bench/score_v2.py`, unchanged.
- **Endpoint:** the public deployment, `POST https://adversarialeval.vercel.app/api/miner` with
  `{"target": <case target>}`, called the way the node calls a miner. Each case is called once. The
  run is free: our own endpoint and NVIDIA's free tier, no Telegraph payment.
- **Arms:**
  - **N0:** no model (`NVIDIA_API_KEY` unset). Package questions in a known form are answered from
    OSV by fixed rules, and everything else is refused.
  - **N1:** Nemotron, `nvidia/llama-3.3-nemotron-super-49b-v1` (the default in `verify/miner.py`),
    temperature 0. It runs once the key is set in the deployment.
- **Output:** `bench/out/nemotron/<arm>/calls.ndjson`, in the benchmark's record format.

## Reported

For each arm:
- correct / answerable, overall and by kind, with Wilson intervals;
- abstention on the 2 unknown cases;
- median latency;
- the cost per call.

These are shown beside the pooled results of the existing miners and the free OSV lookup from
rounds 2 to 4.

## Known limit, stated in advance

The truth for package cases came from OSV on 22 Nov, and this miner reads OSV. On package cases it
is partly graded against its own source, as the free OSV lookup was. OSV has also changed since
22 Nov: lodash 4.17.21 now has 2 advisories. Any case where today's OSV differs from the frozen
truth is listed. The **code cases** (12, truth written by hand) are the fair test of the model.
