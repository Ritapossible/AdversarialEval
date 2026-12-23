# Proposed intents for Telegraph Cascade: infrastructure and disruption exposure

For review by the Telegraph team. Two intents are built and live today (`infra-footprint` Miner,
direct calls work), and a third is proposed in answer to the question "what does a supplier's
disruption mean for the organisation's operations, customers and revenue?". The examples below are
real answers from the live Miner, captured on 23 Dec 2026 and trimmed only where marked.

Schemas: [`providers/schemas/proposed/`](../../providers/schemas/proposed/). Builder notes:
[infra-footprint.md](infra-footprint.md).

## 1. INFRASTRUCTURE_FOOTPRINT (built, live)

**Description (node style).** Query names an organisation or its domain and asks which outside
providers it depends on (DNS hosting, email, CDN, hosting network, SaaS). Example: "Which outside
providers does woolworths.com.au depend on?" → INFRASTRUCTURE_FOOTPRINT. Not: "Is woolworths.com.au's
TLS certificate valid?" (one domain's DNS or TLS facts) → the DNS/TLS intents.

- Kind: judgment. Param: `domain` (string, required).
- Answer fields: `domain`; `provider_count` (number, scored); `providers` (list of
  `{provider, layer, record}`; layer is dns-hosting, email-inbound, email-sending, dmarc-reporting,
  web-edge, network or saas-verified).
- Every provider is shown with the public DNS record that proves it.

Example questions:
1. Which outside providers does woolworths.com.au depend on?
2. Who hosts email and DNS for nab.com.au?
3. What third parties can be seen in auspost.com.au's public DNS?

Live answer to question 1 (`POST /p/infra-footprint/footprint`, `{"domain":"woolworths.com.au"}`; list trimmed):

```json
{
 "answer": "woolworths.com.au visibly depends on 30 outside provider(s): DNS hosting: Akamai Edge DNS; inbound email: Google Workspace; email sending: Medallia, Salesforce, SAP SuccessFactors and more; DMARC reporting: Proofpoint; web edge/CDN: Akamai; hosting network: AS16625 AKAMAI-AS - Akamai Technologies, Inc., US; domain verified with 22 SaaS service(s).",
 "domain": "woolworths.com.au",
 "provider_count": 30,
 "providers": [
  {
   "provider": "Akamai Edge DNS",
   "layer": "dns-hosting",
   "record": "NS a1-30.akam.net"
  },
  {
   "provider": "Google Workspace",
   "layer": "email-inbound",
   "record": "MX 1 aspmx.l.google.com"
  },
  {
   "provider": "Medallia",
   "layer": "email-sending",
   "record": "SPF include:woolworthslimited-voc-email-spf1.cname.sc4.medallia.com"
  },
  {
   "provider": "Salesforce",
   "layer": "email-sending",
   "record": "SPF include:_spf.salesforce.com"
  },
  "... 28 more"
 ],
 "verified": true,
 "confidence": 1.0,
 "evidence": "[6 items: source, URL, fetch time]"
}
```

A domain that does not exist is answered with a count of 0 and says why, never a guess:

```json
{
 "answer": "no-such-org-zz9.com.au has no NS, MX, TXT or web records: it does not appear to exist in DNS.",
 "domain": "no-such-org-zz9.com.au",
 "provider_count": 0,
 "providers": [],
 "verified": true,
 "confidence": 1.0,
 "evidence": "[0 items: source, URL, fetch time]"
}
```

## 2. INFRASTRUCTURE_SHARED_PROVIDERS (built, live)

**Description (node style).** Query names 2 to 6 organisations or domains and asks which providers
they share. Example: "Which providers do bunnings.com.au, woolworths.com.au and coles.com.au share?"
→ INFRASTRUCTURE_SHARED_PROVIDERS. Not: one organisation's providers → INFRASTRUCTURE_FOOTPRINT.

