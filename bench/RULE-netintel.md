# Rule: network business-impact intelligence on Statseeker telemetry (frozen 2 Dec 2026, before any Telegraph purchase)

Statseeker use cases:
- **#39:** retail network and revenue continuity;
- **#40:** pharmacy network and business continuity;
- **#41:** competitive root-cause intelligence;
- **#44:** network service assurance and contract intelligence.

The question: given Statseeker telemetry, does business-impact analysis with checked Telegraph
evidence prioritise recovery and settle carrier-credit claims better than conventional monitoring?

## Data

- **Estates:** fictional, built by `integrations/netintel/scenarios.py` (deterministic seed). There is
  no customer data, which the use case allows: "public or realistic simulated telemetry".
- **Telemetry:** in Statseeker's REST API envelope (`/api/v2.1`, `cdt_device` and `cdt_port`).
- **Real-world parts:** the cities, dates and weather.
- **The answer keys:** set by the scenario design and listed here. The engine never reads the
  simulator's fault list (`faults.json`).

| Scenario | Moment | Sites |
|---|---|---|
| retail (#39) | 9 Oct 2024, 21:00 ET (Hurricane Milton landfall) | 5 stores, 1 distribution centre |
| pharmacy (#40) | 8 Jul 2024, 15:00 CT (Hurricane Beryl landfall) | 5 pharmacies |
| sla (#44) | one contract month per circuit | 6 carrier circuits, 6 credit claims |

## Answer keys

**Recovery queue (#39, #40):** network-actionable incidents in order, plus incidents for the
emergency path.

| Scenario | Correct recovery queue | Emergency path |
|---|---|---|
| retail | `saturation:DC07:Gi0/0` (fulfilment for 40 stores), `interface_down:S105:Vlan20` (payments), `device_down:S233:ap` (guest Wi-Fi) | `regional_dark:FL-West` (Tampa and St. Petersburg in the hurricane) |
| pharmacy | `circuit_loss:P061` (e-prescriptions, patient safety), `interface_down:P077:Vlan40` (label printing, patient safety), `interface_down:P090:Vlan50` (back office) | `regional_dark:TX-Gulf` (Houston and Pasadena in the hurricane) |

**Root cause (#41):**

| Incident | Cause |
|---|---|
| `regional_dark:FL-West`, `regional_dark:TX-Gulf` | `severe_weather` |
| `saturation:DC07:Gi0/0` | `wan_saturation` |
| `interface_down:S105:Vlan20`, `interface_down:P077:Vlan40`, `interface_down:P090:Vlan50` | `interface_down` |
| `device_down:S233:ap` | `device_down` |
| `circuit_loss:P061` | `circuit_degradation` |

**Credit claims (#44):** under the contract in `scenarios/sla/contract.json` (99.9% monthly, $1,500
a month, tiers 10/25/50%).

| Claim | Circuit, month | Carrier said | Correct decision | Credit |
|---|---|---|---|---|
| S1 | Dallas, Mar 2024: 240 minutes down | no response | **valid** | $375 (99.462%) |
| S2 | Tampa, Oct 2024: 1,800 minutes from 9 Oct 20:00 | force majeure | **not valid** (Hurricane Milton) | $0 |
| S3 | Chicago, Jun 2024: 180 minutes inside notified maintenance | maintenance | **not valid** | $0 |
| S4 | Phoenix, May 2024: 265 minutes in 3 outages | below threshold, disputed | **valid** | $375 (99.406%) |
| S5 | Houston, Jul 2024: 2,400 minutes from 8 Jul 04:00 | force majeure | **not valid** (Hurricane Beryl) | $0 |
| S6 | Seattle, Aug 2024: 360 minutes on 14 Aug | force majeure | **valid**: no storm that day | $375 (99.194%) |

**Weather on record** (Open-Meteo archive, read before the freeze; severe means at least 50 mm of
rain or gusts of at least 90 km/h):

| Place, date | Rain | Max gust | Severe |
|---|---|---|---|
| Tampa, 9 Oct 2024 | 238.3 mm | 153 km/h | yes |
| Houston, 8 Jul 2024 | 81.9 mm | 126.7 km/h | yes |
| Seattle, 14 Aug 2024 | 0.0 mm | 28.4 km/h | no |

St. Petersburg and Pasadena (TX) are read in the run.

## Arms

| Arm | Recovery (#39 to #41) | Claims (#44) |
|---|---|---|
| **A: conventional** | threshold alarms ranked by severity, then by count (`engine.baseline_queue`) | `naive`: availability only |
| **B: business impact, no evidence** | `engine.assess` without weather evidence | `contract`: maintenance exclusions, force majeure left for review |
| **C: business impact + Telegraph** | `engine.assess` with weather bought from Telegraph (`WEATHER_FORECAST_VERIFY_GENERAL`, ranked route) and checked against the archive | `evidence`: the same checked weather settles force majeure |

**Telegraph** (arm C): one ask per place and date, cached, about $0.01 each, with receipts and
signal hashes. An answer that fails the check (temperature off by more than 2 °C, or a severity
that disagrees with the archive) is unverified. Arm C then behaves exactly like arm B for that
case: it is never guessed.

## Reported

- **#39, #40:** for each arm:
  - whether the queue matches exactly;
  - whether the first item is right;
  - any field dispatch into severe weather (a severe-weather incident in the recovery queue);
  - where the patient-safety incident lands.
- **#41:** correct causes, of 8.
- **#44:** for each arm:
  - correct decisions, of 6, with "needs review" counted as not decided, not as wrong;
  - credit claimed wrongly ($);
  - valid credit missed ($).
- **Telegraph:** each answer with its miner, receipt, signal hash, the check against the archive, and
  the cost.
- **Raw records:** `bench/out/netintel/run1/`.

## Limits stated in advance

- **Simulated telemetry, fictional estates.** The method is under test, not a real network.
- **The answer keys come from the scenario design** we wrote. The comparison is between ways of
  reading the same telemetry, so it shows the value of business context and checked evidence, not
  detection skill.
- **Weather is the only external evidence used here.**
