# Submission form: Miners track, paste sheet (31 Dec 2026)

One entry per Miner. Fields marked SAME are identical for every Miner.

## SAME for every Miner

**Demo (optional)**
```
https://adversarialeval.vercel.app/videos#part2-demo
```

**Consumption claims (optional)**: leave empty. We claim no independent consumption; the one routed ask to our own Miner is disclosed in the MCP report and not claimed.

**MCP usage evidence**
```
Official Telegraph MCP (@telegraphprotocol/telegraph-protocol-mcp 2.4.5) in Claude Code 2.1.358, set up as Telegraph's MCP guide describes, Telegraph testnet node devnode.telegraphprotocol.com, paid from the Anjoman balance with a $0.05 per-ask limit and a $5 daily limit. Mission-related ask: VULNERABILITY_TRIAGE_GENERAL, NVD CVSS 3.1 score and CISA KEV status of CVE-2024-3094, answered by Miner 4470 (10.0, not in KEV, correct against NVD and CISA), $0.01, receipt 0x1821910c22a775743c937b3714a7770976c3b70663487b50c63576ba28bf0fe0. A second ask (sanctions) was routed by the node to our own Miner 6677; disclosed, not claimed. Redacted record and full tool transcript: https://github.com/Ritapossible/AdversarialEval/blob/main/eval/reports/2026-12-31-telegraph-mcp-claude-code.md . Earlier MCP runs (11 paid asks, $0.09): https://github.com/Ritapossible/AdversarialEval/blob/main/eval/reports/2026-12-22-telegraph-mcp-evidence.md
```

**Links to updates, demos, tutorials or evidence (optional)**
```
https://adversarialeval.vercel.app/miners
https://adversarialeval.vercel.app/videos#part2-demo
https://github.com/Ritapossible/AdversarialEval#part-2
https://github.com/telegraphprotocol/bounties/issues/195
https://github.com/telegraphprotocol/bounties/issues/202
```


---

## cve-facts-nvd · Registration 6493

**Project name**
```
CVE Facts (NVD, CISA KEV, EPSS) by AdversarialEval
```

**GitHub repository**
```
https://github.com/Ritapossible/AdversarialEval/tree/main/miners/cve-facts-nvd
```

**Working links and reviewer access**
```
https://adversarialeval.vercel.app/p/cve-facts-nvd/triage
https://github.com/Ritapossible/AdversarialEval/blob/main/miner/cve-facts-nvd.yaml
https://devnode.telegraphprotocol.com/api/miners/6493
```

**Missions** (tick): Consumer Platform, Web3 Native and DeFi, Business & Commerce

**Contribution inventory**
```
Miner 6493 (cve-facts-nvd), active on the Telegraph testnet node. Miner-Intent pairs: VULNERABILITY_TRIAGE_GENERAL approved 2/3. Node rank: rank 14 of 39 (epoch 320). Quality: 22/22 truth cases passed against the live endpoint on 31 Dec 2026. Availability: Vercel serverless, re-tested on a schedule (miner-health workflow), median latency 521 ms. Serving: free direct, $0.01 per answer through Telegraph; sources and their terms listed in NOTICE.md.
```

**How to run it**
```
Prerequisites: none (a public HTTPS endpoint). Network: Telegraph testnet (Sepolia); the endpoint itself is free.
Sample request:
curl -s -X POST https://adversarialeval.vercel.app/p/cve-facts-nvd/triage -H 'content-type: application/json' -d '{"cve_id": "CVE-2024-3094"}'
Expected result (31 Dec 2026): "CVE-2024-3094 has a CVSS 3.1 base score of 10.0 (CRITICAL), scored by NVD." plus the intent's fields, verified, evidence (source URL, fetch time) and limitations.
Through Telegraph: intent VULNERABILITY_TRIAGE_GENERAL, $0.01 per answer.
Limitations: testnet only; answers reflect the sources at fetch time; when a source can't settle the question the scored field is null and verified is false. More: https://github.com/Ritapossible/AdversarialEval/tree/main/miners/cve-facts-nvd
```

**Reproduction and test evidence**
```
git clone https://github.com/Ritapossible/AdversarialEval && cd AdversarialEval && pip install -r requirements-ci.txt
python -m providers.kit.selftest cve-facts-nvd --url https://adversarialeval.vercel.app/p/cve-facts-nvd
Result on 31 Dec 2026: 22/22, p50 521 ms. Truth cases (real inputs, failure cases included): https://github.com/Ritapossible/AdversarialEval/blob/main/providers/cases/cve-facts-nvd.jsonl . Node validation: VULNERABILITY_TRIAGE_GENERAL approved 2/3. Real answers saved from the live endpoints, error cases included: https://github.com/Ritapossible/AdversarialEval/tree/main/site/videos/part2-live . Costs: $0.01 per answer through Telegraph. Limits: testnet only.
```

**Short public summary**
```
Triage facts for a CVE: NVD's own CVSS 3.1 score (never a vendor's or a v2/v4 score passed off as NVD's), whether CISA lists it as exploited, EPSS, and a stated priority rule. Try it: https://github.com/Ritapossible/AdversarialEval/tree/main/miners/cve-facts-nvd
```


---

## dns-tls-facts · Registration 6494

**Project name**
```
DNS and TLS Facts (two resolvers, live handshake) by AdversarialEval
```

**GitHub repository**
```
https://github.com/Ritapossible/AdversarialEval/tree/main/miners/dns-tls-facts
```

**Working links and reviewer access**
```
https://adversarialeval.vercel.app/p/dns-tls-facts/dns
https://adversarialeval.vercel.app/p/dns-tls-facts/email
https://adversarialeval.vercel.app/p/dns-tls-facts/tls
https://github.com/Ritapossible/AdversarialEval/blob/main/miner/dns-tls-facts.yaml
https://devnode.telegraphprotocol.com/api/miners/6494
```

**Missions** (tick): Consumer Platform, Business & Commerce

**Contribution inventory**
```
Miner 6494 (dns-tls-facts), active on the Telegraph testnet node. Miner-Intent pairs: DNS_RECORD_LOOKUP_GENERAL approved 4/4; SSL_VERIFICATION_CERT approved 3/3; EMAIL_SECURITY_GENERAL approved 2/3. Node rank: DNS rank 7 of 32, email rank 8 of 35 (epoch 320); SSL rank 11 of 41 (epoch 319). Quality: 23/23 truth cases passed against the live endpoint on 31 Dec 2026. Availability: Vercel serverless, re-tested on a schedule (miner-health workflow), median latency 189 ms. Serving: free direct, $0.01 per answer through Telegraph; sources and their terms listed in NOTICE.md.
```

