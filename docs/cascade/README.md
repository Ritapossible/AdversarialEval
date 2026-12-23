# Telegraph Cascade: reusable Miners from AdversarialEval

These Miners answer parts of the Cascade question set with public or authorised data only. Each is
a plain HTTPS endpoint (POST JSON, no key) and, where a node intent exists, a registered Telegraph
Miner that the network validates and ranks. Every answer carries `verified`, `evidence` (source URL
and fetch time) and `limitations`. When a source cannot settle a question the scored field is `null`
and `verified` is `false`: nothing is guessed, and nothing is mock data.

**The app:** https://adversarialeval.vercel.app/cascade puts these Miners together: an affected organisation's legal entity, sanctions status, SEC cyber disclosures, infrastructure footprint and DMARC policy; My Footprint (which of its providers you share); and CVE severity and exploitation. It is a wrapper over the Miners below, with each answer's source, limits and raw JSON shown, and a JSON download of everything on the page.

Base URL: `https://adversarialeval.vercel.app/p/<slug>/<endpoint>`. Source: `providers/services/`.

| Cascade need | Miner (slug) | Endpoint | Telegraph intent | Node status (22 Dec) |
|---|---|---|---|---|
| What infrastructure do affected organisations share? My Footprint | `infra-footprint` | `/footprint`, `/shared` | proposed: INFRASTRUCTURE_FOOTPRINT, INFRASTRUCTURE_SHARED_PROVIDERS | live, not registrable until an intent exists ([doc](infra-footprint.md), [proposed intents with examples](proposed-intents.md)) |
| What happened and what is confirmed (SEC disclosures, 8-K Item 1.05) | `sec-cyber-filings` | `/filings` | REGULATORY_FILING_MONITOR_GENERAL | registered 6758, approved 3/3 ([doc](sec-cyber-filings.md)) |
| Follow the Money: is a counterparty sanctioned? | `sanctions-list-screen` | `/screen` | SANCTIONS_SCREENING_MATCH_GENERAL | 6677 active, approved 5/5, rank 4 |
| Which vulnerability, how severe, exploited? | `cve-facts-nvd` | `/triage` | VULNERABILITY_TRIAGE_GENERAL | 6493 active |
| Who is the legal entity behind a name? | `company-register-check` | `/company` | CORPORATE_REGISTRY_LOOKUP_GENERAL | 6678 active |
| Is a domain's mail and TLS posture weak? | `dns-tls-facts` | `/dns`, `/email`, `/tls` | DNS_RECORD_LOOKUP_GENERAL, EMAIL_SECURITY_GENERAL, SSL_VERIFICATION_CERT | 6494 active |
| Did a patch's CI pass? | `ci-check-verifier` | `/patch` | CODE_PATCH_VERIFY_GENERAL | 6499 active |

Node status is read from `https://devnode.telegraphprotocol.com/api/miners/<id>/validation`.

## Real responses (trimmed, read 2026-12-22)

**Shared providers of two Australian retailers.**

```bash
curl -s https://adversarialeval.vercel.app/p/infra-footprint/shared \
  -H 'content-type: application/json' -d '{"domains":["woolworths.com.au","coles.com.au"]}'
```

`shared_count: 9`. Shared: Akamai Edge DNS (dns-hosting), plus domain-verification tokens for
Adobe, Apple, Atlassian, DocuSign, Google, Microsoft 365 and Miro (saas-verified). The answer says:
"A shared provider is a shared dependency, not evidence of a shared incident."

**Confirmed cyber-incident disclosures of a company.**

```bash
curl -s https://adversarialeval.vercel.app/p/sec-cyber-filings/filings \
  -H 'content-type: application/json' -d '{"entity":"Clorox cybersecurity incident","period":"2023"}'
```

```json
{
 "entity": "Clorox cybersecurity incident",
 "filing_count": 3,
 "filings": [
  "8-K filed 2023-11-16, items 5.07,8.01,9.01 (cyber-incident wording in the text; not an Item 1.05 report)",
  "8-K filed 2023-09-18, items 8.01 (cyber-incident wording in the text; not an Item 1.05 report)",
  "8-K filed 2023-08-14, items 8.01,9.01 (cyber-incident wording in the text; not an Item 1.05 report)"
 ],
 "verified": true
}
```

**Sanctions screen of a counterparty.**

```bash
curl -s https://adversarialeval.vercel.app/p/sanctions-list-screen/screen \
  -H 'content-type: application/json' -d '{"name":"Rosneft"}'
```

`matched: true`; first match `OPEN JOINT-STOCK COMPANY ROSNEFT OIL COMPANY (OFAC SDN; entity;
UKRAINE-EO13662, RUSSIA-EO14024; id 17022; via alias)`, also on the OFAC non-SDN, Canada and UK
lists; six lists read. Send `"detail": true` for evidence, reasons and look-alike names. A clear
answer carries `possible_match_review: true` when a listed name scored just under the match rule, and
`stale_lists` when a list was answered from an older copy; treat either as "a person should look".

## How to reuse them

- **Directly:** the URLs above, from any backend. Each endpoint also answers `GET` with query
  parameters, and `GET /p/<slug>` returns a health and description document.
- **Through Telegraph:** ask the network for the intent (for example SANCTIONS_SCREENING_MATCH_GENERAL)
  and the node routes to ranked Miners, ours among them, with scoring and payment handled by the network.
- **Your own deployment:** each Miner is one file in `providers/services/` on a shared kit
  (`providers/kit/`). `python3 -m providers.kit.selftest <slug> --url <your base>` runs its public
  truth cases against any deployment.

## Limits that apply to every Miner here

- Public or authorised sources only; each source and its terms are named in the Miner's YAML and doc.
  ASX announcements are not used: ASX's terms forbid automated and commercial use without consent.
- A shared provider, a shared vulnerability or a filing is evidence of exposure or disclosure, never
  of causation. Cascade's "do not infer causation" rule is stated in the answers themselves.
- Answers reflect the source at fetch time (`evidence[].fetched_at`); lists and filings change.
