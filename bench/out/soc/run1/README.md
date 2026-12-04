# Run 1: aborted (not scored)

The ranked-route asks all failed: Anjoman now refuses a ranked ask unless the escrow holds $5.00 (the route's
maximum price), and the escrow held $0.71 (`answers.ndjson`, `error`). So the "analyst + one answer" and
"two operators" ways never got their first answer, and `score.json` here does not measure them.

What is real and kept: the 20 named second-opinion answers ($0.20, receipts in `answers.ndjson`):
- 6229 Telegraph Sentinel: "not malicious" for all 10 URLs, including all 5 live phishing URLs;
- 4446 GuardWire: `malicious: null` ("no record") for all 6 hashes;
- 6232 CertCheck: right on all 4 certificates.

The scored run is run 2, after the escrow was topped up; it reuses these answers where the rule picks the
same second-opinion miner, and buys again where it does not.
