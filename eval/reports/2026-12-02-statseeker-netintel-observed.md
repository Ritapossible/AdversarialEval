# Network business-impact intelligence on real telemetry (Statseeker use cases 39, 40, 41, 44; 2 Dec 2026)

[The first run](2026-12-02-statseeker-netintel.md) tested the method on simulated telemetry. This run
replaces the simulator with **real reachability data**:
- RIPE Atlas probes that really went dark when Hurricane Milton hit Tampa Bay and Orlando, and when
  Hurricane Beryl hit Houston;
- real outages elsewhere in the US at the same moments, in calm weather;
- seven real circuit-months for the carrier-credit claims.

**Rule:** [`bench/RULE-netintel-observed.md`](../../bench/RULE-netintel-observed.md). Every answer
key was frozen in `06d0f8b`, before any Telegraph purchase.

**Code:**
- [`integrations/netintel/atlas.py`](../../integrations/netintel/atlas.py): RIPE Atlas results
  converted to Statseeker values.
- [`integrations/netintel/observed.py`](../../integrations/netintel/observed.py): builds the scenarios.

**Raw records:**
- [`bench/out/netintel/observed1/`](../../bench/out/netintel/observed1/);
- the RIPE Atlas results themselves, in `integrations/netintel/observed_raw/`.

## What is real and what isn't

| Real (public, reproducible) | Fictional (stated) |
|---|---|
| Every outage: which probe stopped reaching the internet, from when, for how long (RIPE Atlas measurement 1001: every probe pings a DNS root server every 4 minutes) | Customer names; which site is a store, pharmacy, distribution centre or office |
| Weather: Telegraph's answers, and the Open-Meteo archive they are checked against | Revenue per hour; the carrier contract; the carrier's responses |
| Telegraph receipts and signal hashes: all 22 found on the node (`node-check.json`) | |

**The conversion rules** (`atlas.py`), turning probe results into Statseeker `cdt_device` 5-minute
values:
- **An interval with results** takes their loss.
- **No result for 10 minutes** is 100% loss.
- **No result from any reference probe either** is `None`, "not measured". RIPE Atlas itself had
  such a gap of about 24 hours from 13 Oct 2024 23:58 UTC. Counting it as downtime would have added
  a false day-long outage to every October circuit.

## The moments

