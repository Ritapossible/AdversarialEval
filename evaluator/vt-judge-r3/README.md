# VULNERABILITY_TRIAGE adapter r3 (package 1.0.0)

A new LoRA adapter for the VULNERABILITY_TRIAGE judgment family (NVD CVSS v3.1 base score for a CVE),
trained under the rule `eval/RULE-vt-adapter-r3.md` (frozen before training) on wider public NVD data.
Report: `eval/reports/2026-12-28-vt-adapter-r3.md`.

- keccak256 `0xf6b02024ec49eac254786d8ca9295a30c91b01e175c821576df95a8d41690a23` (register this)
- sha256 `bbe0dc98eb0ec4c0bdd7b0b381418e3aa794efb63452f2476fdcd5272622fa69`, 3,162,928 bytes
- class judgment, lora-v2, rank 8, foundation `ec915083…b726`, tokenizer `8bfb874b…`
- Supersedes registration 2065 (r2, rejected 2026-12-28: won 25 of 30 vs 24, needed 26).
