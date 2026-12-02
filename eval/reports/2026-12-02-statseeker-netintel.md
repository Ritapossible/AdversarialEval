# Network business-impact intelligence on Statseeker telemetry (Statseeker use cases 39, 40, 41, 44; 2 Dec 2026)

When a retailer's or a pharmacy chain's network breaks in several places at once, which problem
should the network team fix first, what caused each one, and which carrier-credit claims stand?
Conventional monitoring answers with alarm severity. This product answers with business impact, and
uses Telegraph to settle the one question telemetry can't: **was it the weather?**

**Rule:** [`bench/RULE-netintel.md`](../../bench/RULE-netintel.md), with every answer key frozen
in `90ab8bf` before any Telegraph purchase.

**Code:** [`integrations/netintel/`](../../integrations/netintel/) ([README](../../integrations/netintel/README.md)).

**Raw records:** [`bench/out/netintel/run1/`](../../bench/out/netintel/run1/).

## Setup

- **Telemetry:** Statseeker's REST API shape (`/api/v2.1`, `cdt_device` and `cdt_port`, the
  `data.objects[].data[]` envelope), 5-minute values.
  - The fictional estates were built by a deterministic simulator. There is no customer data, which
    the use case allows.
  - The cities, dates and weather are real: Hurricane Milton (Tampa, 9 Oct 2024) and Hurricane Beryl
    (Houston, 8 Jul 2024).
  - The engine reads only the customer's catalog and the telemetry, never the simulator's fault
    list.

| Scenario | Use case | What happens at once |
|---|---|---|
| Retail chain (fictional, sized like a national retailer) | #39 | 2 Florida stores go dark in the hurricane; a distribution centre's WAN uplink saturates (fulfilment for 40 stores); a store loses its payments VLAN; another loses guest Wi-Fi |
| Pharmacy chain (fictional) | #40 | 2 Houston-area pharmacies go dark in the hurricane; a Phoenix e-prescription circuit drops 15% of packets (patient safety); an Atlanta label-printer VLAN fails (dispensing); a Denver back-office VLAN fails |
| Carrier contract | #44 | 6 credit claims under a 99.9% monthly SLA: plain outages, a maintenance window, two real hurricanes, and a carrier citing "force majeure" on a calm day |

- **Arms:**
  - **A, conventional:** threshold alarms ranked by severity; credit claims from availability only.
  - **B, business impact, no evidence:** the engine maps every incident to the services it breaks
    and the revenue at risk; patient safety triples priority; contract exclusions are applied.
  - **C, B plus Telegraph:** weather bought from Telegraph (`WEATHER_FORECAST_VERIFY_GENERAL`, ranked
    route) and checked against the Open-Meteo archive before it may decide anything.

## Results

| | A: conventional | B: business impact | **C: business impact + Telegraph** |
|---|---|---|---|
| **#39 retail:** recovery queue exactly right | no | no | **yes** |
| **#40 pharmacy:** recovery queue exactly right | no | no | **yes** |
| Field teams sent into a hurricane (severe-weather incident in the queue) | **2 of 2 scenarios** | 2 of 2 | **0** |
| Patient-safety incident (Phoenix e-prescriptions): position in queue | 4th of 4 | 2nd | **1st** |
| **#41:** root causes correct | 0 of 8 (alarms carry no cause) | 6 of 8 | **8 of 8** |
| **#44:** credit claims decided correctly | 3 of 6 | 3 of 6 (3 left for review) | **5 of 6** (1 left for review) |
| Credit claimed wrongly | **$1,650** | $0 | $0 |
| Valid credit missed | $0 | $375 | $375 (in review, not lost) |

**What each arm got wrong:**
- **A, conventional:**
  - It ranks the dark stores first, because they have the most devices alarming. The fixable
    $15,000-an-hour fulfilment problem comes last.
  - In the pharmacy chain, the patient-safety e-prescription fault comes **last**.
  - It would claim $1,650 of credits the contract excludes (two hurricanes and a maintenance
    window).
