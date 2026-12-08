# Miners track: the Nemotron Security Reviewer (NVIDIA)

A `SECURITY_REVIEW_GENERAL` miner powered by NVIDIA Nemotron, registered on Telegraph. For a
package version, every advisory id and count comes from OSV for that exact version, never from the
model. The model reads the question, ranks the advisories and explains them; for code, it names CWE
categories. Anything it can't verify gets an honest "Needs changes" with `verified: false`, never
"Secure" and never an error code.

## Registration

| | |
|---|---|
| Registration | **6350** (5 Dec, from the owner's Anjoman account; failed its first validation, fixed the same day, re-tested 3 of 4: **approved and active**, [fix report](../eval/reports/2026-12-05-miner-fix.md)) and **6231** (29 Nov, the same service; its project-wallet key was lost when the working environment was replaced). Node ids `20261205` and `29112026` |
| Intent | `SECURITY_REVIEW_GENERAL`, minimum price $0.01 |
| Transaction | Sepolia [`0x4e57971b…b2e4e44d`](https://sepolia.etherscan.io/tx/0x4e57971b0222bd0c256e642c269fbd9f505b4b4255b81047dc68a2b1e2b4e44d), 29 Nov 2026 |
| Model | `nvidia/nemotron-3.5-bolt-e4b` on NVIDIA's hosted NIM API |
| Endpoint | `POST https://adversarialeval.vercel.app/api/miner` |
| Descriptor | [`miner/nemotron-security-reviewer.yaml`](../miner/nemotron-security-reviewer.yaml), pinned by commit and sha256 |
| Code | [`verify/miner.py`](../verify/miner.py), tests in [`tests/test_miner.py`](../tests/test_miner.py) |

## Results

| Result | Evidence |
|---|---|
| **Validated by the network:** 4 of 5 graded questions passed; active and routable | [registration report](../eval/reports/2026-11-29-miner-registration.md) |
| **Scored every epoch since:** epochs 84 to 89, ranks 9 to 10 (latest score 0.0941) | node API output in [`eval/reports/raw/`](../eval/reports/raw/) |
| **Benchmark, 29 Nov** (46 public cases, rule frozen first): 33/36, 9/12 on code, median 1.2 s. The best existing miner scored 83% at 9.1 s. Small Nemotron Bolt tied the 550B Ultra | [`2026-11-29-nemotron-miner.md`](../eval/reports/2026-11-29-nemotron-miner.md) |
| **Re-measured against the market, 1 Dec** (152 paid calls through Anjoman): the most accurate of 4 providers (33/36) and the cheapest per correct task ($0.011). The node's rank 1 scored 0/36 | [`2026-12-01-ai-provider-economics.md`](../eval/reports/2026-12-01-ai-provider-economics.md) |
| **Independent buyer:** onchaindc's Nightshift explorer bought answers from it. Purchase #1 is verified on the node (signal `0x094db730…`), paid from his own wallet | [registration report](../eval/reports/2026-11-29-miner-registration.md) |
| **Used by other apps:** the Dependency.Guard Mind, the Telegraph Guard MCP tool, and the NeMo Agent Toolkit workflow | [Mind run](../eval/reports/2026-11-29-mind-with-nemotron-miner.md) |

**For other NIM builders:** [`docs/NIM_PROVIDER_KIT.md`](../docs/NIM_PROVIDER_KIT.md) explains how
to register your own NIM-backed miner with the same tooling.

## Try it

```bash
curl -X POST https://adversarialeval.vercel.app/api/miner -H 'content-type: application/json' \
  -d '{"target":"pkg:npm/minimist@1.2.5"}'
```

Expected answer: "Needs changes", 1, `GHSA-XVCH-5GV4-984H`, with the model named.

## Limits

- **Testnet,** and few requests served: most were ours.
- **A possible label error** on one code answer: CWE-259 where CWE-532 fits better. It is flagged in
  the registration report.
- **On versions that don't exist,** it answers "Needs changes" with 0 advisories instead of
  abstaining. That is harmless in effect, but wrong in form.
- **Disclosure:** the same team contributes `SECURITY_REVIEW` evaluation material. We never used
  hidden evaluation rows or evaluator weights
  ([details](../miner/README.md#disclosure-a-conflict-of-interest)).
