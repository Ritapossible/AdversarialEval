# GitHub Action: first live runs (2026-12-20)

Config: `action/telegraph_check.py` at this commit, `POST https://backend.telegraphprotocol.com/engine/ask/{miner}`,
paid from the AdversarialEval Anjoman account. No seeds (live network). One ask per row, never retried.

| Time (UTC) | Check | Target | Miner | Verdict | Cost | Signal hash | Receipt |
|---|---|---|---|---|---|---|---|
| 10:43 | tls (raw route test) | expired.badssl.com | 6494 | unverified: the host reset the connection 3 times from Vercel, so the Miner abstained (`certificate_valid: null`) | $0.01 | `0xf8760ec72cdde73267a3302805935d32f9fafffe2f45e6c2232edb38c19893f7` | `0x480d5fbfaf525f36dcd6beb04c2b09e250ef2a75877b3d7ad13c41f90e263c26` |
| about 10:50 | tls (the Action's script) | example.com | 6494 | pass: `certificate_valid` true | $0.01 | `0xda40a8d8bfb08ebaf31315ddc59e646bf1403e823b24134834b09ad475f915c7` | `0x0af28310283f9b457ff07730caf5889371f3d43983deefcb4cec409ac79d7f07` |

The first row is honest abstention, not a wrong answer: the earlier run against badssl hosts through
Vercel had 11 of 12 right. `action-selftest.yml` repeats three checks (tls, cve, ci) on GitHub's runners
once the `ANJOMAN_API_KEY` repository secret is set.
