# Rule: predictive maintenance on real drive telemetry (use case #26; frozen 4 Dec 2026, before fitting on the test quarter or any purchase)

**The question:** on a given day, which of a data centre's hard drives should be replaced before they
fail? Does a learned risk model, an NVIDIA investigator, or bought Telegraph intelligence improve on
the rules operators use today?

## Data: real, public

Backblaze's Hard Drive Data, the daily SMART readings and failures of every drive in its data centres,
used with attribution. Snapshots are in `integrations/maintenance/data/`, built by
`integrations/maintenance/backblaze.py`, with the source zips' SHA-256.

| | Snapshot day | Fleet | Real failures afterwards |
|---|---|---|---|
| Training | 15 Jul 2025 | 322,402 drives | 1,058 by 30 Sep 2025 |
| Test | 15 Oct 2025 | 334,360 drives | 675 by 31 Dec 2025 |

- **Readings per drive on the snapshot day:** SMART 5, 187, 188, 197 and 198 (the five Backblaze
  watches), 9 (power-on hours) and 194 (temperature), the model and capacity, plus the 14 days before
  it.
- **A failure** is Backblaze's own `failure = 1` record. A drive that disappears without one is not a
  failure.
- **Nothing is simulated.**

## Policies, applied to the test snapshot

| Policy | Replaces |
|---|---|
| Run to failure | nothing |
| Backblaze SMART rule | every drive with any of the five critical SMART values above zero |
| SMART rule capped at 0.5% | the rule's drives with the most critical sectors, up to 0.5% of the fleet |
| Learned risk, same count as the rule | the top-ranked drives, as many as the rule replaces |
| **Learned risk, top 0.5%** | the 0.5% of the fleet ranked riskiest |

**The learned risk model:**
- **Method:** logistic regression (`integrations/maintenance/predict.py`, NumPy).
- **Inputs:**
  - the five critical SMART values (log);
  - whether any is above zero;
  - power-on years, temperature and capacity;
  - the model's smoothed failure share in the training window;
  - the 14-day growth in reallocated, pending and offline sectors;
  - whether SMART is missing.
- **Fitted only on the training snapshot and its outcomes.**

## Costs: assumptions, the same for every policy

- **A planned replacement costs $300** (drive and labour). **An unplanned failure costs $1,000**
  (emergency swap, rebuild, risk to data).
- **Saving against run to failure:** caught × $700 − false alarms × $300. So replacing early pays only
  when at least 30% of the replaced drives would really have failed.

These figures are illustrative, not measured.

## The NVIDIA investigator

- **Sample:** 80 drives, evenly spaced in rank order through the "top 0.5%" list (every k-th, with k
  set by the list's length).
- **Model:** NVIDIA Nemotron 3 Ultra (temperature 0, reasoning off) reads each drive's readings, its
  last 7 days of sector counts, and its model's failure share, and decides REPLACE_NOW or WATCH.
- **Scored on the sample:** replacing every flagged drive against replacing only REPLACE_NOW (caught,
  false alarms, saving).

## Telegraph: checked fleet facts

**The question:** "According to Backblaze's Drive Stats, what was the annualized failure rate of
\<model\> in Q3 2025?"

- **Models:** ST12000NM0008 and HGST HUH721212ALE604. From the data, their rates are 2.79% and 1.93%.
- **Miners:** four, each from a different operator:
  - 6302 Nightshift Enterprise Research (runs Tencent Hunyuan);
  - 6126 LiveCert;
  - 5357 Kriterion;
  - 6204 ChainSight.
- **Cost:** 8 asks, about $0.08.

**Scoring an answer:** the first percentage in it counts. It **matches** if it is within 0.3 percentage
points of the rate computed from the data; any other number is **wrong**; no percentage is **no
answer**.

## Reported

For each policy:
- replaced, caught, false alarms and missed;
- recall and precision;
- the saving.

Also reported: the investigator's sample results, and every Telegraph answer with its receipt and
signal hash.

## Limits stated in advance

- **One data centre operator's fleet, one quarter each** for training and test.
- **The costs are assumptions.**
- **A failure is Backblaze's definition**, which includes drives removed because they were failing.
- **The investigator sees only what the risk model sees, plus the trend.** It has no logs or physical
  inspection.
