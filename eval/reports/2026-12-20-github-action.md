# GitHub Action: first live runs (2026-12-20)

Config: `action/telegraph_check.py` at this commit, `POST https://backend.telegraphprotocol.com/engine/ask/{miner}`,
paid from the AdversarialEval Anjoman account. No seeds (live network). One ask per row, never retried.

| Time (UTC) | Check | Target | Miner | Verdict | Cost | Signal hash | Receipt |
|---|---|---|---|---|---|---|---|
| 10:43 | tls (raw route test) | expired.badssl.com | 6494 | unverified: the host reset the connection 3 times from Vercel, so the Miner abstained (`certificate_valid: null`) | $0.01 | `0xf8760ec72cdde73267a3302805935d32f9fafffe2f45e6c2232edb38c19893f7` | `0x480d5fbfaf525f36dcd6beb04c2b09e250ef2a75877b3d7ad13c41f90e263c26` |
| 10:44 | tls (the Action's script) | example.com | 6494 | pass: `certificate_valid` true | $0.01 | `0xda40a8d8bfb08ebaf31315ddc59e646bf1403e823b24134834b09ad475f915c7` | `0x0af28310283f9b457ff07730caf5889371f3d43983deefcb4cec409ac79d7f07` |

The first row is honest abstention, not a wrong answer: the earlier run against badssl hosts through
Vercel had 11 of 12 right. `action-selftest.yml` repeats three checks (tls, cve, ci) on GitHub's runners
once the `ANJOMAN_API_KEY` repository secret is set.

## On GitHub's runners (action-selftest run 50659373410, 17:52 UTC, conclusion success)

Repository secret `ANJOMAN_API_KEY` added by the owner. Log: https://github.com/Ritapossible/AdversarialEval/actions/runs/50659373410

| Check | Target | Miner | Verdict | Cost | Signal hash | Receipt |
|---|---|---|---|---|---|---|
| tls | example.com | 6494 | pass: `certificate_valid` true | $0.01 | `0x375f1e4ce658f5ee1a13814ffc063ae716ebc83572a3be55ee4d7e9cde39e142` | `0x856b3011d27f11c5f903a8af7a9a561ceacc9a3670f113a39f9c3fb1974f54bf` |
| cve | CVE-2021-44228 | 6493 | fail (expected): CVSS 10, threshold 7 | $0.01 | `0x088da2c86a0f561547a1dc24c77b0ddceeb41aa922179c8c6de63f8c18458e00` | `0xf36fdd77a891cec6717c37def2224f68e826801b2ae3f70925b720460a2b8c0a` |
| ci | Ritapossible/AdversarialEval@afb7e30 | 6499 | pass: `passed` true | $0.01 | `0x507bb9caba23e139ab02e1232a3944f0041c2c6c6fdeb1af2df4205240fd76d5` | `0xb4258c53a310d8c22edce62b4db738aa308d2f38339b55425d33f11ec99019f2` |