**How to run it**
```
Prerequisites: none (a public HTTPS endpoint). Network: Telegraph testnet (Sepolia); the endpoint itself is free.
Sample request:
curl -s -X POST https://adversarialeval.vercel.app/p/dns-tls-facts/dns -H 'content-type: application/json' -d '{"name": "example.com", "record_type": "A"}'
Expected result (31 Dec 2026): "A lookup for example.com: NOERROR, 2 record(s); 2 of 2 resolvers agree." plus the intent's fields, verified, evidence (source URL, fetch time) and limitations.
Through Telegraph: intent DNS_RECORD_LOOKUP_GENERAL, EMAIL_SECURITY_GENERAL, SSL_VERIFICATION_CERT, $0.01 per answer.
Limitations: testnet only; answers reflect the sources at fetch time; when a source can't settle the question the scored field is null and verified is false. More: https://github.com/Ritapossible/AdversarialEval/tree/main/miners/dns-tls-facts
```

**Reproduction and test evidence**
```
git clone https://github.com/Ritapossible/AdversarialEval && cd AdversarialEval && pip install -r requirements-ci.txt
python -m providers.kit.selftest dns-tls-facts --url https://adversarialeval.vercel.app/p/dns-tls-facts
Result on 31 Dec 2026: 23/23, p50 189 ms. Truth cases (real inputs, failure cases included): https://github.com/Ritapossible/AdversarialEval/blob/main/providers/cases/dns-tls-facts.jsonl . Node validation: DNS_RECORD_LOOKUP_GENERAL approved 4/4; SSL_VERIFICATION_CERT approved 3/3; EMAIL_SECURITY_GENERAL approved 2/3. Real answers saved from the live endpoints, error cases included: https://github.com/Ritapossible/AdversarialEval/tree/main/site/videos/part2-live . Costs: $0.01 per answer through Telegraph. Limits: testnet only.
```

**Short public summary**
```
DNS records checked on two independent resolvers, a live TLS certificate check with revocation, and SPF/DMARC email security, each answer saying whether the sources agree. Try it: https://github.com/Ritapossible/AdversarialEval/tree/main/miners/dns-tls-facts
```


---

## ci-check-verifier · Registration 6499

**Project name**
```
CI Check Verifier (GitHub checks, GitLab pipelines) by AdversarialEval
```

**GitHub repository**
```
https://github.com/Ritapossible/AdversarialEval/tree/main/miners/ci-check-verifier
```

**Working links and reviewer access**
```
https://adversarialeval.vercel.app/p/ci-check-verifier/patch
https://github.com/Ritapossible/AdversarialEval/blob/main/miner/ci-check-verifier.yaml
https://devnode.telegraphprotocol.com/api/miners/6499
```

**Missions** (tick): Web3 Native and DeFi, Business & Commerce

**Contribution inventory**
```
Miner 6499 (ci-check-verifier), active on the Telegraph testnet node. Miner-Intent pairs: CODE_PATCH_VERIFY_GENERAL approved 3/5. Node rank: rank 6 of 21 (epoch 320); 2 of 19 in epoch 319. Quality: 18/18 truth cases passed against the live endpoint on 31 Dec 2026. Availability: Vercel serverless, re-tested on a schedule (miner-health workflow), median latency 699 ms. Serving: free direct, $0.01 per answer through Telegraph; sources and their terms listed in NOTICE.md.
```

**How to run it**
```
Prerequisites: none (a public HTTPS endpoint). Network: Telegraph testnet (Sepolia); the endpoint itself is free.
Sample request:
curl -s -X POST https://adversarialeval.vercel.app/p/ci-check-verifier/patch -H 'content-type: application/json' -d '{"patch": "https://github.com/Ritapossible/AdversarialEval/commit/ce117c05dd4c68ae29213b5f4cf41fd847568566"}'
Expected result (31 Dec 2026): "Ritapossible/AdversarialEval ce117c05dd4c: CI success." plus the intent's fields, verified, evidence (source URL, fetch time) and limitations.
Through Telegraph: intent CODE_PATCH_VERIFY_GENERAL, $0.01 per answer.
Limitations: testnet only; answers reflect the sources at fetch time; when a source can't settle the question the scored field is null and verified is false. More: https://github.com/Ritapossible/AdversarialEval/tree/main/miners/ci-check-verifier
```

**Reproduction and test evidence**
```
git clone https://github.com/Ritapossible/AdversarialEval && cd AdversarialEval && pip install -r requirements-ci.txt
python -m providers.kit.selftest ci-check-verifier --url https://adversarialeval.vercel.app/p/ci-check-verifier
Result on 31 Dec 2026: 18/18, p50 699 ms. Truth cases (real inputs, failure cases included): https://github.com/Ritapossible/AdversarialEval/blob/main/providers/cases/ci-check-verifier.jsonl . Node validation: CODE_PATCH_VERIFY_GENERAL approved 3/5. Real answers saved from the live endpoints, error cases included: https://github.com/Ritapossible/AdversarialEval/tree/main/site/videos/part2-live . Costs: $0.01 per answer through Telegraph. Limits: testnet only.
```

**Short public summary**
```
Answers whether a commit's CI really passed, from the GitHub check runs, commit statuses and Actions runs or the GitLab pipeline, and says so when there is no CI at all. Try it: https://github.com/Ritapossible/AdversarialEval/tree/main/miners/ci-check-verifier
```


---

## sanctions-list-screen · Registration 6677

**Project name**
```
Sanctions List Screen (OFAC, UN, UK, EU, Canada) by AdversarialEval
```

**GitHub repository**
```
https://github.com/Ritapossible/AdversarialEval/tree/main/miners/sanctions-list-screen
```

**Working links and reviewer access**
```
https://adversarialeval.vercel.app/p/sanctions-list-screen/screen
https://github.com/Ritapossible/AdversarialEval/blob/main/miner/sanctions-list-screen.yaml
https://devnode.telegraphprotocol.com/api/miners/6677
```

**Missions** (tick): Exchange, Stablecoin, Legal, Business & Commerce

