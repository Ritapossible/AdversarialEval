# DNS and TLS Facts (two resolvers, live handshake) by AdversarialEval

**Telegraph Miner registration 6494** · slug `dns-tls-facts` · Season II Part 2 · Ethereum Sepolia testnet

DNS records checked on two independent resolvers, a live TLS certificate check with revocation, and SPF/DMARC email security, each answer saying whether the sources agree.

| | |
|---|---|
| Canonical intent(s) | DNS_RECORD_LOOKUP_GENERAL, EMAIL_SECURITY_GENERAL, SSL_VERIFICATION_CERT |
| Node validation (31 Dec 2026) | DNS_RECORD_LOOKUP_GENERAL approved 4/4; SSL_VERIFICATION_CERT approved 3/3; EMAIL_SECURITY_GENERAL approved 2/3 |
| Node rank | DNS rank 7 of 32, email rank 8 of 35 (epoch 320); SSL rank 11 of 41 (epoch 319) |
| Status | active |
| Sources | Cloudflare and Google DNS-over-HTTPS, a live TLS handshake, the CA's revocation data (terms in [`NOTICE.md`](../../NOTICE.md#part-2-miners-data-sources-and-terms-31-dec-2026)) |
| Price | free when called directly; $0.01 per answer through Telegraph |
| Network | Telegraph testnet node `devnode.telegraphprotocol.com`, Sepolia |

## Files

- Registered Miner YAML: [`miner/dns-tls-facts.yaml`](../../miner/dns-tls-facts.yaml)
- Code: [`providers/services/dnstls.py`](../../providers/services/dnstls.py) on the shared kit [`providers/`](../../providers/README.md)
- Truth cases: [`providers/cases/dns-tls-facts.jsonl`](../../providers/cases/dns-tls-facts.jsonl)

## Try it (free, direct)

```bash
# DNS_RECORD_LOOKUP_GENERAL
curl -s -X POST https://adversarialeval.vercel.app/p/dns-tls-facts/dns \
  -H 'content-type: application/json' \
  -d '{"name": "example.com", "record_type": "A"}'
```
Answer on 31 Dec 2026: "A lookup for example.com: NOERROR, 2 record(s); 2 of 2 resolvers agree."

```bash
# EMAIL_SECURITY_GENERAL
curl -s -X POST https://adversarialeval.vercel.app/p/dns-tls-facts/email \
  -H 'content-type: application/json' \
  -d '{"domain": "google.com", "record_type": "DMARC"}'
```
Answer on 31 Dec 2026: "TXT lookup for _dmarc.google.com: NOERROR, 1 record(s); 2 of 2 resolvers agree."

```bash
# SSL_VERIFICATION_CERT
curl -s -X POST https://adversarialeval.vercel.app/p/dns-tls-facts/tls \
  -H 'content-type: application/json' \
  -d '{"host": "github.com"}'
```
Answer on 31 Dec 2026: "The certificate of github.com:443 is valid and trusted (issuer Let's Encrypt, expires Mar 27 23:42:09 2027 GMT, not revoked)."

Every answer leads with a plain sentence, then the intent's fields, `verified`, `evidence` (source URL and fetch time) and `limitations`.
When a source can't settle the question, the scored field is null and `verified` is false, never a guess.

## Test it

```bash
git clone https://github.com/Ritapossible/AdversarialEval && cd AdversarialEval
pip install -r requirements-ci.txt
python -m providers.kit.selftest dns-tls-facts --url https://adversarialeval.vercel.app/p/dns-tls-facts
```

Result against the live endpoint on 31 Dec 2026: **23/23 truth cases passed**, p50 189 ms median latency.
The same truth cases run on every push (`scripts/ci_local.sh`) and on a schedule against the live endpoint
([`miner-health.yml`](../../.github/workflows/miner-health.yml)).

## Limits

Testnet only; no real paid production use is claimed. Ranks change every scoring round, because each round asks one
question per intent. Answers reflect the sources at fetch time (cached up to 300 s).
Demo of all Part 2 Miners: https://adversarialeval.vercel.app/videos#part2-demo
