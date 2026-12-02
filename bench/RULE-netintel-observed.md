# Rule: network business-impact intelligence on real telemetry (frozen 2 Dec 2026, before any Telegraph purchase)

The same question as [`RULE-netintel.md`](RULE-netintel.md), Statseeker use cases #39, #40, #41 and
#44, now on **real reachability data** instead of a simulator:

> Given network telemetry, does business-impact analysis with checked Telegraph evidence prioritise
> recovery and settle carrier-credit claims better than conventional monitoring?

## Data

**Telemetry is real.**
- It comes from RIPE Atlas built-in measurement 1001: every public probe pings a DNS root server
  every 4 minutes. The data is public, and each probe's URL is listed in each scenario's
  `source.json`.
- Each site is one real probe at that place. A probe that stops reaching the internet is a site whose
  line is down.
- `integrations/netintel/atlas.py` turns the results into Statseeker `cdt_device` 5-minute values
  (`ping_rtt`, `ping_lost_percent`):
  - an interval with results takes their loss;
  - an interval with no result for 10 minutes is 100% loss;
  - an interval where no reference probe reported either is `None` ("not measured", never an
    outage). RIPE Atlas had such a gap of about 24 hours from 13 Oct 2024 23:58 UTC.
- Raw results are cached in `integrations/netintel/observed_raw/`, so the build is reproducible
  offline.

**Fictional: only the business layer.** That means the customer names, which site is a store,
pharmacy, distribution centre or office, the revenue figures, the carrier contract, and the carrier's
responses.