**Contribution inventory**
```
Miner 6677 (sanctions-list-screen), active on the Telegraph testnet node. Miner-Intent pairs: SANCTIONS_SCREENING_MATCH_GENERAL approved 5/5. Node rank: rank 2 of 47 (epoch 320, top score 0.64 tied); rank 1 in epochs 287 and 308-309. Quality: 26/26 truth cases passed against the live endpoint on 31 Dec 2026. Availability: Vercel serverless, re-tested on a schedule (miner-health workflow), median latency 158 ms. Serving: free direct, $0.01 per answer through Telegraph; sources and their terms listed in NOTICE.md.
```

**How to run it**
```
Prerequisites: none (a public HTTPS endpoint). Network: Telegraph testnet (Sepolia); the endpoint itself is free.
Sample request:
curl -s -X POST https://adversarialeval.vercel.app/p/sanctions-list-screen/screen -H 'content-type: application/json' -d '{"name": "Rosneft"}'
Expected result (31 Dec 2026): "Listed: "Rosneft" matches OPEN JOINT-STOCK COMPANY ROSNEFT OIL COMPANY (OFAC SDN; entity; UKRAINE-EO13662, RUSSIA-EO14024; id 17022; via alias) and 3 more listed entries." plus the intent's fields, verified, evidence (source URL, fetch time) and limitations.
Through Telegraph: intent SANCTIONS_SCREENING_MATCH_GENERAL, $0.01 per answer.
Limitations: testnet only; answers reflect the sources at fetch time; when a source can't settle the question the scored field is null and verified is false. More: https://github.com/Ritapossible/AdversarialEval/tree/main/miners/sanctions-list-screen
```

**Reproduction and test evidence**
```
git clone https://github.com/Ritapossible/AdversarialEval && cd AdversarialEval && pip install -r requirements-ci.txt
python -m providers.kit.selftest sanctions-list-screen --url https://adversarialeval.vercel.app/p/sanctions-list-screen
Result on 31 Dec 2026: 26/26, p50 158 ms. Truth cases (real inputs, failure cases included): https://github.com/Ritapossible/AdversarialEval/blob/main/providers/cases/sanctions-list-screen.jsonl . Node validation: SANCTIONS_SCREENING_MATCH_GENERAL approved 5/5. Real answers saved from the live endpoints, error cases included: https://github.com/Ritapossible/AdversarialEval/tree/main/site/videos/part2-live . Costs: $0.01 per answer through Telegraph. Limits: testnet only.
```

**Short public summary**
```
Screens a person, company, vessel or wallet against six official sanctions lists read from their publishers, with aliases and transliteration, and separates matches from possible matches. Try it: https://github.com/Ritapossible/AdversarialEval/tree/main/miners/sanctions-list-screen
```


---

## company-register-check · Registration 6678

**Project name**
```
Company Register Check (Brønnøysund, Sirene, GLEIF) by AdversarialEval
```

**GitHub repository**
```
https://github.com/Ritapossible/AdversarialEval/tree/main/miners/company-register-check
```

**Working links and reviewer access**
```
https://adversarialeval.vercel.app/p/company-register-check/company
https://github.com/Ritapossible/AdversarialEval/blob/main/miner/company-register-check.yaml
https://devnode.telegraphprotocol.com/api/miners/6678
```

**Missions** (tick): Legal, Business & Commerce, Consumer Platform

**Contribution inventory**
```
Miner 6678 (company-register-check), active on the Telegraph testnet node. Miner-Intent pairs: CORPORATE_REGISTRY_LOOKUP_GENERAL approved 3/3. Node rank: rank 2 of 41 (epoch 320). Quality: 17/17 truth cases passed against the live endpoint on 31 Dec 2026. Availability: Vercel serverless, re-tested on a schedule (miner-health workflow), median latency 761 ms. Serving: free direct, $0.01 per answer through Telegraph; sources and their terms listed in NOTICE.md.
```

**How to run it**
```
Prerequisites: none (a public HTTPS endpoint). Network: Telegraph testnet (Sepolia); the endpoint itself is free.
Sample request:
curl -s -X POST https://adversarialeval.vercel.app/p/company-register-check/company -H 'content-type: application/json' -d '{"company": "Equinor ASA", "jurisdiction": "NO"}'
Expected result (31 Dec 2026): "EQUINOR ASA (923609016, NO) is active in Brønnøysund Register Centre: registered; matched by exact legal name." plus the intent's fields, verified, evidence (source URL, fetch time) and limitations.
Through Telegraph: intent CORPORATE_REGISTRY_LOOKUP_GENERAL, $0.01 per answer.
Limitations: testnet only; answers reflect the sources at fetch time; when a source can't settle the question the scored field is null and verified is false. More: https://github.com/Ritapossible/AdversarialEval/tree/main/miners/company-register-check
```

**Reproduction and test evidence**
```
git clone https://github.com/Ritapossible/AdversarialEval && cd AdversarialEval && pip install -r requirements-ci.txt
python -m providers.kit.selftest company-register-check --url https://adversarialeval.vercel.app/p/company-register-check
Result on 31 Dec 2026: 17/17, p50 761 ms. Truth cases (real inputs, failure cases included): https://github.com/Ritapossible/AdversarialEval/blob/main/providers/cases/company-register-check.jsonl . Node validation: CORPORATE_REGISTRY_LOOKUP_GENERAL approved 3/3. Real answers saved from the live endpoints, error cases included: https://github.com/Ritapossible/AdversarialEval/tree/main/site/videos/part2-live . Costs: $0.01 per answer through Telegraph. Limits: testnet only.
```

**Short public summary**
```
Is this company registered, active and where: from the official Norwegian and French registers and GLEIF, flagging when a company is registered somewhere other than where it was asked. Try it: https://github.com/Ritapossible/AdversarialEval/tree/main/miners/company-register-check
```


---

## sec-cyber-filings · Registration 6758

**Project name**
```
Regulatory Filings with Cyber-Incident Disclosures (SEC EDGAR, Federal Register) by AdversarialEval
```

**GitHub repository**
```
https://github.com/Ritapossible/AdversarialEval/tree/main/miners/sec-cyber-filings
```

**Working links and reviewer access**
```
https://adversarialeval.vercel.app/p/sec-cyber-filings/filings
https://github.com/Ritapossible/AdversarialEval/blob/main/miner/sec-cyber-filings.yaml
https://devnode.telegraphprotocol.com/api/miners/6758
```

