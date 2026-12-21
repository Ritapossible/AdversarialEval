# infra-footprint: shared providers from public DNS (for Telegraph Cascade)

**What it does.** For an organisation's domain it lists the outside providers the domain visibly
depends on, by layer, and for 2-6 domains it lists the providers they share. It answers Cascade's
question "What infrastructure or service providers do affected organisations share?" and feeds
"My Footprint" exposure checks, without inventing relationships.

**Base URL:** `https://adversarialeval.vercel.app/p/infra-footprint` (POST JSON, or GET with query
parameters). Health: `GET /p/infra-footprint`. No key needed. Source: `providers/services/footprint.py`.

| Endpoint | Input | Scored field | Other fields |
|---|---|---|---|
| `/footprint` | `{"domain": "woolworths.com.au"}` (a URL or email address also works) | `provider_count` | `providers: [{provider, layer, record}]`, `unattributed`, `asns`, `spf`, `dmarc` |
| `/shared` | `{"domains": ["a.com.au", "b.com.au"]}` (2-6) | `shared_count` | `shared: [{provider, layer, domains, records}]`, `footprints` |

Every answer also carries `answer`, `verified`, `confidence`, `reason`, `evidence[]` (resolver URL
per record set) and `limitations[]`.

**Layers and the record behind each:** `dns-hosting` (NS), `email-inbound` (MX), `email-sending`
(SPF includes, plus one level of the domain's own includes), `dmarc-reporting` (DMARC rua/ruf
addresses), `web-edge` (CNAME chain of www), `network` (origin AS of the web addresses, Team
Cymru), `saas-verified` (domain-verification TXT tokens).

**How it is verified.** Each DNS question goes to two independent DNS-over-HTTPS resolvers
(Cloudflare and Google). If they differ on NS, MX, TXT or CNAME, confidence drops to 0.8 and the
names are listed in `limitations`. If neither answers NS or MX, the answer is `verified: false`
with `provider_count: null`: nothing is guessed. A provider is named only when a record matches the
published suffix table in the source; anything else is returned under `unattributed`.

**What it must not be used for (stated in every answer):**
- A shared provider is a shared dependency, not evidence of a shared incident or attack.
- A verification token shows the domain was proved to that service at some time, not current use.
- Only DNS-visible dependencies appear. Embedded scripts (for example a reviews widget), APIs,
  payroll, logistics and private links are not visible in DNS. A software supply-chain incident
  such as Yotpo's downstream exposure needs another source.

**Telegraph intents.** No published node intent fits this output, so the two endpoints carry
proposed intents: `INFRASTRUCTURE_FOOTPRINT` and `INFRASTRUCTURE_SHARED_PROVIDERS` (schemas in
`providers/schemas/proposed/`). Direct calls work today; it will be registered once an intent exists.

**Live example** (`POST /shared`, 2026-12-21, trimmed):

```json
{
 "answer": "25 provider(s) are shared by at least two of woolworths.com.au, auspost.com.au, bunnings.com.au, nab.com.au, yotpo.com: AWS Route 53 (DNS hosting, 2 of 5); Microsoft 365 (Exchange Online) (inbound email, 3 of 5); Google Workspace (inbound email, 2 of 5); Salesforce (email sending, 4 of 5) and more. A shared provider is a shared dependency, not evidence of a shared incident.",
 "domains": [
  "woolworths.com.au",
  "auspost.com.au",
  "bunnings.com.au",
  "nab.com.au",
  "yotpo.com"
 ],
 "shared_count": 25,
 "shared": [
  {
   "provider": "AWS Route 53",
   "layer": "dns-hosting",
   "domains": [
    "auspost.com.au",
    "yotpo.com"
   ],
   "records": [
    "auspost.com.au: NS ns-1137.awsdns-14.org",
    "yotpo.com: NS ns-1194.awsdns-21.org"
   ]
  },
  {
   "provider": "Microsoft 365 (Exchange Online)",
   "layer": "email-inbound",
   "domains": [
    "auspost.com.au",
    "bunnings.com.au",
    "nab.com.au"
   ],
   "records": [
    "auspost.com.au: MX 5 auspost-com-au.mail.protection.outlook.com",
    "bunnings.com.au: MX 10 bunnings-com-au.mail.protection.outlook.com",
    "nab.com.au: MX 10 nabcts.mail.protection.outlook.com"
   ]
  }
 ],
 "verified": true,
 "confidence": 1.0,
 "evidence": [
  {
   "source": "NS woolworths.com.au via Cloudflare and Google DoH",
   "url": "https://cloudflare-dns.com/dns-query?name=woolworths.com.au&type=NS",
   "fetched_at": "2026-12-21T16:48:15Z",
   "detail": "Akamai Edge DNS (NS a1-30.akam.net)"
  }
 ],
 "limitations": [
  "Only dependencies visible in public DNS are shown; embedded scripts, APIs, private links and suppliers without a DNS footprint are not.",
  "A shared provider is a shared dependency, not evidence of a shared incident or attack.",
  "A domain-verification token shows the domain was proved to that service at some time, not current use."
 ]
}
```

**Live self-test, 2026-12-21** (`python -m providers.kit.selftest infra-footprint --url …`):

```
PASS woolworths-akamai-google-proofpoint    578 ms  
PASS auspost-route53-m365            421 ms  
PASS bunnings-azure-cloudflare       380 ms  
PASS nab-email-address               487 ms  
PASS yotpo-aws                       373 ms  
PASS homeaffairs-own-mail            569 ms  
PASS no-such-domain                 1578 ms  
PASS ip-is-refused                   152 ms  
PASS shared-m365-three-of-four       193 ms  
PASS shared-needs-two                147 ms  
10/10 passed, p50 421 ms, max 1578 ms (https://adversarialeval.vercel.app/p/infra-footprint)
```