| Scenario | Moment | Dark | Stayed up |
|---|---|---|---|
| Retail (#39) | 10 Oct 2024, 02:00 in Florida | 5 Tampa Bay stores and 2 Orlando stores (Milton); Los Angeles and San Jose together; a Chattanooga distribution centre; Duluth; Buffalo | 2 Tampa Bay stores, Chicago, Atlanta |
| Pharmacy (#40) | 8 Jul 2024, 13:00 in Houston | 5 Houston-area pharmacies (Beryl); San Jose and Morgan Hill together; a Las Vegas central-fill site; Frisco CO; a Cartersville GA office | 2 Houston pharmacies, Phoenix, Atlanta |

## Results

| | A: conventional | B: business impact | **C: business impact + Telegraph** |
|---|---|---|---|
| **#39 retail:** recovery queue exactly right | no | no | **yes** |
| **#40 pharmacy:** recovery queue exactly right | no | no | **yes** |
| Field teams sent into a hurricane (severe-weather incidents in the queue) | **3** (both Florida regions, Houston) | 3 | **0** |
| Central-fill site (patient safety) position in the pharmacy queue | 3rd | 1st | **1st** |
| Fulfilment centre (largest revenue) position in the retail queue | 4th | 1st | **1st** |
| **#41:** root causes correct | 0 of 11 | 8 of 11 | **11 of 11** |
| **#44:** credit claims decided correctly | 5 of 7 | 3 of 7 (4 for review) | **5 of 7** (2 for review) |
| Credit claimed wrongly | **$1,500** | $0 | $0 |
| Valid credit not yet secured | $0 | $1,500 | $1,500 (in review, not lost) |

**How each arm did:**
- **A, conventional:**
  - It ranks by how much is alarming, so the hurricane regions come first. The $30,000-an-hour
    fulfilment centre comes 4th.
  - It would claim $1,500 of credits for two hurricane outages the contract excludes.
  - Its 5 correct claims are the ones where "claim everything" happens to be right.
- **B, business impact without evidence:**
  - It ranks by impact, but it can't tell a hurricane from a carrier fault, so it keeps all three
    hurricane regions in the field queue.
  - It leaves every force-majeure dispute to a person.
- **C, with Telegraph:**
  - Verified severe weather moves Tampa Bay, Orlando and Houston to the **emergency path**: no
    dispatch into the storm, cellular failover, re-check after.
  - The two California blackouts happened in calm weather, so they stay in the queue as
    **regional outages** (carrier or power) and get a P1 with the carrier.
  - It settles both hurricane disputes for the customer (R1, R2).

### The three real cases worth reading

- **R3, Clearwater, Oct 2024: "Hurricane Milton and its aftermath."**
  - Of its 2,975 outage minutes, 1,825 started on 10 Oct, local time (storm, verified), and are excluded.
  - 1,145 started on 11 Oct, a calm day (verified "no significant weather"), so they count. That still
    leaves the month at 97.3%, which is worth $750.
  - It is in review only because of a 5-minute blip on 3 Oct, where Telegraph's answer was 4.3 °C off
    the archive.
- **R6 and R7, two lines in the same storm.**
  - A Clearwater line (probe 16103) stayed up all October, through Milton: no claim.
  - A Tampa line (probe 7199) also stayed up through Milton, but lost all traffic for 450 minutes
    on three other days (3, 8 and 29 Oct). That is 98.96%, $750 owed, though the carrier said "target met".
- **The West-coast blackouts.**
  - Two sites went dark together in calm weather, on both dates. Here "several sites at once" means a
    carrier or power fault, not weather.
  - Telegraph confirmed calm in Los Angeles and San Jose in October.
  - In July, its answers for San Jose and Morgan Hill failed the check (Morgan Hill: 20.0 °C against
    the archive's 37.5 °C). So the cause stood on the default "not verified as weather", which is
    right here, but not because of the evidence.

## Telegraph evidence

22 asks, **$0.32**. The escrow moved from $1.47 to $1.15. Miner 6204 answered every ask; each answer
came with a receipt and a signal hash, and all 22 signal hashes were found on the node.

| Check result | Count | Where |
|---|---|---|
| Verified severe | 8 | Tampa, Clearwater (9 and 10 Oct), Orlando; Houston, Pasadena, Spring, Conroe |
| Verified calm | 6 | Los Angeles, San Jose (Oct); Clearwater 11 Oct; Frisco 6, 29, 30 Jul |
| Contradicted: temperature more than 2 °C off | 7 | San Jose, Morgan Hill (Jul); Clearwater 3 Oct; Frisco 7, 8, 21, 31 Jul |
| Contradicted: severity | 1 | Frisco 19 Jul: "THUNDERSTORM; LIGHT RAIN" with 0.5 mm, read as severe |

**What the misses teach:**
- **Mountain sites.**
  - Four of the Frisco answers missed by 2.1 to 2.8 °C. Frisco is at 2,800 m, and the archive's grid
    cell averages lower ground.
  - On 8 Jul, the day that decides R4, Telegraph said "no significant weather", which agrees with the
    archive on what matters. Its temperature was 2.8 °C off, so R4 went to a person.
  - Like Seattle in the first run, the answer was right on the decisive fact and failed the check on
    a side fact.
- **"Thunderstorm" is not "severe".**
  - The checker treats storm words as severe. A summer thunderstorm with 0.5 mm is not severe under
    the contract.
  - The word list should only count words that mean the contract's thresholds (hurricane, tropical
    storm, high wind), or use the numbers.
- **Buying for 5-minute blips.**
  - Arm C asked about every outage day, including eight days with a single 5-minute outage that
    couldn't change any credit tier.
  - One of those (Clearwater, 3 Oct) is the only reason R3 is in review.
  - Asking only for outages that can change the decision would have cut 22 asks to 14.

**Post-hoc, not the score:** with both changes (no asks for immaterial blips, and a 3 °C tolerance
for mountain sites), arm C decides 7 of 7. The rule stays as frozen; these are the next changes,
made before the next run.

## Why it matters commercially

- **This ran on what really happened.** Real lines went dark in two hurricanes and in calm weather at
  the same moments. Conventional monitoring would have sent crews into two storms and left the
  biggest revenue loss in 4th place.
- **The cost of the evidence is small:** $0.32 for 22 checked, signed weather answers, against
  $1,500 of wrongly claimed credits blocked and $1,500 of owed credits found.
- **A Statseeker customer gets the same data shape.** This used RIPE Atlas because it is public. A
  customer points `StatseekerAPI` at their own server, and the engine is unchanged.

## Limits

- **A probe stands in for a site's line.** A probe can go quiet because of its own power or host. The
  hurricane outages fit the widely reported power and network losses, but each one's cause isn't
  known.
- **Measurement 1001 pings a DNS root server.** Total loss can come from beyond the access line
  (R7's outages show total loss while the probe kept reporting).
- **The business values and contract are ours,** so the queue keys follow from them. Which sites were
  dark, when, and the weather are real.
- **One miner (6204) answered every ask.**