**Missions** (tick): Institutional Markets, Asset Management, Consumer Platform

**Contribution inventory**
```
Miner 6758 (sec-cyber-filings), active on the Telegraph testnet node. Miner-Intent pairs: REGULATORY_FILING_MONITOR_GENERAL approved 3/3. Node rank: not scored in epoch 320; rank 28 of 35 in epoch 319. Quality: 8/8 truth cases passed against the live endpoint on 31 Dec 2026. Availability: Vercel serverless, re-tested on a schedule (miner-health workflow), median latency 171 ms. Serving: free direct, $0.01 per answer through Telegraph; sources and their terms listed in NOTICE.md.
```

**How to run it**
```
Prerequisites: none (a public HTTPS endpoint). Network: Telegraph testnet (Sepolia); the endpoint itself is free.
Sample request:
curl -s -X POST https://adversarialeval.vercel.app/p/sec-cyber-filings/filings -H 'content-type: application/json' -d '{"entity": "UnitedHealth Group", "period": "2024"}'
Expected result (31 Dec 2026): "UNITEDHEALTH GROUP INC (UNH), CIK 731766 made 188 filing(s) with the SEC in calendar 2024 (2024-01-01 to 2024-12-31): 4 138, 8-K 17, 144 6, 424B5 4, 10-Q 3, 8-K/A 3, SC 13G/A 3, UPLOAD 3, 3 2, CORRESP 2, FWP 2, 10-K 1, 11-K 1, DEF 14A 1, DEFA14A 1, PX14A6G 1; 42 excluding insider ownership forms 3/4/5 and 144. Newest company filings: 8-K: Current report (other events; financial statements and exhibits), filed 2024-12-04; 8-K: Current report (Regulation FD disclosure; financial statements and exhibits), filed 2024-12-03; 8-K: Current report (Regulation FD disclosure; financial statements and exhibits), filed 2024-11-26." plus the intent's fields, verified, evidence (source URL, fetch time) and limitations.
Through Telegraph: intent REGULATORY_FILING_MONITOR_GENERAL, $0.01 per answer.
Limitations: testnet only; answers reflect the sources at fetch time; when a source can't settle the question the scored field is null and verified is false. More: https://github.com/Ritapossible/AdversarialEval/tree/main/miners/sec-cyber-filings
```

**Reproduction and test evidence**
```
git clone https://github.com/Ritapossible/AdversarialEval && cd AdversarialEval && pip install -r requirements-ci.txt
python -m providers.kit.selftest sec-cyber-filings --url https://adversarialeval.vercel.app/p/sec-cyber-filings
Result on 31 Dec 2026: 8/8, p50 171 ms. Truth cases (real inputs, failure cases included): https://github.com/Ritapossible/AdversarialEval/blob/main/providers/cases/sec-cyber-filings.jsonl . Node validation: REGULATORY_FILING_MONITOR_GENERAL approved 3/3. Real answers saved from the live endpoints, error cases included: https://github.com/Ritapossible/AdversarialEval/tree/main/site/videos/part2-live . Costs: $0.01 per answer through Telegraph. Limits: testnet only.
```

**Short public summary**
```
A US company's SEC filings in a period, with cyber-incident disclosures (8-K Item 1.05) called out, straight from EDGAR. Try it: https://github.com/Ritapossible/AdversarialEval/tree/main/miners/sec-cyber-filings
```


---

## asx-share-price · Registration 7043

**Project name**
```
ASX Share Price (exchange quote, Yahoo cross-check) by AdversarialEval
```

**GitHub repository**
```
https://github.com/Ritapossible/AdversarialEval/tree/main/miners/asx-share-price
```

**Working links and reviewer access**
```
https://adversarialeval.vercel.app/p/asx-share-price/price
https://github.com/Ritapossible/AdversarialEval/blob/main/miner/asx-share-price.yaml
https://devnode.telegraphprotocol.com/api/miners/7043
```

**Missions** (tick): Institutional Markets, Asset Management

**Contribution inventory**
```
Miner 7043 (asx-share-price), active on the Telegraph testnet node. Miner-Intent pairs: STOCK_PRICE_ASX_EQUITY approved 5/5. Node rank: rank 3 of 14, score 1.0 (epoch 320). Quality: 3/3 truth cases passed against the live endpoint on 31 Dec 2026. Availability: Vercel serverless, re-tested on a schedule (miner-health workflow), median latency 469 ms. Serving: free direct, $0.01 per answer through Telegraph; sources and their terms listed in NOTICE.md.
```

**How to run it**
```
Prerequisites: none (a public HTTPS endpoint). Network: Telegraph testnet (Sepolia); the endpoint itself is free.
Sample request:
curl -s -X POST https://adversarialeval.vercel.app/p/asx-share-price/price -H 'content-type: application/json' -d '{"ticker": "CBA"}'
Expected result (31 Dec 2026): "The last traded price of COMMONWEALTH BANK OF AUSTRALIA. (CBA) on the ASX is 160.59 Australian dollars." plus the intent's fields, verified, evidence (source URL, fetch time) and limitations.
Through Telegraph: intent STOCK_PRICE_ASX_EQUITY, $0.01 per answer.
Limitations: testnet only; answers reflect the sources at fetch time; when a source can't settle the question the scored field is null and verified is false. More: https://github.com/Ritapossible/AdversarialEval/tree/main/miners/asx-share-price
```

**Reproduction and test evidence**
```
git clone https://github.com/Ritapossible/AdversarialEval && cd AdversarialEval && pip install -r requirements-ci.txt
python -m providers.kit.selftest asx-share-price --url https://adversarialeval.vercel.app/p/asx-share-price
Result on 31 Dec 2026: 3/3, p50 469 ms. Truth cases (real inputs, failure cases included): https://github.com/Ritapossible/AdversarialEval/blob/main/providers/cases/asx-share-price.jsonl . Node validation: STOCK_PRICE_ASX_EQUITY approved 5/5. Real answers saved from the live endpoints, error cases included: https://github.com/Ritapossible/AdversarialEval/tree/main/site/videos/part2-live . Costs: $0.01 per answer through Telegraph. Limits: testnet only.
```

**Short public summary**
```
The last price of an ASX share from the exchange's own quote, cross-checked with Yahoo. STOCK_PRICE_ASX_EQUITY is a new intent we proposed and the owner registered. Try it: https://github.com/Ritapossible/AdversarialEval/tree/main/miners/asx-share-price
```


