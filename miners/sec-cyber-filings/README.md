# Regulatory Filings with Cyber-Incident Disclosures (SEC EDGAR, Federal Register) by AdversarialEval

**Telegraph Miner registration 6758** · slug `sec-cyber-filings` · Season II Part 2 · Ethereum Sepolia testnet

A US company's SEC filings in a period, with cyber-incident disclosures (8-K Item 1.05) called out, straight from EDGAR.

| | |
|---|---|
| Canonical intent(s) | REGULATORY_FILING_MONITOR_GENERAL |
| Node validation (31 Dec 2026) | REGULATORY_FILING_MONITOR_GENERAL approved 3/3 |
| Node rank | not scored in epoch 320; rank 28 of 35 in epoch 319 |
| Status | active |
| Sources | SEC EDGAR (8-K Item 1.05 cyber disclosures and all filings) (terms in [`NOTICE.md`](../../NOTICE.md#part-2-miners-data-sources-and-terms-31-dec-2026)) |
| Price | free when called directly; $0.01 per answer through Telegraph |
| Network | Telegraph testnet node `devnode.telegraphprotocol.com`, Sepolia |

## Files

- Registered Miner YAML: [`miner/sec-cyber-filings.yaml`](../../miner/sec-cyber-filings.yaml)
- Code: [`providers/services/filings.py`](../../providers/services/filings.py) on the shared kit [`providers/`](../../providers/README.md)
- Truth cases: [`providers/cases/sec-cyber-filings.jsonl`](../../providers/cases/sec-cyber-filings.jsonl)

## Try it (free, direct)

```bash
# REGULATORY_FILING_MONITOR_GENERAL
curl -s -X POST https://adversarialeval.vercel.app/p/sec-cyber-filings/filings \
  -H 'content-type: application/json' \
  -d '{"entity": "UnitedHealth Group", "period": "2024"}'
```
Answer on 31 Dec 2026: "UNITEDHEALTH GROUP INC (UNH), CIK 731766 made 188 filing(s) with the SEC in calendar 2024 (2024-01-01 to 2024-12-31): 4 138, 8-K 17, 144 6, 424B5 4, 10-Q 3, 8-K/A 3, SC 13G/A 3, UPLOAD 3, 3 2, CORRESP 2, FWP 2, 10-K 1, 11-K 1, DEF 14A 1, DEFA14A 1, PX14A6G 1; 42 excluding insider ownership forms 3/4/5 and 144. Newest company filings: 8-K: Current report (other events; financial statements and exhibits), filed 2024-12-04; 8-K: Current report (Regulation FD disclosure; financial statements and exhibits), filed 2024-12-03; 8-K: Current report (Regulation FD disclosure; financial statements and exhibits), filed 2024-11-26."

Every answer leads with a plain sentence, then the intent's fields, `verified`, `evidence` (source URL and fetch time) and `limitations`.
When a source can't settle the question, the scored field is null and `verified` is false, never a guess.

## Test it

```bash
git clone https://github.com/Ritapossible/AdversarialEval && cd AdversarialEval
pip install -r requirements-ci.txt
python -m providers.kit.selftest sec-cyber-filings --url https://adversarialeval.vercel.app/p/sec-cyber-filings
```

Result against the live endpoint on 31 Dec 2026: **8/8 truth cases passed**, p50 171 ms median latency.
The same truth cases run on every push (`scripts/ci_local.sh`) and on a schedule against the live endpoint
([`miner-health.yml`](../../.github/workflows/miner-health.yml)).

## Limits

Testnet only; no real paid production use is claimed. Ranks change every scoring round, because each round asks one
question per intent. Answers reflect the sources at fetch time (cached up to 300 s).
Demo of all Part 2 Miners: https://adversarialeval.vercel.app/videos#part2-demo
