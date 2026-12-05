# Predictive network reliability and capacity planning on real RIPE Atlas data (Statseeker use cases #42 and #43; 5 Dec 2026)

The earlier Statseeker work covered recovery, root cause and SLA credits (#39, #40, #41, #44). These two
answer the forward-looking questions a network team running thousands of sites asks:
- **#42:** where will the next outages be?
- **#43:** which links should get the upgrade budget?

**Rule:** [`bench/RULE-reliability-capacity.md`](../../bench/RULE-reliability-capacity.md), frozen in
`7617412` before any outcome was computed.

**Code:** [`integrations/netintel/`](../../integrations/netintel/) (`atlas_events.py`,
`reliability.py`, `capacity.py`).

**Data:** [`integrations/netintel/data/reliability/`](../../integrations/netintel/data/reliability/).

**Results:**
[`bench/out/reliability-capacity/run1/`](../../bench/out/reliability-capacity/run1/).

## Data: real and public

**Sites:** the 1,877 US RIPE Atlas probes connected throughout June to December 2025. Each one stands
in for one site's line.

**#42:** every real disconnect and reconnect of those probes, with the network (ASN) each connects
from. That is RIPE Atlas built-in measurement 7000: 744,783 events over seven months.

**#43:** about 3.5 million real pings (measurement 1001, every 4 minutes) from 400 of the sites, drawn
with a fixed seed. They cover 1 to 14 Oct and 1 to 14 Nov 2025.

Nothing is simulated.

## #42 Predictive reliability: where will the next outage be?

**The setup:**
- On **1 Dec 2025**, 1,740 sites were connected.
- During December, **18.5%** of them had an outage of an hour or more, 22,943 offline hours in all.
- The budget: backup links (cellular or a second carrier) for **5% of sites (87)**, chosen on 1 Dec
  from the previous 90 days only.
- The learned model was fitted on 1 Sep 2025 against September's outages.

| Policy (on 1 Dec) | Sites flagged | Had an outage in December | Share of December's outage hours at flagged sites |
|---|---:|---:|---:|
| Random 5% (expected) | 87 | 18.5% | 5% |
| Recent-outage rule, capped at 5% | 87 | 35.6% | 8.5% |
| **Learned risk, top 5%** | 87 | **39.1%** | **14.5%** |
| Recent-outage rule, everything it flags | 249 | 34.9% | 27.4% |

**What it shows:**
- **The learned model's 87 sites accounted for 14.5% of all December downtime: 2.9 times random, and
  1.7 times the conventional rule** at the same budget.
- It flagged sites with a median of **10.5 days' warning** before their first outage.
- **The strongest signal is the carrier, not the site.**
  - The carrier's own outage rate (ASN, across all its sites) gets by far the largest weight in the
    model (2.13, against 0.5 or less for everything else).
  - Sites on an unreliable carrier fail together. That is the shared-fate risk Statseeker customers
    pay to see.
- **The recent-outage rule is not useless,** but it can't be budgeted. Uncapped, it flags 249 sites
  (14%); capped at 5%, it covers about half the downtime the learned ranking does.

**Commercially:**
- For a retailer or pharmacy chain with thousands of sites, backup links for 5% of them, placed by this
  ranking, would have covered **one seventh of next month's downtime**.
- They would get **about a week and a half of warning**.

## #43 Capacity planning: which links need the upgrade budget?

**The signal:** a link short of capacity shows busy-hour queueing. Its latency rises in the local
evening (19:00 to 23:00) against the night (03:00 to 06:00). The frozen bar for "congested" is a
median evening inflation of 10 ms or more.

| | October | November |
|---|---:|---:|
| Sites measured (7+ days with both windows) | 341 | 342 |
| **Congested at the frozen 10 ms bar** | **1** | **1** (a different site) |
| Median site's evening inflation | 0.02 ms | 0.03 ms |
| 99th percentile | 2.9 ms | 5.8 ms |

**The honest result: there was almost nothing to upgrade.**
- At these US sites, in these weeks, busy-hour congestion toward the nearest DNS root instance was
  essentially absent.
- With only one congested site per month (and not the same one), neither policy can be scored
  meaningfully: both get 0 of 20 at the frozen bar.

**What still shows clearly:**
- **Average latency is the wrong guide.** The conventional pick (highest average RTT) chose sites with
  a median latency of **210 ms**: far from the server, not congested. Their median evening inflation
  was 0.1 ms. Spending the upgrade budget there would have bought nothing.
- **Busy-hour inflation is the right signal, but it was weak and didn't persist.** Inflation in
  October barely predicted November (correlation 0.12).
- **Post-hoc, not the score:** at a 3 ms bar, 5 of the 20 inflation-picked sites were still inflated
  in November. Of the 19 latency-picked sites measured in November, none were.

**Commercially:**
- A capacity product should not spend capital on high-latency sites. It should rank by busy-hour
  inflation, and act only on inflation that **persists**.
- This data shows that at most sites there is none. Real congestion lives on specific links (busy
  stores, distribution centres, data-centre uplinks), which interface counters show better than pings
  to the internet.
- A Statseeker deployment would run the same method on its own `cdt_port` utilisation, with
  `RxUtil` and `TxUtil` in place of latency.

## Telegraph

None was used, because there is no fitting intent. `SERVER_UPTIME_MONITOR_GENERAL` has 24 miners but
no request or response format (`ready: false`, read 5 Dec 2026). A miner selling verified site uptime
or carrier incident history would be a direct input to #42's strongest feature.

## Mind review (`mind/evidence/2026-12-05-reliability-capacity.mind.json`)

The Dependency.Guard Mind reviewed this with no new purchases.

**#42: it stands behind the ranking.** Fitted in September, applied to December, features from the prior
90 days only, rule frozen first. That is out of time, at matched budget, with no leakage. In money terms:
- each backup link placed by the model covered **38 outage hours**, against 22 for the conventional rule
  and 13 at random;
- so a link pays if it costs less than 38 hours of that site's downtime.

**Two of its doubts, checked against the data (post-hoc, descriptive; the scores are unchanged):**

**Carrier concentration.** The 87 flagged sites sit on 16 carriers, but **39 are on one carrier
(AS7922)**. Of the 34 that really failed, 16 were on that carrier.
- The model is partly a carrier-risk model.
- A backup link must use a different carrier, or it buys nothing.

**Lead time.** For the 34 sites that failed, the first outage came **0.2 to 27 days** after the flag:
- the middle half between 2.4 and 17 days;
- **12 of the 34 within a week**.

So the ranking supports fast measures (cellular failover, a carrier ticket, a spare on site), not new
installations that take weeks.

**Also noted:**
- **The 137 sites not connected on 1 Dec are outside both the budget and the base rate.** They are
  plausibly the flakiest lines.
- **December is a closed month,** measured to 31 Dec.

**#43: it accepts "almost nothing to upgrade"** (incidence 0.29%, a different site each month,
correlation 0.12) and "average latency measures distance, not congestion".

**It rejects any claim about the inflation ranking.** With one positive in the population, both
policies score zero by construction, so the 3 ms comparison is a hypothesis for the next frozen rule,
not a finding.

**For the next rule, it asks for:** a bar relative to each site's own baseline, not an absolute 10 ms.

**One misreading:** it assumed the busy-hour windows were in UTC. They are each site's local time,
from its longitude. Daylight saving is not adjusted, as stated in the limits.

## Limits

- **A probe stands in for a site's line.** A disconnect can also be the probe's own power or reboot.
- **#42 has one test month.** Its lift should be confirmed over more months and outside the US.
- **#43 measures latency to one anycast target.** Congestion elsewhere on the path, or on links no
  probe uses, is invisible. Its two-week windows are short.
- **Local time comes from longitude,** without daylight-saving adjustment.
