# sec-cyber-filings: build and live verification, 2026-12-21

Config: providers/services/filings.py v1.0.0 at 05078b393627f34fe8c028896c9047bf9b3ffea6, Vercel, SEC_CONTACT set by the owner in Vercel.

## Findings on the way
- ASX not used: asx.com.au terms forbid robots/scrapers and commercial use without written consent.
- SEC returns 403 for any GitHub noreply contact in the User-Agent (four forms tested); a normal
  address works. The contact is read from the Vercel environment only.
- EDGAR full-text search: `forms=8-K,8-K/A` (comma list) returns 0 hits; an eight-term OR returns
  HTTP 500; one form with up to four OR terms works (checked on efts.sec.gov for Clorox, CIK 21076).
  Before the fix Clorox 2023 counted 0; after, 3.

## Live self-test

```
PASS unh-cyber-2024                 3184 ms  
PASS msft-cyber-2024                1076 ms  
PASS clorox-item-801-2023            978 ms  
PASS apple-10k-2024                  318 ms  
PASS tesla-ticker-quarter            335 ms  
PASS woolworths-not-sec              394 ms  
PASS concern-federal-register        668 ms  
PASS no-entity                       144 ms  
8/8 passed, p50 668 ms, max 3184 ms (https://adversarialeval.vercel.app/p/sec-cyber-filings)
```

## Spot checks (live, 17:2x UTC)
- Microsoft 2024 cyber: 2 (8-K Item 1.05 2024-01-19, 8-K/A 2024-03-08). Matches the public record.
- UnitedHealth 2024 cyber: 4 (Item 1.05 2024-02-22 and two 8-K/A; one 7.01 wording match 2024-12-03).
- Apple 2024 cyber: 1 wording match (8-K Item 7.01 2024-09-10), labelled as not an Item 1.05 report.
- Market-wide Item 1.05, last 12 months: 28 filings.

Not registered yet. Registration needs the owner's wallet.

## Registered: 6758 (17:37 UTC)

Owner registration tx 0x8bade9d7c71cac33…a2652921. `GET /api/miners/6758` at 17:37 UTC:

```
"registration_id":6758,"slug":"sec-cyber-filings","activation_status":"pending",
"yaml_url":"https://raw.githubusercontent.com/Ritapossible/AdversarialEval/71ba12f4066de0737399ddb718be2293ff2c5ef2/miner/sec-cyber-filings.yaml",
"yaml_hash":"95e0a1fe64b831da6039ef5c241fe60213a3d70b667555db2baaa79edce760f5",
"supported_intents":["REGULATORY_FILING_MONITOR_GENERAL"],"rejection_reason":null,
"validation":[{"intent_id":"REGULATORY_FILING_MONITOR_GENERAL","state":"queued","position":65,"routable":false}]
```

## Approved: 6758, 3 of 3 (decided 2026-12-22 05:55:49 UTC)

`GET /api/miners/6758/validation` at 07:06 UTC on 12-22:

```
{"registration_id":6758,"slug":"sec-cyber-filings","activation_status":"pending","mode":"enforce","intents":[{"intent_id":"REGULATORY_FILING_MONITOR_GENERAL","state":"approved","basis":"graded","asked":3,"answered":3,"graded":3,"passed":3,"reason":"passed 3 of 3 graded questions; needed 2","decided_at":"2026-12-22T05:55:49Z","attempts":1,"routable":false}]}
```

Approved on its first attempt. `activation_status` still reads `pending` and `routable` false at
07:06; it is expected to turn active at the next epoch, as 6677 did. No YAML change since 71ba12f.
