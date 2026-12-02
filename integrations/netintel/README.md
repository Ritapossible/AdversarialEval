# Network business-impact intelligence for Statseeker

**Which network problem should we fix first, what caused it, and which carrier credits do we actually
have a right to?** This reads Statseeker telemetry and answers in business terms: revenue at risk,
patient safety, contract exclusions. It uses Telegraph to buy the one fact telemetry can't give, and
checks that fact before using it.

Built for Statseeker commercial use cases #39 (retail), #40 (pharmacy), #41 (root cause) and #44
(service assurance and contracts). Results:
[`eval/reports/2026-12-02-statseeker-netintel.md`](../../eval/reports/2026-12-02-statseeker-netintel.md).

## What it produces

For each moment in time:
- **Incidents:** one per real problem. Symptoms on the same WAN path are folded into their root.
- **Each incident's details:** the cause, the evidence, the services it breaks, the revenue at risk
  per hour, a patient-safety flag, and a concrete action.
- **A recovery queue** for the network team, ordered by business priority.
- **An emergency path** for sites down because of verified severe weather: no field dispatch into the
  storm.

For each carrier credit claim:
- the delivered availability, and the outage minutes excluded and why;
- a decision (**valid**, **not valid** or **needs review**), and the credit in dollars;
- for a weather dispute, the Telegraph receipt and signal hash behind it.

## How it fits together

```
Statseeker (/api/v2.1: cdt_device, cdt_port)          customer catalog (sites, services, dependencies)
              \                                         /
               engine.py: detect, fold symptoms, classify cause, map impact, rank
                    |                                   \
         evidence.py: Telegraph WEATHER_FORECAST_VERIFY_GENERAL  ->  checked against the Open-Meteo archive
                    |                                   /
               sla.py: availability, maintenance and force-majeure exclusions, credit tiers
```

| Module | Responsibility |
|---|---|
| `statseeker.py` | `StatseekerAPI` (a live server: bearer token, read-only) and `FixtureSource` (the same envelope from files) |
| `engine.py` | Detection thresholds, incident grouping, causes, business impact, recovery queue; `baseline_queue` for comparison |
| `evidence.py` | Buys weather from Telegraph, checks it against the archive, caches every answer so nothing is bought twice |
| `sla.py` | Availability from 5-minute reachability, contract exclusions, credit tiers, three decision modes |
| `scenarios.py` | The deterministic simulator for the fictional retail, pharmacy and contract scenarios |
| `atlas.py` | Real reachability from public RIPE Atlas probes, turned into Statseeker 5-minute values (an interval RIPE Atlas didn't measure is `None`, never an outage) |
| `observed.py` | The real scenarios: each site is one real probe; only the business layer is fictional |

**The safety rule:**
- Bought evidence decides only when it agrees with the independent record: maximum temperature
  within 2 °C, and the same severity.
- Otherwise the case is treated as if no evidence existed: the blackout stays actionable, and the
  claim goes to a person.

## Run it

```bash
python -m integrations.netintel.scenarios                       # rebuild the simulated estates
python -m integrations.netintel.observed --offline              # rebuild the real scenarios from the cached RIPE Atlas results
python tests/test_netintel.py                                   # offline tests
ANJOMAN_API_KEY=... python bench/netintel_run.py --out runs/today   # all three arms; about $0.05 of Telegraph
ANJOMAN_API_KEY=... python bench/netintel_run.py --set observed --out runs/real   # real telemetry; about $0.32
```

**On your own Statseeker server:**

```python
from integrations.netintel.statseeker import StatseekerAPI
from integrations.netintel import engine
api = StatseekerAPI("https://statseeker.example.com", token)
tf = "range=now -4h to now"
devices = api.get("cdt_device", ["id", "name", "site", "region", "ping_rtt", "ping_lost_percent"], tf, 300, "vals")
ports = api.get("cdt_port", ["id", "deviceid", "name", "ifAlias", "ifOperStatus", "RxUtil", "TxUtil", "InErrors"], tf, 300, "vals")
result = engine.assess(catalog, devices, ports, weather=...)
```

Confirm the `cdt_port` field names on your server with `GET /api/v2.1/cdt_port/describe`.

## Limits

- **Tested on simulated telemetry, then on real reachability.** The real run used RIPE Atlas probes
  that went dark in Hurricanes Milton and Beryl ([report](../../eval/reports/2026-12-02-statseeker-netintel-observed.md)).
  It has not been run on a customer's own Statseeker server.
- **Weather is the only external evidence today.** Carrier status and DNS are the next sources.
- **The thresholds** (99% loss for down, 5% for degraded, 90% for saturation) are defaults to tune
  per estate.