- Kind: judgment. Param: `domains` (list of 2 to 6, required).
- Answer fields: `domains`; `shared_count` (number, scored); `shared` (list of
  `{provider, layer, domains, records}`).
- A shared provider is reported as a shared dependency, never as the cause of an incident.

Example questions:
1. Which providers do bunnings.com.au, woolworths.com.au and coles.com.au share?
2. Do nab.com.au and auspost.com.au use any of the same email providers?
3. If Akamai has an outage, which of these retailers are on it together?

Live answer to question 1 (`POST /p/infra-footprint/shared`; list trimmed):

```json
{
 "answer": "14 provider(s) are shared by at least two of bunnings.com.au, woolworths.com.au, coles.com.au: Akamai Edge DNS (DNS hosting, 2 of 3); Salesforce (email sending, 2 of 3). A shared provider is a shared dependency, not evidence of a shared incident.",
 "domains": [
  "bunnings.com.au",
  "woolworths.com.au",
  "coles.com.au"
 ],
 "shared_count": 14,
 "shared": [
  {
   "provider": "Akamai Edge DNS",
   "layer": "dns-hosting",
   "domains": [
    "woolworths.com.au",
    "coles.com.au"
   ],
   "records": [
    "woolworths.com.au: NS a1-30.akam.net",
    "coles.com.au: NS a1-82.akam.net"
   ]
  },
  {
   "provider": "Salesforce",
   "layer": "email-sending",
   "domains": [
    "bunnings.com.au",
    "woolworths.com.au"
   ],
   "records": [
    "bunnings.com.au: SPF include:_spf.salesforce.com",
    "woolworths.com.au: SPF include:_spf.salesforce.com"
   ]
  },
  "... 12 more"
 ],
 "verified": true,
 "confidence": 1.0,
 "evidence": "[18 items: source, URL, fetch time]"
}
```

## 3. DISRUPTION_EXPOSURE (proposed, not built yet)

The question from the review: if an organisation's supplier or service provider has a disruption,
what does that mean for its operations, customers and revenue? Our proposal answers it only with
facts that can be checked, in three parts:

1. **Operations: which business functions depend on that provider.** Derived from the layer the
   DNS evidence shows, with a fixed, published mapping. For example: DNS hosting → website, app
   and email all unreachable; inbound email → customer and supplier email bounces; email sending →
   receipts, password resets and marketing emails not delivered; web edge/CDN → online store slow
   or down; a verified SaaS → staff tools only.
2. **Customers: whether the impact is customer-facing,** and through which channel (website, app,
   email), from the same mapping, plus the provider's live status from its own public status page
   when it publishes one (for example "Salesforce: degraded performance since 08:10 UTC").
3. **Revenue: public scale figures, not a loss estimate.** Where the organisation discloses it,
   the figures that size the exposure, read from its filings: total revenue, and the online or
   digital sales share if reported (SEC XBRL company facts for US filers; annual report figures for
   ASX companies with a link to the page). The answer never invents a dollar loss: if nothing is
   disclosed, it says so.

**Description (node style).** Query names an organisation and one of its providers (or a provider
outage) and asks what the disruption means for the organisation. Example: "If Akamai goes down,
what happens to woolworths.com.au?" → DISRUPTION_EXPOSURE. Not: "Which providers does
woolworths.com.au use?" → INFRASTRUCTURE_FOOTPRINT.

- Kind: judgment. Params: `domain` (required), `provider` (required).
- Answer fields (draft): `depends` (bool, scored: does the organisation depend on that provider in
  public DNS); `functions` (list of business functions affected); `customer_facing` (bool);
  `provider_status` (the provider's current public status, or null); `scale` (disclosed revenue
  figures with source links, or null); `answer` (one sentence).

Example questions:
1. If Akamai goes down, what happens to woolworths.com.au?
2. Salesforce has an outage: which of Coles' customer-facing services are affected?
3. Google Workspace is degraded: does that affect nab.com.au's customer email?

We will build it only after your feedback on the shape, so it fits a single node intent and the
evaluator can score it.
