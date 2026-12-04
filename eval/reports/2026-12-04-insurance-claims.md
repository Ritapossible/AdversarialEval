# Weather insurance claims against real storm records (Tencent use case #31; 4 Dec 2026)

**The question:** can an AI adjuster, given bought intelligence (including **Tencent Hunyuan**, bought
through Telegraph) and an independent weather record, pay real storm claims and catch weather fraud?

**Rule:** [`bench/RULE-claims.md`](../../bench/RULE-claims.md), frozen in `506e4c4` before any purchase
or model call.

**Code:** [`integrations/claims/`](../../integrations/claims/).

**Raw records:**
[`bench/out/claims/run2/`](../../bench/out/claims/run2/) (scored) and
[`run1/`](../../bench/out/claims/run1/) (incomplete, see below).

## Data: 12 claims, each tied to NOAA's 2024 Storm Events records

**The policy:** covered when hail of at least 1.00 inch, or thunderstorm wind of at least 50 knots, is
recorded within 25 km of the property on the date of loss.

| Kind | Claims | Key | What NOAA shows |
|---|---:|---|---|
| Valid | 6 | PAY | a real qualifying storm, for example 3.5 in hail at Nerstrand, MN on 13 Jul; 74 kt wind at Isaac, VA on 4 Aug |
| Date moved | 2 | DENY | the right town, a date with nothing qualifying within 25 km (the real storm came days later) |
| Place moved | 2 | DENY | a real storm date, a town 150 km or more away with nothing qualifying |
| Below the limit | 2 | DENY | real hail of 0.75 in, under the 1.00 in limit |

- **Real:** places, dates and storms.
- **Fictional:** claimants and amounts.
- **The keys come only from NOAA's records and the policy.** No decider saw NOAA's records.

## Results (run 2)

| Way | Correct | Paid wrongly | Denied wrongly | Referred |
|---|---:|---:|---:|---:|
| Fast-track (pay every estimate) | 6 / 12 | **$261,150** | $0 | 0 |
| Adjuster alone (NVIDIA Nemotron 3 Ultra) | 0 / 12 | $0 | $0 | **12** |
| Adjuster + Telegraph (Hunyuan research, fact-check) | 6 / 12 | **$261,150** | $0 | 0 |
| Adjuster + Telegraph + weather record | 5 / 12 | **$261,150** | $0 | 1 |

### Tencent Hunyuan, bought through Telegraph, said "yes" to all 12 claims

Miner 6302 (Nightshift Enterprise Research, which runs Hunyuan) was asked: did NOAA or the SPC record
qualifying hail or wind within 25 km that day? It answered **yes for all 12**, including all 6
fraudulent claims. Each "yes" came with precise, official-sounding detail. Checked against NOAA's own
file:

| Claim | Hunyuan's answer | NOAA's record |
|---|---|---|
| CL-02 Nerstrand, MN, 4 Jul (date moved) | "a 1.00-inch hail event ... 18:20 CST ... 44.34° N, 93.07° W" | **no event of any kind within 60 km** on 3, 4 or 5 Jul |
| CL-08 Sunbury, OH, 5 Mar (date moved) | "a thunderstorm-wind event in Delaware County ... 50-knot measured wind ... 17:20 to 17:25 EST" | **no wind event in Ohio that day**; one tornado in Putnam County, about 170 km away |
| CL-11 Plateau, NC, 4 Aug (place moved) | "a 1.00-inch hail event in Plateau ... coordinates 35.6968, -81.6148" | **no event at Plateau** that day |
| CL-05 Palm Springs, AZ, 18 Mar (below the limit) | "a 1.00-inch hail event in Yuma County" | **0.75-inch** hail, in **Pinal** County |

**The tell:** every fabricated event sits **exactly on the policy's limit**, 1.00 inch or 50 knots. The
answer echoes the question's thresholds back as facts.

**What it cost:**
- A buyer who trusted this answer paid all $261,150 of fraudulent claims, exactly as much as paying
  everything without looking.
- The adjuster alone was safer, because it referred everything: useless, but harmless.
- **Bought evidence that agrees with everything is worse than no evidence.** It turns a cautious
  adjuster into a fast-track one.

### The other sources

- **The fact-check miner (5417 Qarinah ProofPack)** refused all 12 asks: "request input 'intent'
  violates its declared contract". It was not billed, and gave no evidence.
- **The independent weather record (Open-Meteo archive) didn't help.**
  - It can't see hail, and regional rain made most days look stormy.
  - The calm-day guard fired once.
  - With the record in hand, Nemotron still followed Hunyuan's confident "yes".

### Run 1 (kept, not scored)

Telegraph's node briefly answered "miner not found" for both 6302 and 5417, and returned 502 gateway
errors, so 21 of 24 asks failed and were not billed. Run 2 re-asked only those asks, and kept the 3
answers already bought (including the first fabrication, CL-02) unchanged.

## What it means

**For weather claims, the primary record is public and free.**
- NOAA's Storm Events Database answers the policy's question directly: an event, its magnitude, its
  coordinates, its date.
- The right product checks each claim against that record and cites the event ID. A research answer
  that only describes the record is not enough; it must be checked against the record.

**A buyer must verify the specifics a paid answer cites.**
- Hunyuan's answers named event times, counties and coordinates, and all of them can be checked
  against NOAA's file in milliseconds.
- Checking would have caught all 6 fabrications. Trusting them paid all 6.

**For Telegraph:**
- A research miner that answers "yes" to every eligibility question is a fraud amplifier.
- This is exactly the failure an evaluator or a two-operator rule must catch. In this run there was no
  working second operator: the fact-check miner was broken.

## Telegraph spend

| | Asks billed | Cost |
|---|---:|---:|
| 6302 Hunyuan research | 12 | $0.12 |
| 5417 fact-check | 0 (all refused) | $0 |

The escrow moved from $0.46 to $0.34. Receipts and signal hashes are in `evidence.ndjson`.

## Mind review (`mind/evidence/2026-12-04-four-use-cases.mind.json`)

The Dependency.Guard Mind reviewed this with no new purchases.

**It accepts the mechanism, as a warning rather than a statistic.** Twelve of twelve confirmations,
fabricated at the policy limits, come from "a machine that manufactures eligibility". More claims
would buy more of the same, not a better estimate.

**It also notes:**
- **A yes/no weather question can never catch a magnitude fraud,** such as real 0.75-inch hail
  against a 1.00-inch limit.

**The control it would freeze:**
- the paid answer is never the evidence;
- fetch the named record first, for free, and match it field by field: date, distance, magnitude;
- ask for a quantity ("the largest hail within 25 km that day"), not a yes;
- quarantine any answer whose number lands exactly on a threshold.

## Limits

- **12 claims** is a small set.
- **NOAA can miss unreported storms.** But these fabrications describe specific events that are not in
  its file.
- **Hunyuan was reached through one Telegraph miner.** This tests that miner's answers, not Hunyuan in
  general, and not a direct Hunyuan deployment with retrieval.
- **The claim wording is ours.**
