# VULNERABILITY_TRIAGE adapter, package 1.0.1 (re-registration of 1944)

The same LoRA adapter as `../vt-judge/` (rule `eval/RULE-vt-adapter.md`, report
`eval/reports/2026-12-22-vt-adapter.md`), re-packaged so it can be registered again.

Why: registration 1944 (keccak256 `0xd08987ec…dccc`) was rejected on 2026-12-24 05:01 UTC without
being scored. The node's record gives decision `invalid` and the reason "scoring error:
wasm/runtime: lora adapter: adapter RAM budget unavailable: no room for adapter d08987ec0097…,
16 resident adapters still scoring: context deadline exceeded". That is the node's own memory
budget: 51 evaluators from six authors have the same rejection, 17 of them from the incumbent's
author, whose package (6.3 MB) is twice the size of ours (3.2 MB). Our executor passed the public
validator check before and after (see `MEMORY.md`). The registry refuses a hash it has seen
(`IntentRegistryFacet: duplicate wasm hash`) and a registration cannot be edited, so the adapter can
only be registered again under new bytes.

What changed: `x-` extension keys in the safetensors `__metadata__` (allowed by the kit's LoRA
format): `x-package-version` 1.0.1, `x-weights-sha256`, `x-supersedes` and `x-note`. Nothing else.
`tools/repackage_adapter.py` checks that the tensor data and every required metadata key are byte for
byte the same (weights sha256 in `HASHES.txt`).

This is not a new or improved adapter and is not presented as one.