---

## asx-announcements · Registration 7054

**Project name**
```
ASX Company Announcements (continuous disclosure, from the ASX's own list) by AdversarialEval
```

**GitHub repository**
```
https://github.com/Ritapossible/AdversarialEval/tree/main/miners/asx-announcements
```

**Working links and reviewer access**
```
https://adversarialeval.vercel.app/p/asx-announcements/announcements
https://github.com/Ritapossible/AdversarialEval/blob/main/miner/asx-announcements.yaml
https://devnode.telegraphprotocol.com/api/miners/7054
```

**Missions** (tick): Institutional Markets, Asset Management, Consumer Platform

**Contribution inventory**
```
Miner 7054 (asx-announcements), active on the Telegraph testnet node. Miner-Intent pairs: REGULATORY_FILING_MONITOR_GENERAL: routed by the node without graded questions (inconclusive). Node rank: not scored in epoch 320; rank 29 of 35 in epoch 319. Quality: 2/2 truth cases passed against the live endpoint on 31 Dec 2026. Availability: Vercel serverless, re-tested on a schedule (miner-health workflow), median latency 2152 ms. Serving: free direct, $0.01 per answer through Telegraph; sources and their terms listed in NOTICE.md.
```

**How to run it**
```
Prerequisites: none (a public HTTPS endpoint). Network: Telegraph testnet (Sepolia); the endpoint itself is free.
Sample request:
curl -s -X POST https://adversarialeval.vercel.app/p/asx-announcements/announcements -H 'content-type: application/json' -d '{"entity": "Qantas", "period": "last 30 days"}'
Expected result (31 Dec 2026): "QANTAS AIRWAYS LIMITED (ASX:QAN) made 1 announcement(s) to the ASX in the last 30 days (2026-12-01 to 2026-12-31), 0 of them marked price-sensitive. The latest: Court Approval of Qantas Flight Credits Settlement (2026-12-07)." plus the intent's fields, verified, evidence (source URL, fetch time) and limitations.
Through Telegraph: intent REGULATORY_FILING_MONITOR_GENERAL, $0.01 per answer.
Limitations: testnet only; answers reflect the sources at fetch time; when a source can't settle the question the scored field is null and verified is false. More: https://github.com/Ritapossible/AdversarialEval/tree/main/miners/asx-announcements
```

**Reproduction and test evidence**
```
git clone https://github.com/Ritapossible/AdversarialEval && cd AdversarialEval && pip install -r requirements-ci.txt
python -m providers.kit.selftest asx-announcements --url https://adversarialeval.vercel.app/p/asx-announcements
Result on 31 Dec 2026: 2/2, p50 2152 ms. Truth cases (real inputs, failure cases included): https://github.com/Ritapossible/AdversarialEval/blob/main/providers/cases/asx-announcements.jsonl . Node validation: REGULATORY_FILING_MONITOR_GENERAL: routed by the node without graded questions (inconclusive). Real answers saved from the live endpoints, error cases included: https://github.com/Ritapossible/AdversarialEval/tree/main/site/videos/part2-live . Costs: $0.01 per answer through Telegraph. Limits: testnet only.
```

**Short public summary**
```
What an ASX company announced to the market in a period, with price-sensitive notices flagged, from the ASX's own list. Try it: https://github.com/Ritapossible/AdversarialEval/tree/main/miners/asx-announcements
```


---

## asx-company-facts · Registration 7055

**Project name**
```
ASX Company Facts (market cap, volume, P/E, dividends, from the ASX) by AdversarialEval
```

**GitHub repository**
```
https://github.com/Ritapossible/AdversarialEval/tree/main/miners/asx-company-facts
```

**Working links and reviewer access**
```
https://adversarialeval.vercel.app/p/asx-company-facts/facts
https://github.com/Ritapossible/AdversarialEval/blob/main/miner/asx-company-facts.yaml
https://devnode.telegraphprotocol.com/api/miners/7055
```

**Missions** (tick): Institutional Markets, Asset Management

**Contribution inventory**
```
Miner 7055 (asx-company-facts), active on the Telegraph testnet node. Miner-Intent pairs: FINANCIAL_DATA_GENERAL: routed by the node without graded questions (inconclusive). Node rank: rank 12 of 21 (epoch 320); 2 of 16 in epoch 319. Quality: 1/1 truth cases passed against the live endpoint on 31 Dec 2026. Availability: Vercel serverless, re-tested on a schedule (miner-health workflow), median latency 1465 ms. Serving: free direct, $0.01 per answer through Telegraph; sources and their terms listed in NOTICE.md.
```

**How to run it**
```
Prerequisites: none (a public HTTPS endpoint). Network: Telegraph testnet (Sepolia); the endpoint itself is free.
Sample request:
curl -s -X POST https://adversarialeval.vercel.app/p/asx-company-facts/facts -H 'content-type: application/json' -d '{"asset": "BHP"}'
Expected result (31 Dec 2026): "BHP GROUP LIMITED (ASX:BHP): market cap 192.23 billion USD, traded 326.28 million USD today." plus the intent's fields, verified, evidence (source URL, fetch time) and limitations.
Through Telegraph: intent FINANCIAL_DATA_GENERAL, $0.01 per answer.
Limitations: testnet only; answers reflect the sources at fetch time; when a source can't settle the question the scored field is null and verified is false. More: https://github.com/Ritapossible/AdversarialEval/tree/main/miners/asx-company-facts
```

**Reproduction and test evidence**
```
git clone https://github.com/Ritapossible/AdversarialEval && cd AdversarialEval && pip install -r requirements-ci.txt
python -m providers.kit.selftest asx-company-facts --url https://adversarialeval.vercel.app/p/asx-company-facts
Result on 31 Dec 2026: 1/1, p50 1465 ms. Truth cases (real inputs, failure cases included): https://github.com/Ritapossible/AdversarialEval/blob/main/providers/cases/asx-company-facts.jsonl . Node validation: FINANCIAL_DATA_GENERAL: routed by the node without graded questions (inconclusive). Real answers saved from the live endpoints, error cases included: https://github.com/Ritapossible/AdversarialEval/tree/main/site/videos/part2-live . Costs: $0.01 per answer through Telegraph. Limits: testnet only.
```

