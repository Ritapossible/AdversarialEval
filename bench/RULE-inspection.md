# Rule: visual inspection of real products against a spec (use case #27; frozen 4 Dec 2026, before any model call)

**The question:** can NVIDIA vision models inspect real products against a written specification, and
what does each policy cost in escaped defects and wrongly rejected good units?

## Data: real products, real defects

**The source:** Amazon's VisA dataset (`VisA_20220922.tar`, CC BY 4.0, licence copied to
`integrations/inspection/data/LICENSE-VisA.txt`). It holds photographs of real units with real
manufacturing anomalies, labelled by its authors.

**The sample:** built by `integrations/inspection/build_set.py` (seed 27) from VisA's own test split.

| Category | Defective | Good | Examples of the real defects |
|---|---:|---:|---|
| pcb1 (assembled circuit board) | 12 | 12 | melted, missing, scratched, bent parts |
| capsules | 12 | 12 | bubbles, discolouration, scratches, leaks |
| cashew | 12 | 12 | stuck together, holes, scratches, broken edges, burns |
| candle (tea-lights) | 12 | 12 | damaged packaging, colour spots, odd wick, extra wax |

- **Each category also has one known-good reference unit** from VisA's training split.
- **Each category has a written specification** of a good unit (`set.json`, `specs`). It was written
  to cover VisA's defect types before any model saw an image.
- **The keys:** defective = REJECT, good = PASS.

## Policies

| Policy | Inspector |
|---|---|
| Super VL with reference | NVIDIA Nemotron 3.5 Super VL 120B sees the spec, the reference and the unit |
| Super VL without reference | the same model, spec and unit only |
| Nano Omni with reference | NVIDIA Nemotron 3 Nano Omni 30B, spec, reference and unit |
| Consensus | Super VL and Nano Omni, both with the reference: agree, take that verdict; disagree, HOLD for a person |

All calls run at temperature 0 with reasoning off. That is 288 calls, logged as they happen.

## Telegraph

None is used here. No Telegraph intent inspects products or captions images with a response format;
`IMAGE_VERIFICATION_GENERAL` checks whether an image was manipulated, which is not the question. This
is reported as a gap, not filled with an irrelevant purchase.

## Scored

**Per policy:**
- defects caught and escaped;
- good units wrongly rejected;
- units held for a person.

Also reported per category, and per model: calls without a usable verdict, median time and tokens.

## Limits stated in advance

- **96 units in 4 categories** is a small sample.
- **VisA photographs are taken in controlled conditions.** A real line adds motion, glare and varied
  backgrounds.
- **The specs are ours,** written from VisA's defect list.
- **One reference image per category.**
