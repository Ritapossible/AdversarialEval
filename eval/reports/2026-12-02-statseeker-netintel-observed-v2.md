# Real-telemetry network intelligence, version 2: the Mind's changes, run fresh (2 Dec 2026)

[Version 1](2026-12-02-statseeker-netintel-observed.md) ran the Statseeker use cases (#39, #40, #41,
#44) on real RIPE Atlas reachability. The Dependency.Guard Mind reviewed it and asked for specific
changes. This run makes them:
- the same real data and the same answer keys;
- **fresh Telegraph purchases**: nothing from version 1 was reused or re-scored.

**Rule:** [`bench/RULE-netintel-observed-v2.md`](../../bench/RULE-netintel-observed-v2.md), frozen in
`3008422` before any purchase.

**Raw records:** [`bench/out/netintel/observed2/`](../../bench/out/netintel/observed2/).

## What changed

**Severity from numbers only.**
- Storm words no longer count. Version 1 read "THUNDERSTORM; LIGHT RAIN" with 0.5 mm as severe.

**Calm is its own claim.**
- Calm means rain under 10 mm, and gusts under 60 km/h where known.
- A blackout is a carrier or power fault (`regional_outage`) only when the answer and the archive
  both say calm. Otherwise it is `regional_unexplained`: it stays in the field queue, with the
  weather unconfirmed.

**An elevation-aware temperature check, not a wider tolerance.**
- I tested the Mind's theory first. The archive already corrects to the site's own ground elevation
  (Frisco: 2,773 m), so grid elevation was not the cause of the Frisco miss.
- The check now accepts the band between the archive at the site and the archive at the lowest
  ground within about 20 km, where a valley weather station would sit.
- The 2.0 °C tolerance is unchanged.

**Weather bought only when it can change a credit.**
- Every outage still counts toward availability.
- Weather is bought longest outage first. Buying stops as soon as no remaining answer could change
  the credit.

**Smaller items:**
- An outage is at least 10 minutes.
- Every value carries its probe-sample count.
- Every weather record carries the local day and the UTC window it was asked about.

## Results

| | A: conventional | B: business impact | C, version 1 | **C, version 2** |
|---|---|---|---|---|
| Both recovery queues exactly right | no | no | yes | **yes** |
| Crews sent into a hurricane region | 3 | 3 | 0 | **0** |
| Causes correct | 0 of 11 | 8 of 11 | 11 of 11 | **10 of 11** |
| Credit claims decided correctly | 5 of 7 | 3 of 7 | 5 of 7 | **6 of 7** |
| Claims sent to a person | 0 | 4 | 2 | **1** |
| Credit claimed wrongly | $1,500 | $0 | $0 | **$0** |
| Telegraph asks / cost | | | 22 / $0.32 | **13 / $0.13** |

Version 2 changed three results.

**R3 is now decided: valid, $750.**
- One ask settled it: Clearwater on 11 Oct was verified calm, so the 1,145-minute outage that day
  counts.
- The four storm-day outages were counted without buying weather, because no answer about them
  could change the credit.
- The availability it shows (93.1%) therefore includes the storm minutes. Excluding them would give
  97.4%. Both are below 99%, so the credit is the same, and the claim's notes say so.

**R4 still goes to a person.** This is what the frozen rule predicted.
- Telegraph again said 22.2 °C for Frisco on 8 Jul, with "no significant weather". The archive says
  19.4 °C at the site, and 19.9 °C at the lowest ground within 20 km (2,689 m).
- There is no valley near Frisco low enough to explain the answer. The answer is right that there
  was no storm, but it doesn't describe that place's temperature.
- A person deciding is correct here. A flat 3 °C tolerance would have passed it for the wrong
  reason.

**The July West-coast cause drops from "right" to "unexplained".** This is the honest change.
- Version 1 called San Jose and Morgan Hill a `regional_outage`. That was right, but only because the
  default was "not verified as weather".
- Version 2 needs verified calm. Telegraph's answers failed the temperature check again (Morgan Hill:
  20.6 °C against the archive's 37.5 °C), so the cause is now `regional_unexplained`.
- It is still in the field queue, so the queue is still exactly right. The causes score loses one,
  because the evidence didn't support the claim.
- In October, Los Angeles and San Jose were verified calm, so that blackout is a confirmed carrier or
  power fault.

## Telegraph evidence

13 asks, **$0.13**. The escrow moved from $1.15 to $1.02. Miner 6204 answered every ask. All 13
signal hashes were found on the node (`node-check.json`).

| Check | Count | Where |
|---|---|---|
| Verified severe | 7 | Tampa, Clearwater, Orlando (9 Oct); Houston, Pasadena, Spring, Conroe (8 Jul) |
| Verified calm | 3 | Los Angeles, San Jose (9 Oct); Clearwater (11 Oct) |
| Contradicted on temperature | 3 | San Jose (28.9 against 31.1 °C), Morgan Hill (20.6 against 37.5 °C), Frisco (22.2 against 19.4 to 19.9 °C), all 8 Jul |

**What this adds to version 1.**
- The three misses are the **same misses**, on fresh purchases: the same places, nearly the same
  numbers. So it isn't noise.
- Miner 6204's source for those places isn't describing them. Morgan Hill's answer (20.6 °C and dense
  fog, on a 37.5 °C inland day) looks like a coastal station.
- That is a finding about the miner, and it is why a second weather miner is the most useful next
  step.

## Limits

- **One probe per line.** The Mind asked for two vantage points before billing a carrier. RIPE Atlas
  has one probe per line here, so this remains a stated limit. A customer would pair the line's probe
  with the site's own interface counters.
- **One miner answered everything,** in both versions.
- **The rest is as in version 1:** a probe stands in for a site's line; measurement 1001 pings a
  root server; the business values and contract are fictional.