- **B, business impact without evidence:**
  - It ranks correctly by impact, but a region going dark could be a carrier or power fault, so it
    must keep the hurricane sites in the recovery queue.
  - It can't settle any force-majeure dispute.
- **C, with Telegraph:**
  - Verified severe weather moves both blackouts to the **emergency path**: no dispatch into the
    storm, cellular failover, re-check after.
  - It settles both hurricane disputes against the carrier.

## Telegraph evidence

5 asks, **$0.05**. The escrow moved by $0.05. All 5 were answered by miner 6204, each with a receipt
and a signal hash.

| Place, date | Telegraph said | Archive | Check | Receipt |
|---|---|---|---|---|
| Tampa, 9 Oct 2024 | max 24.4 °C, "HEAVY RAIN" | 24.3 °C, 238.3 mm, gusts 153 km/h | **verified, severe** | `0x3f31348e…` |
| St. Petersburg, 9 Oct 2024 | max 25.6 °C, **233.2 mm** (condition "Fog") | 241.4 mm, gusts 183 km/h | **verified, severe** | `0x1a14ee35…` |
| Houston, 8 Jul 2024 | max 29.4 °C, "HEAVY RAIN" | 81.9 mm, gusts 127 km/h | **verified, severe** | `0x9031fd56…` |
| Pasadena TX, 8 Jul 2024 | max 29.4 °C, "HEAVY RAIN" | 74.5 mm, gusts 128 km/h | **verified, severe** | `0xc8264cb3…` |
| Seattle, 14 Aug 2024 | max 26.1 °C, **0 mm** | 23.9 °C, 0.0 mm, gusts 28 km/h | **contradicted** (2.2 °C apart; tolerance 2.0 °C) | `0x11973baf…` |

Severity came from the answer's own rainfall where it gave one (St. Petersburg), and otherwise from its stated condition. In each case it agreed with the archive.

**Seattle is why one claim stays in review.**
- Telegraph's answer was right on what decides the dispute: **no rain, no storm**. So the carrier's
  "force majeure" denial looks false, and the $375 credit looks valid.
- Its temperature was 2.2 °C from the archive's grid value, just over the frozen tolerance, so the
  check refused it. The claim went to a person rather than being decided on an answer that failed
  a check.
- **Post-hoc sensitivity, not the score:** with a 2.5 °C tolerance, Seattle verifies and arm C
  decides 6 of 6. The rule stays as frozen.

**Spend before the freeze:** one exploratory ask (Tampa, $0.01, signal `0x5f357b9b…`) checked that
the weather miners answer for past dates. It is not part of the run.

## Why it matters commercially

- **For a retailer or pharmacy chain:** the network team's first hour goes to the problem that costs
  the most, or that puts patients at risk, not to the one with the most red lights. Nobody is
  dispatched into a hurricane.
- **For SLA management (#44):** every credit decision comes with the evidence behind it: the outage
  minutes from telemetry, the exclusions applied, and for weather disputes a Telegraph receipt and
  signal hash that anyone can check on the node.
  - Here that blocked $1,650 of unjustified claims, which damage carrier relationships.
  - It also surfaced a $375 credit the carrier had wrongly denied.
- **For Statseeker:** this sits on top of data its customers already collect. A customer moves from
  the simulator to their own server by swapping `FixtureSource` for `StatseekerAPI`.
- **Cost of the evidence:** about $0.01 per place and date, bought once and cached.

## Limits

- **Simulated telemetry, fictional estates, and answer keys from our own scenario design.** This
  tests the method of reading telemetry, not detection on a real network.
- **Only `cdt_device` ping fields were confirmed against Statseeker's documentation.** The
  `cdt_port` field names are IF-MIB style and should be confirmed with
  `GET /api/v2.1/cdt_port/describe` on a live server.
- **Weather is the only external evidence used.** Carrier status, DNS and IP-reputation intents are
  natural next sources. The uptime and IP-reputation intents have no published schema yet.
- **One miner (6204) answered every ask,** so this shows the check, not a comparison of weather
  providers.
- **Small scenario set:** 2 recovery scenarios with 8 incidents, and 6 claims.
