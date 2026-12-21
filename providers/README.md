# Provider kit

Source-backed Telegraph Miners that show their evidence. One kit, many Miners.

Every answer from every Miner carries:

| Field | Meaning |
|---|---|
| the intent's fields | at the top level, where the node's `intent_mapping` reads them |
| `verified` | true only when an authoritative source settled the answer |
| `evidence[]` | source, URL and fetch time: enough for anyone to repeat the check |
| `limitations[]` | what this answer does not cover |
| `confidence`, `label`, `reason` | for the node's signal mapping |

When a source cannot settle the question, the scored field is `null` and `verified` is false.
Nothing is guessed. The answer is still a 200, because the node scores an error status as 0 and
a wrong guess is worse than an abstention.

## Miners

| Slug | Intents | Sources | Truth cases |
|---|---|---|---|
| `cve-facts-nvd` | VULNERABILITY_TRIAGE_GENERAL registered (CVE_LOOKUP_CVSS served at /cvss, not registered) | NVD (via the CIRCL mirror first), CISA KEV, FIRST EPSS | [22](cases/cve-facts-nvd.jsonl), all pass live |
| `dns-tls-facts` | DNS_RECORD_LOOKUP_GENERAL, EMAIL_SECURITY_GENERAL, SSL_VERIFICATION_CERT | Cloudflare and Google DoH (must agree), live TLS handshake with a two-sided canary | [23](cases/dns-tls-facts.jsonl), all pass live |
| `ci-check-verifier` | CODE_PATCH_VERIFY_GENERAL | GitHub REST API: check runs (latest run of each check), commit statuses, pulls, Actions runs; GitLab REST API v4: pipelines, merge requests, commits (gitlab.com and five public GitLab servers) | [16](cases/ci-check-verifier.jsonl), all pass live |
| `sanctions-list-screen` | SANCTIONS_SCREENING_MATCH_GENERAL | OFAC SDN and Consolidated (non-SDN) exports, UN Security Council Consolidated List, Canada's Consolidated Autonomous Sanctions List, UK Sanctions List (FCDO), re-read hourly | [23](cases/sanctions-list-screen.jsonl), all pass |
| `company-register-check` | CORPORATE_REGISTRY_LOOKUP_GENERAL | Brønnøysund (Norway), INSEE Sirene via recherche-entreprises (France), GLEIF LEI index (everywhere else) | [17](cases/company-register-check.jsonl), all pass live |

They are served at `https://adversarialeval.vercel.app/p/<slug>/<endpoint>`. `GET /p` lists them
all.

## Layout

```
providers/
  kit/        standard library only: runs on Vercel, a VM or a laptop with no install
    answer.py    the envelope above
    params.py    tolerant parameter reading (nested JSON, other names, free text)
    http.py      GET with timeouts, retries, size cap and a TTL cache; injectable for tests
    schema.py    checks an answer against the node's published intent schema
    service.py   Service / Endpoint; handle() never raises and never leaks internals
    selftest.py  the registration gate
    yamlgen.py   the registration YAML, generated from the Service itself
  services/   one module per Miner, plus REGISTRY
  schemas/    snapshots of GET /engine/v1/intents/<INTENT>
  cases/      truth cases per Miner, each with its public source
```

One Vercel function, [`site/api/providers.py`](../site/api/providers.py), serves every Miner, so
adding a Miner adds no function. `python -m providers.serve` serves the same routes from one
process, for a VM or container. See [docs/HOSTING_MINERS.md](../docs/HOSTING_MINERS.md). `tools/sync_site_api.py` copies the package into the site, and
CI fails if that copy is stale.

## Adding a Miner

1. **Read the contract.** Snapshot the intent's live schema:
   `python tools/fetch_intent_schemas.py <INTENT>`. Build what `request.params` and
   `response.fields` say, not what the intent's name suggests.
2. **Write the service.** Add `services/<name>.py` with a `SERVICE` and register it in
   `services/__init__.py`. Use the kit for parameters, fetching and the envelope.
3. **Write the truth cases.** Add `cases/<slug>.jsonl`. Each case comes from a public source, and
   the set covers the edge cases: unknown inputs, rejected records, a source that disagrees with
   itself, and free-text phrasing.
4. **Write offline tests.** Add them to `tests/test_providers.py`, using saved fixtures and no
   network.
5. **Generate.** Run:
   - `python tools/sync_site_api.py`
   - `python -m providers.kit.yamlgen <slug> --out miner/<slug>.yaml`
6. **Gate.** Run `python -m providers.kit.selftest <slug>` in process, then with
   `--url https://adversarialeval.vercel.app/p/<slug>` after the deploy. Do not register below
   100% on our own cases. Registering without this step is how 6350 failed its first validation.
7. **Register.** Paste the YAML into anjoman.ai/dashboard/earn to check it, then register it pinned
   to a commit. The owner signs with their own wallet.
8. **Record.** Read the node's verdict from `GET /api/miners/{id}/validation` and paste it into
   `eval/reports/`.

## Rules the kit enforces

- An error status only when the request has nothing usable in it (400), the endpoint is unknown
  (404) or the body is too large (413). Source faults and bugs become honest unverified answers.
- Each source call has its own timeout, and retries share one overall deadline. The cache keeps
  repeat questions off rate-limited public sources.
- Where we already publish a truth source for an intent, the Miner uses the same rule, and a test
  proves it. Example: `cve-facts-nvd` and `truth-sources/cve-cvss` select the CVSS score in the same
  order.