**Short public summary**
```
Market cap, volume, P/E, EPS, dividends with franking and the 52-week range for an ASX company, from the ASX. Try it: https://github.com/Ritapossible/AdversarialEval/tree/main/miners/asx-company-facts
```


---

## cve-cvss-nvd · Registration 7128

**Project name**
```
CVE CVSS Score (NVD's own score, rule stated) by AdversarialEval
```

**GitHub repository**
```
https://github.com/Ritapossible/AdversarialEval/tree/main/miners/cve-cvss-nvd
```

**Working links and reviewer access**
```
https://adversarialeval.vercel.app/p/cve-cvss-nvd/cvss
https://github.com/Ritapossible/AdversarialEval/blob/main/miner/cve-cvss-nvd.yaml
https://devnode.telegraphprotocol.com/api/miners/7128
```

**Missions** (tick): Web3 Native and DeFi, Business & Commerce

**Contribution inventory**
```
Miner 7128 (cve-cvss-nvd), active on the Telegraph testnet node. Miner-Intent pairs: CVE_LOOKUP_CVSS approved 4/4. Node rank: not scored this round. Quality: 3/3 truth cases passed against the live endpoint on 31 Dec 2026. Availability: Vercel serverless, re-tested on a schedule (miner-health workflow), median latency 716 ms. Serving: free direct, $0.01 per answer through Telegraph; sources and their terms listed in NOTICE.md.
```

**How to run it**
```
Prerequisites: none (a public HTTPS endpoint). Network: Telegraph testnet (Sepolia); the endpoint itself is free.
Sample request:
curl -s -X POST https://adversarialeval.vercel.app/p/cve-cvss-nvd/cvss -H 'content-type: application/json' -d '{"cve_id": "CVE-2021-44228"}'
Expected result (31 Dec 2026): "CVE-2021-44228 has a CVSS 3.1 base score of 10.0 (CRITICAL), scored by NVD." plus the intent's fields, verified, evidence (source URL, fetch time) and limitations.
Through Telegraph: intent CVE_LOOKUP_CVSS, $0.01 per answer.
Limitations: testnet only; answers reflect the sources at fetch time; when a source can't settle the question the scored field is null and verified is false. More: https://github.com/Ritapossible/AdversarialEval/tree/main/miners/cve-cvss-nvd
```

**Reproduction and test evidence**
```
git clone https://github.com/Ritapossible/AdversarialEval && cd AdversarialEval && pip install -r requirements-ci.txt
python -m providers.kit.selftest cve-cvss-nvd --url https://adversarialeval.vercel.app/p/cve-cvss-nvd
Result on 31 Dec 2026: 3/3, p50 716 ms. Truth cases (real inputs, failure cases included): https://github.com/Ritapossible/AdversarialEval/blob/main/providers/cases/cve-cvss-nvd.jsonl . Node validation: CVE_LOOKUP_CVSS approved 4/4. Real answers saved from the live endpoints, error cases included: https://github.com/Ritapossible/AdversarialEval/tree/main/site/videos/part2-live . Costs: $0.01 per answer through Telegraph. Limits: testnet only.
```

**Short public summary**
```
NVD's own CVSS v3.1 base score for a CVE, with the rule stated: NVD's primary score first, never a v2 score. Try it: https://github.com/Ritapossible/AdversarialEval/tree/main/miners/cve-cvss-nvd
```


---

## crypto-spot-usd · Registration 7129

**Project name**
```
Crypto Spot USD (median of exchanges and aggregates) by AdversarialEval
```

**GitHub repository**
```
https://github.com/Ritapossible/AdversarialEval/tree/main/miners/crypto-spot-usd
```

**Working links and reviewer access**
```
https://adversarialeval.vercel.app/p/crypto-spot-usd/price
https://github.com/Ritapossible/AdversarialEval/blob/main/miner/crypto-spot-usd.yaml
https://devnode.telegraphprotocol.com/api/miners/7129
```

**Missions** (tick): Exchange, Web3 Native and DeFi

**Contribution inventory**
```
Miner 7129 (crypto-spot-usd), active on the Telegraph testnet node. Miner-Intent pairs: CRYPTO_PRICE_USD approved 3/3. Node rank: rank 21 of 41, score 0.97 (epoch 320). Quality: 2/2 truth cases passed against the live endpoint on 31 Dec 2026. Availability: Vercel serverless, re-tested on a schedule (miner-health workflow), median latency 571 ms. Serving: free direct, $0.01 per answer through Telegraph; sources and their terms listed in NOTICE.md.
```

**How to run it**
```
Prerequisites: none (a public HTTPS endpoint). Network: Telegraph testnet (Sepolia); the endpoint itself is free.
Sample request:
curl -s -X POST https://adversarialeval.vercel.app/p/crypto-spot-usd/price -H 'content-type: application/json' -d '{"symbol": "BTC"}'
Expected result (31 Dec 2026): "The current price of BTC is 49055.8 US dollars." plus the intent's fields, verified, evidence (source URL, fetch time) and limitations.
Through Telegraph: intent CRYPTO_PRICE_USD, $0.01 per answer.
Limitations: testnet only; answers reflect the sources at fetch time; when a source can't settle the question the scored field is null and verified is false. More: https://github.com/Ritapossible/AdversarialEval/tree/main/miners/crypto-spot-usd
```

**Reproduction and test evidence**
```
git clone https://github.com/Ritapossible/AdversarialEval && cd AdversarialEval && pip install -r requirements-ci.txt
python -m providers.kit.selftest crypto-spot-usd --url https://adversarialeval.vercel.app/p/crypto-spot-usd
Result on 31 Dec 2026: 2/2, p50 571 ms. Truth cases (real inputs, failure cases included): https://github.com/Ritapossible/AdversarialEval/blob/main/providers/cases/crypto-spot-usd.jsonl . Node validation: CRYPTO_PRICE_USD approved 3/3. Real answers saved from the live endpoints, error cases included: https://github.com/Ritapossible/AdversarialEval/tree/main/site/videos/part2-live . Costs: $0.01 per answer through Telegraph. Limits: testnet only.
```

**Short public summary**
```
The spot price of a coin in USD: the median of six exchanges and aggregators, leaving out outliers over 0.5%. Try it: https://github.com/Ritapossible/AdversarialEval/tree/main/miners/crypto-spot-usd
```


---

## fx-now-usd · Registration 7130