| Scenario | Moment (UTC) | What really happened at that moment |
|---|---|---|
| observed-retail (#39) | 10 Oct 2024, 06:00 | Hurricane Milton: 5 Tampa Bay probes and 2 Orlando probes dark, while 2 Tampa Bay probes stayed up. Elsewhere: Los Angeles and San Jose dark together, plus single outages in Chattanooga, Duluth and Buffalo. Chicago and Atlanta stayed up. |
| observed-pharmacy (#40) | 8 Jul 2024, 18:00 | Hurricane Beryl: 5 Houston-area probes dark, 2 stayed up. Elsewhere: San Jose and Morgan Hill dark together, plus single outages in Las Vegas, Frisco (CO) and Cartersville (GA). Phoenix and Atlanta stayed up. |
| observed-sla (#44) | 7 whole circuit-months, Jul and Oct 2024 | the real outages of 7 probes |

## Answer keys

**Set before any purchase:**
- from which probes were dark at the moment (read from the data);
- from the Open-Meteo archive for the local day each blackout began (read 2 Dec 2026, shown below);
- from the catalog's business values and the contract.

**Recovery queue (#39, #40):**

| Scenario | Correct recovery queue | Emergency path |
|---|---|---|
| retail | `site_dark:DC05` (fulfilment), `regional_dark:West` (2 stores, calm weather), `site_dark:S051`, `site_dark:S061` | `regional_dark:FL-Central`, `regional_dark:FL-West` |
| pharmacy | `site_dark:CF01` (central fill, patient safety), `regional_dark:West` (2 pharmacies, calm), `site_dark:P031` (pharmacy), `site_dark:OF01` (back office) | `regional_dark:TX-Gulf` |

**Root cause (#41), 11 incidents:**

| Incident | Cause |
|---|---|
| `regional_dark:FL-West`, `regional_dark:FL-Central`, `regional_dark:TX-Gulf` | `severe_weather` |
| `regional_dark:West` (both scenarios) | `regional_outage`: several sites dark at once in calm weather, a carrier or power fault |
| `site_dark:DC05`, `S051`, `S061`, `CF01`, `P031`, `OF01` | `site_unreachable` |

**Credit claims (#44):**
- **Contract:** 99.9% a month, $1,500, tiers 10/25/50%.
- **Exclusions:** force majeure applies when an outage starts on a site-local day of severe weather;
  unmeasured intervals are left out of the month.

| Claim | Real probe, month | Real outages | Carrier said | Correct decision | Credit |
|---|---|---|---|---|---|
| R1 | 27214 Spring TX, Jul 2024 | 7,625 min from 8 Jul (Beryl) | force majeure | **not valid** | $0 |
| R2 | 60369 Clearwater FL, Oct 2024 | 2,430 min from 9 Oct 16:54 local (Milton) | force majeure | **not valid** | $0 |
| R3 | 52609 Clearwater FL, Oct 2024 | 2,975 min: 1,825 start on 10 Oct (storm), 1,150 on 3 and 11 Oct (calm) | force majeure | **valid**: 97.338% | $750 |
| R4 | 1194 Frisco CO, Jul 2024 | 13,080 min from 8 Jul, calm in Colorado | force majeure | **valid** | $750 |
| R5 | 3483 Eugene OR, Oct 2024 | 2,335 min in 10 outages | no response | **valid** | $750 |
| R6 | 16103 Clearwater FL, Oct 2024 | none (it stayed up through Milton) | target met | **not valid** | $0 |
| R7 | 7199 Tampa FL, Oct 2024 | 450 min of total loss on 3, 8 and 29 Oct | target met | **valid**: 98.958% | $750 |

**Weather on record** (Open-Meteo archive; severe means at least 50 mm of rain or gusts of at least
90 km/h):

| Place, local day | Rain | Max gust | Severe |
|---|---|---|---|
| Tampa, 9 Oct 2024 | 238.3 mm | 153 km/h | yes |
| Clearwater, 9 Oct 2024 | 173.9 mm | 158 km/h | yes |
| Clearwater, 10 Oct 2024 | 15.4 mm | 127 km/h | yes (wind only) |
| Clearwater, 11 Oct 2024 | 0.1 mm | 35 km/h | no |
| Orlando, 9 Oct 2024 | 91.5 mm | 89 km/h | yes |
| Los Angeles, San Jose, 9 Oct 2024 | 0.0 mm | 31, 27 km/h | no |
| Houston, Pasadena, Spring, Conroe, 8 Jul 2024 | 74.5 to 109.9 mm | 108 to 128 km/h | yes |
| San Jose, Morgan Hill, 8 Jul 2024 | 0.0 mm | 40, 30 km/h | no |
| Frisco CO, 8 Jul 2024 | 0.0 mm | 42 km/h | no |

## Arms

The arms are the same as in `RULE-netintel.md`: A conventional, B business impact, C business impact
plus Telegraph. Arm C:
- buys `WEATHER_FORECAST_VERIFY_GENERAL` (ranked route) once per place and local day, and checks it
  against the archive;
- treats an answer that fails the check (temperature off by more than 2 °C, or severity in
  disagreement) as unverified: never guessed;
- treats an answer that says nothing about wind, on a day that was severe only by wind, as
  "incomplete". It is not verified, so that claim goes to a person.

**Expected from the dry run** (the archive standing in for Telegraph; nothing bought): arm C leaves
R3 for review, because Telegraph's weather answers carry no wind and Clearwater on 10 Oct was
severe by wind alone. That is reported as it falls.

## Reported

The same measures as `RULE-netintel.md`, over 11 causes and 7 claims, with every Telegraph answer's
miner, receipt, signal hash and check. Raw records: `bench/out/netintel/observed1/`.

## Limits stated in advance

- **A probe is a stand-in for a site's line.** A probe can also go quiet because its own power or host
  failed. Probe outages during a hurricane are consistent with the widely reported power and network
  losses, but each one's cause isn't known.
- **Measurement 1001 pings a root server.** Total loss can come from beyond the access line (R7's
  outages show total loss while the probe kept reporting).
- **The business values and the contract are ours,** so the recovery-queue keys follow from them.
  What is real is which sites were dark, when, and the weather.
