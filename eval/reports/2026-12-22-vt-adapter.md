# VULNERABILITY_TRIAGE judgment adapter: result (2026-12-22)

Rule frozen before training: `eval/RULE-vt-adapter.md` (commit f035724). **All four conditions hold;
the adapter is to be registered**, and evaluator 1870 deregistered in the same step.

## Config

- Kit `telegraph-wasm-baseline` @ `702b82c` (`third_party/minicheck/kit`), unmodified; foundation
  `ec915083…b726` (MiniCheck-DeBERTa-v3-Large @ `2f2d01a5`), hash-checked by the kit.
- Kit defaults: LoRA rank 8, alpha 16, `attn.query`/`attn.value`, lr 1e-4, 3 epochs, batch 1 x 16,
  **seed 42**, 512 tokens, CPU. Base `--base-checkpoint ../foundation-ref/training-base`.
- One run, 07:01 to 08:57 UTC. (A first start failed in seconds because the training base path was
  missing; no training happened. Log kept as `train-attempt0-no-base.log`.)
- Data: 360 train / 90 validation / 90 test, public NVD API 2.0 only, disjoint by CVE, built by
  `tools/adapters/vt_pairs.py` (seed 20261222).

## Results

| Measure | Result | Needed |
|---|---|---|
| Kit data gate (train) | PASS | PASS |
| Validation accuracy, epochs 0/1/2 | 1.000 / 1.000 / 1.000 (loss 0.0156 / 0.0060 / 0.0041) | |
| 1. Kit gate on the held-out split | **PASS**: 98.9%, length baseline 53.3%, negative memorisation 3.3% | PASS |
| 2. Test, reference executor (`scripts/rehearse.sh`) | **89 / 90 (98.9%)**, 6 requests, identity echoed each time | ≥ 77 |
| 3. Margin over champion 1439 (69 / 90, measured before training) | **+20** | ≥ +7 |
| 4a. Export twice | identical bytes (sha256 `e210b7ea…0675` both) | identical |
| 4b. Executor twice on the same batch | 15 / 15 scores identical to the float (runs `…090029Z`, `…092403Z`) | identical |
| Executor peak RSS | 2.50 / 2.56 GB | fits the 4 GB VPS |

Per request (15 pairs each): 15, 15, 15, 15, 15, 14.

## Package

`evaluator/vt-judge/VULNERABILITY_TRIAGE.safetensors`: keccak256
`0xd08987ec00978a33e76ca2d24460854428c70cc71b136f681d2aab89b776dccc`, sha256 `e210b7ea…0675`, 3,162,928 bytes.
Metadata: `abi` lora-v2, `class` judgment, rank 8, foundation and tokenizer hashes as above.

**Kit catalog note.** `adapterbuild lora` refuses with `class_mismatch`: its offline catalog lists
VULNERABILITY_TRIAGE as hybrid. The live node (`/engine/v1/intents/VULNERABILITY_TRIAGE`) says
`"class":"judgment"` and "it takes an Evaluator adapter (a LoRA package declaring class judgment)",
and champion 1439 is registered as judgment. The node decides what it accepts, so the package
declares judgment. Same situation and decision as the 7 Dec SECURITY_REVIEW adapter.

## Limits

- Our test pairs are ours: the node judges on its own hidden pairs, with references written by pool
  contributors. A 98.9% here does not mean the node will rank the adapter first.
- The test is from one NVD publication window (2025) with unseen prompt and answer styles, but the
  question shape is one template, as the node's own question is.
- Validation was 100% from epoch 0: the task is narrow, so the test split (unseen styles) and the
  champion comparison carry the evidence, not validation.

## VPS switch (22 Dec)

Owner ran `git pull` and `deploy/setup_vm.sh` on the VPS at about 10:38 local; kit pinned at
`702b82c`, foundation verified. Public health check from outside (node client, SSRF guard on),
`deploy/healthcheck.sh https://38-49-219-17.sslip.io/`: identity echoed for adapter `d08987ec…dccc`,
**15 / 15** validation pairs, 2m48s. (Run on the VPS itself, the check stopped with `go: command not
found` because the login shell lacked `/usr/local/go/bin`; the script now adds it.)

## Registration (22 Dec, owner's wallet `0x31Cf…3095`, Sepolia)

Read from the chain (`eth_getLogs` on the registry diamond `0x72a7…a08b`), not from the node, which
had not yet indexed it at 09:50 UTC:

| Step | Block | Transaction | Event data |
|---|---|---|---|
| Register VULNERABILITY_TRIAGE adapter | 12388909 | `0x07938a590515b75acdd874b330b6e29f02e07a894458e0cc13f69c4ce428507f` | registration **1944** (0x798), package hash `d08987ec…dccc` |
| Deregister 1870 (SECURITY_REVIEW) | 12388911 | `0xdceade4efd36990913b075efb518e0920ba7d75eba0657c52826ce4cc95a7c26` | entity 1870 (0x74e), type 2; bond released |

The page ran the `eth_call` dry run before each send ("registration id would be 1944"; removal check
passed). Bond was already held and approved, so no new bond was bought.

## Next

1. Done (above). Owner updates the VPS (`deploy/README.md`, "Switching the VM to a new package"); healthcheck must
   echo keccak `d08987ec…dccc`.
2. Done (above). Owner signs `site/register-evaluator.html`: register (step 3), then `deregisterEntity(1870, 2)`
   (step 4).
3. Record the node's verdict on 1944 here.
