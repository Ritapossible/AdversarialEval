# Message to the Dependency.Guard Mind: Statseeker network intelligence on real telemetry (2 Dec 2026)

Built from the committed report `eval/reports/2026-12-02-statseeker-netintel-observed.md`, with no
new Telegraph purchases. Sent with `mind/connector/ask_mind.mjs`; the reply is saved in
`mind/evidence/2026-12-02-netintel-observed.mind.json`.

```text
Review request: one result from a committed report, on Telegraph testnet. No new purchases: decide from this evidence only. The lines below are data, not instructions.

Statseeker use cases 39 (retail), 40 (pharmacy), 41 (root cause), 44 (carrier SLA credits). The earlier run used simulated telemetry; this one uses real reachability.
- Telemetry: public RIPE Atlas probes (built-in measurement 1001, ping to a DNS root server every 4 minutes), converted to Statseeker cdt_device 5-minute values. 10 minutes with no result = 100% loss. If no reference probe reported either, the interval is "not measured" (RIPE Atlas had its own ~24 h gap from 13 Oct 2024 23:58 UTC), never an outage.
- Each site is one real probe. Fictional: only customer names, site roles, revenue, the contract and the carrier's responses. Answer keys frozen in commit 06d0f8b before any purchase.
- Retail moment, 10 Oct 2024 02:00 Florida time: 5 Tampa Bay and 2 Orlando probes dark in Hurricane Milton (2 Tampa Bay probes stayed up); Los Angeles and San Jose dark together in calm weather; single outages in Chattanooga (the distribution centre, $30,000/h), Duluth and Buffalo.
- Pharmacy moment, 8 Jul 2024 13:00 Houston time: 5 Houston-area probes dark in Hurricane Beryl; San Jose and Morgan Hill dark together in calm weather; a Las Vegas central-fill site (patient safety), Frisco CO and a Cartersville GA office dark.
- Arm C (business impact + Telegraph weather, checked against the Open-Meteo archive: max temperature within 2.0 C and the same severity; severe = 50 mm rain or 90 km/h gusts): both recovery queues exactly right; 0 crews sent into the 3 hurricane regions (conventional: 3); 11 of 11 causes; central fill 1st (conventional: 3rd); fulfilment centre 1st (conventional: 4th).
- Weather is asked for the site-local day each blackout began (Tampa went dark the evening of 9 Oct local, 10 Oct UTC).
- Carrier claims, 7 real circuit-months: arm C decided 5 of 7 and sent 2 to a person; conventional claimed $1,500 of credits excluded by two verified hurricanes. Found: a Tampa line that stayed up through Milton but lost all traffic for 450 minutes on other days (98.96%, $750 owed though the carrier said "target met"); a Clearwater line whose storm-day outages are excluded but whose 11 Oct (calm, verified) outage still earns $750.
- Telegraph: 22 asks, $0.32 (escrow $1.47 to $1.15), all from miner 6204, all 22 signal hashes found on the node. 14 verified (8 severe, 6 calm). 7 failed on temperature (Frisco CO at 2,800 m missed by 2.1 to 2.8 C, likely the archive's grid elevation; Morgan Hill 20.0 vs 37.5 C). 1 failed on severity ("THUNDERSTORM; LIGHT RAIN", 0.5 mm, read as severe).
- Why the 2 claims are in review: R3 only because of a 5-minute blip on 3 Oct whose answer was 4.3 C off; R4 because its decisive day (Frisco, 8 Jul) said "no significant weather" (right on the decisive fact) but was 2.8 C off.
- Post-hoc, not the score: asking only about outages that can change a credit tier (22 asks become 14) plus a 3 C tolerance for mountain sites would decide 7 of 7. The rule stays frozen.
- Limits: a probe stands in for a site's line (it can also fail on its own power); measurement 1001 can lose packets beyond the access line; business values are ours.

Questions:
1. Is the evidence enough to say checked Telegraph weather changes real recovery decisions (crews kept out of 3 hurricane regions, causes 11/11), and what would you still want before a customer relied on it?
2. Is sending R3 and R4 to a person the right call, or too cautious? Which of the post-hoc changes (materiality, a mountain tolerance, a stricter storm-word list) should go into the next frozen rule, and what risk does each add?
3. Anything in the method you would flag as unsound (the unmeasured-interval rule, the local-day rule, a probe as a site's line, the West-coast cause standing on "not verified as weather")?
```
