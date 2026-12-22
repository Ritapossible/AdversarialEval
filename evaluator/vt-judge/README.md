# VULNERABILITY_TRIAGE judgment adapter (22 Dec 2026)

A new evaluator for a family we had not entered before: it judges answers to "what is NVD's own CVSS
v3.1 base score for this CVE", and prefers the answer that gives NVD's score (or null when NVD has
not scored the CVE) over realistic wrong ones: the vendor's (CNA) score passed off as NVD's, a v2 or
v4 score, an EPSS probability, another CVE's score, a near miss, or a refusal.

- Rule, frozen before training: `eval/RULE-vt-adapter.md`. Report: `eval/reports/2026-12-22-vt-adapter.md`.
- Kit `telegraph-wasm-baseline` @ `702b82c`, unmodified, kit defaults, seed 42; foundation
  `ec915083…b726`. Class `judgment` (as the live node lists the intent), LoRA rank 8, alpha 16,
  `attn.query` / `attn.value`, 512 tokens.
- Data: public NVD API 2.0 records only, 360 / 90 / 90 pairs, disjoint by CVE
  (`data/public`, `data/validation`, `data/test`, `vulnerability_triage.*`).
- Test, reference executor: 89 of 90 (98.9%); champion 1439 on the same pairs: 69 of 90.

Hashes are in `HASHES.txt`.