**Project name**
```
FX Now USD/EUR, USD/SEK, USD/CAD (live mid-market) by AdversarialEval
```

**GitHub repository**
```
https://github.com/Ritapossible/AdversarialEval/tree/main/miners/fx-now-usd
```

**Working links and reviewer access**
```
https://adversarialeval.vercel.app/p/fx-now-usd/eur
https://adversarialeval.vercel.app/p/fx-now-usd/sek
https://adversarialeval.vercel.app/p/fx-now-usd/cad
https://github.com/Ritapossible/AdversarialEval/blob/main/miner/fx-now-usd.yaml
https://devnode.telegraphprotocol.com/api/miners/7130
```

**Missions** (tick): Exchange, Stablecoin

**Contribution inventory**
```
Miner 7130 (fx-now-usd), active on the Telegraph testnet node. Miner-Intent pairs: FX_NOW_EUR, FX_NOW_SEK, FX_NOW_CAD approved 1/1 each. Node rank: SEK rank 4 of 32 (epoch 318); EUR and CAD not scored recently. Quality: 3/3 truth cases passed against the live endpoint on 31 Dec 2026. Availability: Vercel serverless, re-tested on a schedule (miner-health workflow), median latency 580 ms. Serving: free direct, $0.01 per answer through Telegraph; sources and their terms listed in NOTICE.md.
```

**How to run it**
```
Prerequisites: none (a public HTTPS endpoint). Network: Telegraph testnet (Sepolia); the endpoint itself is free.
Sample request:
curl -s -X POST https://adversarialeval.vercel.app/p/fx-now-usd/eur -H 'content-type: application/json' -d '{}'
Expected result (31 Dec 2026): "One US dollar buys 0.94473 EUR at the mid-market rate." plus the intent's fields, verified, evidence (source URL, fetch time) and limitations.
Through Telegraph: intent FX_NOW_EUR, FX_NOW_SEK, FX_NOW_CAD, $0.01 per answer.
Limitations: testnet only; answers reflect the sources at fetch time; when a source can't settle the question the scored field is null and verified is false. More: https://github.com/Ritapossible/AdversarialEval/tree/main/miners/fx-now-usd
```

**Reproduction and test evidence**
```
git clone https://github.com/Ritapossible/AdversarialEval && cd AdversarialEval && pip install -r requirements-ci.txt
python -m providers.kit.selftest fx-now-usd --url https://adversarialeval.vercel.app/p/fx-now-usd
Result on 31 Dec 2026: 3/3, p50 580 ms. Truth cases (real inputs, failure cases included): https://github.com/Ritapossible/AdversarialEval/blob/main/providers/cases/fx-now-usd.jsonl . Node validation: FX_NOW_EUR, FX_NOW_SEK, FX_NOW_CAD approved 1/1 each. Real answers saved from the live endpoints, error cases included: https://github.com/Ritapossible/AdversarialEval/tree/main/site/videos/part2-live . Costs: $0.01 per answer through Telegraph. Limits: testnet only.
```

**Short public summary**
```
Live USD to EUR, SEK and CAD mid-market rates: the median of five feeds including the ECB. Try it: https://github.com/Ritapossible/AdversarialEval/tree/main/miners/fx-now-usd
```


---

## us-share-price · Registration 7384

**Project name**
```
US Share Price (two-feed check) by AdversarialEval
```

**GitHub repository**
```
https://github.com/Ritapossible/AdversarialEval/tree/main/miners/us-share-price
```

**Working links and reviewer access**
```
https://adversarialeval.vercel.app/p/us-share-price/price
https://github.com/Ritapossible/AdversarialEval/blob/main/miner/us-share-price.yaml
https://devnode.telegraphprotocol.com/api/miners/7384
```

**Missions** (tick): Institutional Markets, Asset Management

**Contribution inventory**
```
Miner 7384 (us-share-price), active on the Telegraph testnet node. Miner-Intent pairs: STOCK_PRICE_US_EQUITY approved 1/1. Node rank: rank 19 of 24, score 0.955 (epoch 320). Quality: 8/8 truth cases passed against the live endpoint on 31 Dec 2026. Availability: Vercel serverless, re-tested on a schedule (miner-health workflow), median latency 246 ms. Serving: free direct, $0.01 per answer through Telegraph; sources and their terms listed in NOTICE.md.
```

**How to run it**
```
Prerequisites: none (a public HTTPS endpoint). Network: Telegraph testnet (Sepolia); the endpoint itself is free.
Sample request:
curl -s -X POST https://adversarialeval.vercel.app/p/us-share-price/price -H 'content-type: application/json' -d '{"ticker": "AAPL"}'
Expected result (31 Dec 2026): "AAPL last traded at 336.5719 US dollars." plus the intent's fields, verified, evidence (source URL, fetch time) and limitations.
Through Telegraph: intent STOCK_PRICE_US_EQUITY, $0.01 per answer.
Limitations: testnet only; answers reflect the sources at fetch time; when a source can't settle the question the scored field is null and verified is false. More: https://github.com/Ritapossible/AdversarialEval/tree/main/miners/us-share-price
```

**Reproduction and test evidence**
```
git clone https://github.com/Ritapossible/AdversarialEval && cd AdversarialEval && pip install -r requirements-ci.txt
python -m providers.kit.selftest us-share-price --url https://adversarialeval.vercel.app/p/us-share-price
Result on 31 Dec 2026: 8/8, p50 246 ms. Truth cases (real inputs, failure cases included): https://github.com/Ritapossible/AdversarialEval/blob/main/providers/cases/us-share-price.jsonl . Node validation: STOCK_PRICE_US_EQUITY approved 1/1. Real answers saved from the live endpoints, error cases included: https://github.com/Ritapossible/AdversarialEval/tree/main/site/videos/part2-live . Costs: $0.01 per answer through Telegraph. Limits: testnet only.
```

**Short public summary**
```
The last price of a US share from two independent market-data feeds. Try it: https://github.com/Ritapossible/AdversarialEval/tree/main/miners/us-share-price
```


---

## gas-price-rpc · Registration 7385

**Project name**
```
Gas Price from the chain (multi-node RPC) by AdversarialEval
```

**GitHub repository**
```
https://github.com/Ritapossible/AdversarialEval/tree/main/miners/gas-price-rpc
```

