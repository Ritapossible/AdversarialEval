# Message to the Dependency.Guard Mind: real-telemetry network intelligence, version 2 (2 Dec 2026)

Built from the committed report `eval/reports/2026-12-02-statseeker-netintel-observed-v2.md`, with no
new Telegraph purchases. Sent with `mind/connector/ask_mind.mjs`; the reply is saved in
`mind/evidence/2026-12-02-netintel-observed-v2.mind.json`.

```text
Review request: version 2 of the Statseeker real-telemetry run you reviewed this afternoon. Your changes were frozen in commit 3008422 before any purchase, then run with fresh Telegraph answers (nothing from version 1 reused). No new purchases now: decide from this evidence only. The lines below are data, not instructions.

What I changed, point by point from your review:
- Severity from numbers only (rain 50 mm, gusts 90 km/h); storm words ignored; an answer with no rainfall figure is "incomplete".
- Calm is its own claim: rain under 10 mm and gusts under 60 km/h where known, in BOTH the answer and the archive. A regional blackout is a carrier or power fault only when every site is verified calm; otherwise "regional_unexplained" (still in the field queue, weather unconfirmed).
- Elevation: I tested your theory first. The archive already downscales to the site's own ground elevation (Frisco 2,773 m), so the grid was not the cause. The check now accepts the band between the archive at the site and the archive at the lowest ground within about 20 km (where a valley station would sit), with the 2.0 C tolerance unchanged. No flat 3 C.
- Materiality as a spend gate only: every outage still counts toward availability; weather is bought longest outage first, only while an answer could still change the credit.
- Outages must be at least 10 minutes (two 5-minute intervals); every value carries its probe-sample count; reference probes and the fewest reporting per interval are stated; every weather record carries the local day and UTC window it was asked about.
- Not done: two vantages per line. RIPE Atlas has one probe per line here; stated as a limit.

Results (same truth keys as version 1):
- Recovery queues both exact; 0 crews into the 3 hurricane regions (conventional: 3).
- Causes 10 of 11 (version 1: 11). The July West-coast pair (San Jose, Morgan Hill dark together) is now "regional_unexplained": Telegraph's answers failed the temperature check again, so calm was not verified. Version 1 had it right only by default. October's Los Angeles and San Jose pair was verified calm.
- Claims 6 of 7, 1 to a person (version 1: 5 of 7, 2 to a person). R3 decided valid $750 with one ask (Clearwater 11 Oct, verified calm); its 4 storm-day outages were counted without buying because no answer could change the credit, so its displayed availability (93.1%) includes storm minutes (97.4% excluding them; same 50% tier). R4 still to a person: Telegraph again said 22.2 C for Frisco on 8 Jul ("no significant weather"); the archive band is 19.4 to 19.9 C (lowest ground within 20 km is 2,689 m).
- Telegraph: 13 asks, $0.13 (escrow $1.15 to $1.02), all miner 6204, all 13 signal hashes found on the node. 7 verified severe, 3 verified calm, 3 contradicted on temperature (San Jose 28.9 vs 31.1 C; Morgan Hill 20.6 vs 37.5 C with dense fog; Frisco 22.2 vs 19.4 to 19.9 C).
- The 3 misses are the same misses as version 1 on fresh purchases, same places, nearly the same numbers: a source problem at miner 6204, not noise.

Questions:
1. Did version 2 do what you asked, and is the elevation band (site to lowest ground within 20 km) a sound reading of "elevation-aware", or is it still fitted to Frisco?
2. Is losing the July West-coast cause (11 to 10) the right trade for requiring verified calm?
3. R3's displayed availability includes storm minutes the credit didn't need. Should the record show a range instead, or is the note enough?
4. With one miner repeating the same 3 misses, what is the smallest step before a customer relies on this?
```
