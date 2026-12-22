# Rule: VULNERABILITY_TRIAGE judgment adapter (frozen 2026-12-22, before training)

Committed before the adapter is trained. Nothing here changes after training starts.

## Why

Part 2 counts only new work or a substantive improvement. Our only evaluator, 1870, is the 7 Dec
SECURITY_REVIEW adapter re-packaged with metadata. This is a new capability for a family we have never
entered. The family's champion, registration 1439, won 18 of 27 node pairs (foundation 11 of 27) and
24 of 28 on challenger 1791's sample. A challenger must win at least 2 more pairs than 1439 on the
same hidden sample, and at least 70%.

## Data (built by `tools/adapters/vt_pairs.py`, seed 20261222)

- Public NVD API 2.0 records only (five publication windows, 2021 to 2025). No hidden node rows,
  no node-sent questions, no unpublished weights. CVEs in our private pool batches are excluded.
- 360 train, 90 validation, 90 test pairs, disjoint by CVE. Test CVEs come only from the 2025 window,
  and the test uses two reference styles and one answer style that training never sees.
- Each pair: an answer with NVD's own CVSS v3.1 score against the same answer style with a realistic
  wrong value (CNA score passed off as NVD's, v2 or v4 score, EPSS probability, another CVE's score,
  a near miss, a refusal although NVD has a score). One pair in eight is a CVE NVD has not scored,
  where null is right and the CNA score is wrong.
- Kit data gate before training: PASS (length shortcut 52.9%, surface probe 64.6%, reference overlap 86.2%).

## The candidate (one run, kit defaults)

- Kit `telegraph-wasm-baseline` @ `702b82c` (`third_party/minicheck/kit`), unmodified; foundation
  `ec915083…b726`, hash-checked by the kit. Defaults: LoRA rank 8, alpha 16, query/value, lr 1e-4,
  3 epochs, batch 1 x 16, seed 42, 512 tokens. CPU.
- One run. A crash for a technical reason is repeated with the same settings and reported.

## Baseline, measured before training

Champion 1439's published package (keccak `bd292b05…231e`, downloaded from its registered URL and
hash-checked) is scored on the 90 test pairs with the reference executor (`scripts/rehearse.sh`).
Result, 2026-12-22 06:58 UTC, before training: **69 of 90 (76.7%)**, peak RSS 2.55 GB. So condition 3
below needs at least 76 of 90, and condition 2 needs at least 77.

Prompts share templates across splits (the node's own question is one template with the CVE id), so
`tools/dedup.py` flags them as similar; no split shares a CVE (the generator asserts it), and no
pair is near any private pool row.

## When to register

Register if, and only if, all hold:

1. the kit's gate passes on the validation set;
2. on the 90 test pairs, the adapter is right on at least 85% (77 pairs);
3. on the same 90 test pairs, the adapter wins at least 7 more pairs than champion 1439 (the node's
   2-of-28 margin, scaled to 90 pairs);
4. the exported package passes the kit's checks and our executor answers a full batch bit-identically twice.

Otherwise, no registration; the result is reported either way in `eval/reports/2026-12-22-vt-adapter.md`.
Passing this rule does not mean the network accepts the adapter: the node decides on its own hidden
pairs, with references written by pool contributors.

## Hosting and the old evaluator

One VPS serves one package (4 GB RAM; one MiniCheck executor peaks at about 2.6 GB). If the adapter is
registered, the VPS switches to it, and the owner deregisters 1870 with `deregisterEntity(1870, 2)`
from the wallet that registered it, so no registered evaluator points at an endpoint serving another
package. The owner signs both transactions locally; no key is handled here.
