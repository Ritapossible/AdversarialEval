# SECURITY_REVIEW adapter, package 1.0.1 (re-registration of 1277)

The same reference-aware MiniCheck LoRA adapter as `../minicheck-ref/` (trained 2026-12-07, rule
64d4c66 + amend 0b1dda1; report `eval/reports/2026-12-07-minicheck-ref-adapter.md`), re-packaged so it
can be registered again.

Why: registration 1277 (keccak256 `0xa5220ae5…1ecb`) was rejected on 2026-12-08 before the node scored
it, because its executor URL answered 404. The registry refuses a hash it has seen
(`IntentRegistryFacet: duplicate wasm hash`) and has no way to edit a registration, so the adapter
can only be registered again under new bytes.

What changed: four `x-` extension keys in the safetensors `__metadata__` (allowed by the kit's LoRA
format): `x-package-version` 1.0.1, `x-weights-sha256`, `x-supersedes` and `x-note`. Nothing else.
`tools/repackage_adapter.py` checks that the tensor data and every required metadata key are byte for
byte the same, and the reference executor gives bit-identical scores for both packages on the same 15
pairs (`runs/rehearsal/SECURITY_REVIEW-20261220T193457Z` vs `-20261221T153724Z`).

This is not a new or improved adapter and is not presented as one. Hashes are in `HASHES.txt`.
