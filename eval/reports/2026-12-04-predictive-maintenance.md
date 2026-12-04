# Predictive maintenance on real drive telemetry (NVIDIA use case #26; 4 Dec 2026)

**The question:** which of a data centre's hard drives should be replaced before they fail, and does a
learned model, an NVIDIA investigator, or bought Telegraph intelligence beat the rules operators use
today?

Everything is measured on **real equipment telemetry and real failures**: Backblaze's public Hard Drive
Data, the daily SMART readings of every drive in its data centres.

**Rule:** [`bench/RULE-maintenance.md`](../../bench/RULE-maintenance.md), frozen in `31addc8` before
the model saw the test quarter and before any purchase.

**Code:** [`integrations/maintenance/`](../../integrations/maintenance/).

**Raw records:** [`bench/out/maintenance/run1/`](../../bench/out/maintenance/run1/).

## Data

| | Snapshot day | Fleet | Real failures in the next 11 weeks |
|---|---|---|---|
| Training | 15 Jul 2025 | 322,402 drives | 1,058 |
| **Test** | **15 Oct 2025** | **334,360 drives** | **675** |

- **Per drive:** its model and capacity; SMART 5, 187, 188, 197 and 198 (reallocated, uncorrectable,
  timeouts, pending, offline sectors); power-on hours and temperature on the snapshot day; and the 14
  days before it.
- **Failures** are Backblaze's own records.
- **Nothing is simulated.** The snapshots and the source zips' SHA-256 are in
  `integrations/maintenance/data/`.

## Results on the test quarter

The costs are assumptions, the same for every policy: a planned replacement $300, an unplanned failure
$1,000. So replacing early pays only when at least 30% of the replaced drives would really fail.

| Policy | Replaced | Caught | False alarms | Recall | Precision | Saving vs run to failure |
|---|---:|---:|---:|---:|---:|---:|
| Run to failure | 0 | 0 | 0 | 0 | | $0 |
| **Backblaze SMART rule** (any of the five above zero) | 26,112 | 416 | 25,696 | 61.6% | 1.6% | **−$7.4M** |
| Learned risk, same count as the rule | 26,112 | 446 | 25,666 | 66.1% | 1.7% | −$7.4M |
| SMART rule capped at 0.5% (worst sectors first) | 1,671 | 28 | 1,643 | 4.1% | 1.7% | −$473k |
| **Learned risk, top 0.5%** | 1,671 | **161** | 1,510 | 23.9% | **9.6%** | −$340k |

**What this says:**
- **The standard SMART rule is a watch list, not a replacement policy.** It flags 7.8% of the fleet
  to find 62% of failures, and only 1 flagged drive in 63 actually fails. Replacing on it would cost
  about $7.4M more than running to failure.
- **Ranking beats rules where it matters: the short list.**
  - Given the same budget of 1,671 replacements, the learned model catches **161** real failures; the
    rule's worst-sector drives catch **28**. That is **5.8 times as many**.
  - The model learned that a drive's trend (14-day sector growth), its model's failure history and
    its age carry signal the raw counts don't.
- **Even so, nothing here pays at these costs.** 9.6% precision is far below the 30% break-even.
  - That is the honest commercial result: with these readings alone, predictive replacement should
    feed a watch-and-backup policy, not trigger replacements.
  - The top-0.5% list breaks even only if an unplanned failure costs more than about $3,100: 161 caught
    must pay for 1,510 false alarms.

## The NVIDIA investigator

**What it did:** NVIDIA Nemotron 3 Ultra reviewed 80 drives, evenly spaced through the top-0.5% list.
For each, it read the readings, the last 7 days of sector counts, and the model's failure share, and
decided REPLACE_NOW or WATCH.

| On the 80 sampled drives (8 really failed) | Replaced | Caught | False alarms | Precision |
|---|---:|---:|---:|---:|
| Replace every flagged drive | 80 | 8 | 72 | 10% |
| **Replace only what Nemotron says** | 26 | 5 | 21 | **19%** |

**The result:**
- **It nearly doubled precision and cut false alarms by 71%.**
- **But it dismissed 3 of the 8 drives that really failed.** Still below break-even, so it is a
  useful second opinion, not a replacement for the model.

## Telegraph: fleet reliability facts

**What was asked:** four research miners, each from a different operator, were asked for two real
models' failure rates in Q3 2025. The data gives 2.79% and 1.93%.

| Miner (operator) | Answer |
|---|---|
| 6302 Nightshift Enterprise Research (runs **Tencent Hunyuan**) | declined both: "could not verify ... so I cannot give a supported percentage" |
| 6126 LiveCert | declined both: "not reported, unclear" |
| 5357 Kriterion | failed upstream (HTTP 404: the miner's application is down); not billed |
| 6204 ChainSight | one routing failure; one answer citing "clinicaltrials.gov" for a disk-drive question |

8 asks, **$0.05**, receipts in `afr_answers.ndjson`.

**What this says:**
- **No Telegraph specialist sells drive-reliability intelligence today.** The two serious ones abstained
  rather than invent a number, which is the behaviour a buyer wants.
- **The fleet's own data is the source of truth for these figures,** and computing them is free.
- Maintenance intelligence is a gap on Telegraph. A miner serving checked fleet failure rates from
  public drive data would be a real product.

## Mind review (`mind/evidence/2026-12-04-four-use-cases.mind.json`)

The Dependency.Guard Mind reviewed this with no new purchases.

**It accepts the ranking result.** The model was fitted in July and tested three months forward on a
snapshot it never saw, and caught 161 failures against 28 within the same budget.

**It rejects any economic claim.** At the assumed costs, the learned policy loses about $340k against
doing nothing. So the product is triage (which drives to hold spares for, and where to re-read
more often), not replacement.

**Before calling it a product, it asks for:**
- an operating point chosen from the cost curve, not a fixed 0.5%;
- a second fleet and quarter, ideally across a drive-model change;
- a failure deadline in the label: 30 days is a scheduling decision, 77 days a stocking decision;
- drift monitoring in the top decile.

## Limits

- **One operator's fleet; one quarter each** for training and test.
- **The costs are assumptions.** The ranking result (5.8 times as many failures caught within the
  same budget) does not depend on them; the savings do.
- **Investigator results come from a sample of 80** with 8 failures, which is small.
- **SMART only:** no logs, workloads or physical inspection.
