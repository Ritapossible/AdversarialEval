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
