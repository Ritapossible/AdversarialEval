# Rule: real-telemetry network intelligence, version 2 (frozen 2 Dec 2026, before any Telegraph purchase)

Version 1 ([`RULE-netintel-observed.md`](RULE-netintel-observed.md),
[report](../eval/reports/2026-12-02-statseeker-netintel-observed.md)) decided 5 of 7 credit claims
and sent 2 to a person. The Dependency.Guard Mind reviewed it
(`mind/evidence/2026-12-02-netintel-observed.mind.json`) and asked for specific changes.

This version makes those changes. Everything else stays the same:
- the same real RIPE Atlas data and scenarios;
- the same answer keys (the truth hasn't changed);
- the same arms.

It **buys fresh answers**. Nothing from version 1 is reused or re-scored, so this is a new test of
the changes, not a rescore of the old run.

## What changes, and why

| Mind's point | Change (`--set observed-v2`) |
|---|---|
| "Numeric severity gate instead of a storm-word list" | Severity and calm come from the answer's numbers only: rainfall, and wind gusts when given. Storm words are ignored. An answer with no rainfall figure is "incomplete". |
| "Give calm its own threshold" | Calm means rain under 10 mm, and gusts under 60 km/h where known. A regional blackout is a `regional_outage` (carrier or power) only when **both the answer and the archive say calm** at every site. Otherwise it is `regional_unexplained`: still in the field queue, with the weather unconfirmed. |
| "Fix the elevation input first; if a tolerance is still needed, make it elevation-aware. Not a flat 3 °C" | **Checked first:** the archive already downscales to the site's own ground elevation (Frisco: 2,773 m), so the grid was not the cause. The temperature check now accepts the band between the archive at the site and the archive at the lowest ground within about 20 km, where a valley station would sit (Open-Meteo `elevation` parameter). The 2.0 °C tolerance is unchanged. For Frisco the lowest ground nearby is 2,689 m, a band of 19.4 to 19.9 °C, so version 1's 22.2 °C answer would still fail. |
| "Materiality as a spend gate, never as a measurement gate" | Every outage still counts toward availability. Weather is bought longest outage first, and only while an answer could still change the credit. The rest are counted without buying, and a note says so. |
| "Require two consecutive windows" | A contract outage is at least 10 minutes (two 5-minute intervals). A single lost burst no longer counts. Each value also carries `ping_samples`: how many probe results it rests on. |
| "State the reference set and its count per interval" | Each scenario's `source.json` gives the reference probes, and the fewest that reported in any interval. |
| "Every weather line should carry the site-local window it was asked about" | Each answer record has `asked_for`: the local day, its UTC offset, and the UTC window that day covers. |

**Not changed: two vantages per site before billing a carrier.** RIPE Atlas has one probe per line
here. This stays a stated limit: a customer would use the probe plus the site's own interface
counters.

## Answer keys

They are the same as version 1. Recovery queues and emergency paths:

| Scenario | Recovery queue | Emergency path |
|---|---|---|
| retail | `site_dark:DC05`, `regional_dark:West`, `site_dark:S051`, `site_dark:S061` | `regional_dark:FL-Central`, `regional_dark:FL-West` |
| pharmacy | `site_dark:CF01`, `regional_dark:West`, `site_dark:P031`, `site_dark:OF01` | `regional_dark:TX-Gulf` |

**Causes:**
- `severe_weather`: FL-West, FL-Central, TX-Gulf.
- `regional_outage`: West in both scenarios. The archive is calm at all four West-coast places: 0.0 mm
  and gusts of 27 to 40 km/h.
- `site_unreachable`: the six single sites.

**Claims:**

| Claim | R1 | R2 | R3 | R4 | R5 | R6 | R7 |
|---|---|---|---|---|---|---|---|
| Decision | not valid | not valid | valid | valid | valid | not valid | valid |
| Credit | $0 | $0 | $750 | $750 | $750 | $0 | $750 |

With the 10-minute minimum, some availability figures move a little (R3 drops a 5-minute blip, R4
and R5 drop 5-minute blips). No decision or credit changes.

## Expected from the dry run

In the dry run the archive stood in for Telegraph and nothing was bought:
- **13 asks, against 22 in version 1.** R3 needs one ask (11 Oct); R4 needs one (8 Jul).
- **With archive-perfect answers,** arm C would get both queues exact, 11 of 11 causes and 7 of 7
  claims.

**Real answers will differ.** If Telegraph again says 22.2 °C for Frisco on 8 Jul, R4 goes to a
person again. That is the elevation check working as frozen, not a failure to explain away.

## Reported

- The same measures as version 1, side by side with it.
- How many asks each check result accounts for.
- The cost.
- Every answer's miner, receipt, signal hash and `asked_for` window.
- A node check of every signal.

Raw records: `bench/out/netintel/observed2/`.