**Working links and reviewer access**
```
https://adversarialeval.vercel.app/p/gas-price-rpc/gas
https://github.com/Ritapossible/AdversarialEval/blob/main/miner/gas-price-rpc.yaml
https://devnode.telegraphprotocol.com/api/miners/7385
```

**Missions** (tick): Web3 Native and DeFi

**Contribution inventory**
```
Miner 7385 (gas-price-rpc), active on the Telegraph testnet node. Miner-Intent pairs: GAS_PRICE_GENERAL approved 3/5. Node rank: rank 35 of 37 (epoch 320); 9 of 36 in epoch 319. Quality: 26/26 truth cases passed against the live endpoint on 31 Dec 2026. Availability: Vercel serverless, re-tested on a schedule (miner-health workflow), median latency 191 ms. Serving: free direct, $0.01 per answer through Telegraph; sources and their terms listed in NOTICE.md.
```

**How to run it**
```
Prerequisites: none (a public HTTPS endpoint). Network: Telegraph testnet (Sepolia); the endpoint itself is free.
Sample request:
curl -s -X POST https://adversarialeval.vercel.app/p/gas-price-rpc/gas -H 'content-type: application/json' -d '{"chain": "base"}'
Expected result (31 Dec 2026): "The current gas price on Base is 0.006003372 gwei; a standard 21,000-gas ETH transfer costs about $0.0002 (as of 2026-12-31T18:48:45Z)." plus the intent's fields, verified, evidence (source URL, fetch time) and limitations.
Through Telegraph: intent GAS_PRICE_GENERAL, $0.01 per answer.
Limitations: testnet only; answers reflect the sources at fetch time; when a source can't settle the question the scored field is null and verified is false. More: https://github.com/Ritapossible/AdversarialEval/tree/main/miners/gas-price-rpc
```

**Reproduction and test evidence**
```
git clone https://github.com/Ritapossible/AdversarialEval && cd AdversarialEval && pip install -r requirements-ci.txt
python -m providers.kit.selftest gas-price-rpc --url https://adversarialeval.vercel.app/p/gas-price-rpc
Result on 31 Dec 2026: 26/26, p50 191 ms. Truth cases (real inputs, failure cases included): https://github.com/Ritapossible/AdversarialEval/blob/main/providers/cases/gas-price-rpc.jsonl . Node validation: GAS_PRICE_GENERAL approved 3/5. Real answers saved from the live endpoints, error cases included: https://github.com/Ritapossible/AdversarialEval/tree/main/site/videos/part2-live . Costs: $0.01 per answer through Telegraph. Limits: testnet only.
```

**Short public summary**
```
The current gas price read with eth_gasPrice from two public RPC nodes per chain, plus Bitcoin and Solana fees, with the cost of a standard transfer; null for a network it can't read. Try it: https://github.com/Ritapossible/AdversarialEval/tree/main/miners/gas-price-rpc
```


---

## threat-intel-feeds · Registration 7386

**Project name**
```
Threat Intel Feeds (IP, domain, URL, file hash) by AdversarialEval
```

**GitHub repository**
```
https://github.com/Ritapossible/AdversarialEval/tree/main/miners/threat-intel-feeds
```

**Working links and reviewer access**
```
https://adversarialeval.vercel.app/p/threat-intel-feeds/indicator
https://adversarialeval.vercel.app/p/threat-intel-feeds/url
https://adversarialeval.vercel.app/p/threat-intel-feeds/hash
https://github.com/Ritapossible/AdversarialEval/blob/main/miner/threat-intel-feeds.yaml
https://devnode.telegraphprotocol.com/api/miners/7386
```

**Missions** (tick): Business & Commerce, Web3 Native and DeFi, Consumer Platform

**Contribution inventory**
```
Miner 7386 (threat-intel-feeds), active on the Telegraph testnet node. Miner-Intent pairs: THREAT_INTELLIGENCE_INDICATOR approved 4/4; URL_SCAN_VERDICT approved 3/3; MALWARE_DETECTION_HASH approved 2/2. Node rank: URL rank 25 (epoch 303); the other two not scored recently. Quality: 11/11 truth cases passed against the live endpoint on 31 Dec 2026. Availability: Vercel serverless, re-tested on a schedule (miner-health workflow), median latency 476 ms. Serving: free direct, $0.01 per answer through Telegraph; sources and their terms listed in NOTICE.md.
```

**How to run it**
```
Prerequisites: none (a public HTTPS endpoint). Network: Telegraph testnet (Sepolia); the endpoint itself is free.
Sample request:
curl -s -X POST https://adversarialeval.vercel.app/p/threat-intel-feeds/indicator -H 'content-type: application/json' -d '{"indicator": "185.220.101.1"}'
Expected result (31 Dec 2026): "185.220.101.1 is reported as malicious (IPsum: 2 blocklists)." plus the intent's fields, verified, evidence (source URL, fetch time) and limitations.
Through Telegraph: intent THREAT_INTELLIGENCE_INDICATOR, URL_SCAN_VERDICT, MALWARE_DETECTION_HASH, $0.01 per answer.
Limitations: testnet only; answers reflect the sources at fetch time; when a source can't settle the question the scored field is null and verified is false. More: https://github.com/Ritapossible/AdversarialEval/tree/main/miners/threat-intel-feeds
```

**Reproduction and test evidence**
```
git clone https://github.com/Ritapossible/AdversarialEval && cd AdversarialEval && pip install -r requirements-ci.txt
python -m providers.kit.selftest threat-intel-feeds --url https://adversarialeval.vercel.app/p/threat-intel-feeds
Result on 31 Dec 2026: 11/11, p50 476 ms. Truth cases (real inputs, failure cases included): https://github.com/Ritapossible/AdversarialEval/blob/main/providers/cases/threat-intel-feeds.jsonl . Node validation: THREAT_INTELLIGENCE_INDICATOR approved 4/4; URL_SCAN_VERDICT approved 3/3; MALWARE_DETECTION_HASH approved 2/2. Real answers saved from the live endpoints, error cases included: https://github.com/Ritapossible/AdversarialEval/tree/main/site/videos/part2-live . Costs: $0.01 per answer through Telegraph. Limits: testnet only.
```

**Short public summary**
```
Is this IP, domain, URL or file hash known bad: checked against public threat feeds and malware-filtering DNS, naming which list said so. Try it: https://github.com/Ritapossible/AdversarialEval/tree/main/miners/threat-intel-feeds
```
