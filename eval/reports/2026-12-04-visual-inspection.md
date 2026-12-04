# Visual inspection of real products against a spec (NVIDIA use case #27; 4 Dec 2026)

**The question:** can NVIDIA vision models inspect real products against a written specification, and
what does each policy cost in escaped defects and good units thrown away?

**Rule:** [`bench/RULE-inspection.md`](../../bench/RULE-inspection.md), frozen in `904f638` before any
model call.

**Code:** [`integrations/inspection/`](../../integrations/inspection/).

**Raw records:** [`bench/out/inspection/run1/`](../../bench/out/inspection/run1/): every call, with
the model's stated defect.

## Data

The source is **Amazon's VisA dataset** (CC BY 4.0): photographs of real units with real manufacturing
anomalies, labelled by its authors. From VisA's own test split (seed 27):

| Category | Defective | Good | Real defects in the sample |
|---|---:|---:|---|
| Circuit board (pcb1) | 12 | 12 | melted, missing, scratched, bent parts |
| Capsules | 12 | 12 | bubbles, discolouration, scratches, leaks |
| Cashew | 12 | 12 | stuck together, holes, scratches, broken edges, burns |
| Tea-light candles | 12 | 12 | colour spots, odd wick, extra wax, damaged packaging |

Each category also has a written spec of a good unit and one known-good reference image from VisA's
training split.

## Results (96 units, 48 defective)

| Policy | Defects caught | Escaped | Good units rejected | Held for a person |
|---|---:|---:|---:|---:|
| **Super VL 120B, with reference** | **34** (71%) | 14 | 8 (17%) | 0 |
| Super VL 120B, no reference | 21 (44%) | 27 | 0 | 0 |
| Nano Omni 30B, with reference | 22 (46%) | 26 | 3 | 0 |
| Consensus (Super + Nano, both with reference) | 22 | 14 | **0** | 23 |

**By category,** for Super VL with the reference:

| | Caught | Escaped | Good rejected |
|---|---:|---:|---:|
| Capsules | 10 / 12 | 2 | 0 |
| Candles | 11 / 12 | 1 | 4 |
| Cashews | 8 / 12 | 4 | 2 |
| Circuit boards | 5 / 12 | 7 | 2 |

## What it means

**A reference image is the single biggest lever.**
- The same model, with the same spec, caught **34 defects with a known-good unit to compare against,
  and 21 without**.
- Capsules went from 3 to 10 of 12, and circuit boards from 1 to 5. Small bubbles and melted spots are
  hard to judge in isolation and much easier side by side.
- The cost is false rejects: 8 good units, against none without the reference.

**The false rejects are partly the labels' fault, partly the model's.**
- Four were "foreign particles" or "a dark spot" on good candle and cashew units. Some may be real
  dust that VisA did not label.
- Others are plain errors: a good circuit board rejected for being "rotated 180 degrees relative to
  reference", which the spec says is normal variation.

**Circuit boards are the weak spot.**
- Even with the reference, 7 of 12 defective boards passed. Five of the escapes are small "melt" marks.
- A board line would need higher-resolution crops or a model trained for it, not a general vision model.

**Consensus trades throughput for safety.**
- When two different NVIDIA models must agree, no good unit was rejected, and escaped defects stayed at
  14, the same as Super alone.
- But 23 units (24%) went to a person. That suits high-value or regulated lines (pharmaceutical
  capsules), not a fast food line.

## Cost and speed

On NVIDIA's hosted API:
- **Super VL with reference:** a median of 2.1 s per unit, about 1,140 prompt tokens per unit (two
  images).
- **Nano Omni:** 0.9 s.

At OpenRouter's public list price for Super VL ($0.15 and $0.47 per million tokens in and out), the
reference policy costs about **$0.0002 per unit inspected**.

## Telegraph

None was used. No Telegraph intent inspects products or describes images with a response format:
`IMAGE_VERIFICATION_GENERAL` asks whether an image was manipulated, which is not this question.

This is a gap in the market, not something to fill with an irrelevant purchase. A miner selling
reference-based inspection verdicts would be a real product, and this benchmark is ready to evaluate
one.

## Mind review (`mind/evidence/2026-12-04-four-use-cases.mind.json`)

The Dependency.Guard Mind reviewed this with no new purchases.

**It accepts the reference-image ablation.** On the same 96 units, the reference took Super VL from 21
to 34 defects caught. Super with the reference is 81% precise (34 of the 42 units it rejected).

**It adds two corrections:**
- **"0 good rejected" for the consensus is a bound, not a fact.** Zero in 48 is consistent with up to
  about 6%.
- **The consensus still lets 14 of 48 defects (29%) through silently,** while holding 24% of units.
  So it ranks work for a person; it can't be the gate.

## Limits

- **96 units in 4 categories:** a small sample.
- **VisA's photographs are taken in controlled conditions.** A real line adds motion, glare and
  clutter.
- **The specs are ours,** written from VisA's defect list before any model saw an image.
- **VisA's labels may miss some real blemishes,** so part of the false-reject count may be correct
  calls.
