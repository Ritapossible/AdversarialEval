# Threat Intel Feeds (IP, domain, URL, file hash) by AdversarialEval

**Telegraph Miner registration 7386** · slug `threat-intel-feeds` · Season II Part 2 · Ethereum Sepolia testnet

Is this IP, domain, URL or file hash known bad: checked against public threat feeds and malware-filtering DNS, naming which list said so.

| | |
|---|---|
| Canonical intent(s) | THREAT_INTELLIGENCE_INDICATOR, URL_SCAN_VERDICT, MALWARE_DETECTION_HASH |
| Node validation (31 Dec 2026) | THREAT_INTELLIGENCE_INDICATOR approved 4/4; URL_SCAN_VERDICT approved 3/3; MALWARE_DETECTION_HASH approved 2/2 |
| Node rank | URL rank 25 (epoch 303); the other two not scored recently |
| Status | active |
| Sources | abuse.ch URLhaus and Feodo Tracker, OpenPhish, Phishing Army, malware-filter lists, Spamhaus DROP, IPsum, Tor exit list, Cloudflare and Control D malware-filtering DNS, CIRCL hashlookup, MalShare (terms in [`NOTICE.md`](../../NOTICE.md#part-2-miners-data-sources-and-terms-31-dec-2026)) |
| Price | free when called directly; $0.01 per answer through Telegraph |
| Network | Telegraph testnet node `devnode.telegraphprotocol.com`, Sepolia |

## Files

- Registered Miner YAML: [`miner/threat-intel-feeds.yaml`](../../miner/threat-intel-feeds.yaml)
- Code: [`providers/services/threatintel.py`](../../providers/services/threatintel.py) on the shared kit [`providers/`](../../providers/README.md)
- Truth cases: [`providers/cases/threat-intel-feeds.jsonl`](../../providers/cases/threat-intel-feeds.jsonl)

## Try it (free, direct)

```bash
# THREAT_INTELLIGENCE_INDICATOR
curl -s -X POST https://adversarialeval.vercel.app/p/threat-intel-feeds/indicator \
  -H 'content-type: application/json' \
  -d '{"indicator": "185.220.101.1"}'
```
Answer on 31 Dec 2026: "185.220.101.1 is reported as malicious (IPsum: 2 blocklists)."

```bash
# URL_SCAN_VERDICT
curl -s -X POST https://adversarialeval.vercel.app/p/threat-intel-feeds/url \
  -H 'content-type: application/json' \
  -d '{"url": "https://example.com/"}'
```
Answer on 31 Dec 2026: "https://example.com/ is not listed as phishing or malware in the feeds checked, so it looks safe to visit."

```bash
# MALWARE_DETECTION_HASH
curl -s -X POST https://adversarialeval.vercel.app/p/threat-intel-feeds/hash \
  -H 'content-type: application/json' \
  -d '{"indicator": "44d88612fea8a8f36de82e1278abb02f"}'
```
Answer on 31 Dec 2026: "44d88612fea8a8f36de82e1278abb02f is reported as malicious (malshare.com)."

Every answer leads with a plain sentence, then the intent's fields, `verified`, `evidence` (source URL and fetch time) and `limitations`.
When a source can't settle the question, the scored field is null and `verified` is false, never a guess.

## Test it

```bash
git clone https://github.com/Ritapossible/AdversarialEval && cd AdversarialEval
pip install -r requirements-ci.txt
python -m providers.kit.selftest threat-intel-feeds --url https://adversarialeval.vercel.app/p/threat-intel-feeds
```

Result against the live endpoint on 31 Dec 2026: **11/11 truth cases passed**, p50 476 ms median latency.
The same truth cases run on every push (`scripts/ci_local.sh`) and on a schedule against the live endpoint
([`miner-health.yml`](../../.github/workflows/miner-health.yml)).

## Limits

Testnet only; no real paid production use is claimed. Ranks change every scoring round, because each round asks one
question per intent. Answers reflect the sources at fetch time (cached up to 300 s).
Demo of all Part 2 Miners: https://adversarialeval.vercel.app/videos#part2-demo
