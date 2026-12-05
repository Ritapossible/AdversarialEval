# Rule: predictive network reliability and capacity planning on real RIPE Atlas data (Statseeker use cases #42 and #43; frozen 5 Dec 2026, before any outcome is computed)

The Statseeker work so far covered recovery, root cause and SLA credits (#39, #40, #41, #44). These two
add the forward-looking questions a network team for thousands of sites asks:
- **#42:** where will the next outages be?
- **#43:** which links should get the upgrade budget?

## Data: real, public RIPE Atlas measurements

**The sites:** the 1,877 US RIPE Atlas probes connected throughout June to December 2025 (first
connected before 1 Jun 2025, last connected after 31 Dec 2025). Each probe stands in for one site's line.

**#42:** built-in measurement **7000** (connection events). Every disconnect and reconnect of every
probe, with the network (ASN) it connects from.
- Fetched by `integrations/netintel/atlas_events.py`.
- An outage is a disconnect until the next connect.

**#43:** built-in measurement **1001** (ping to a DNS root server every 4 minutes).
- 400 of those sites, drawn with `random.Random(43)`.
- 1 to 14 Oct 2025, and 1 to 14 Nov 2025.

Nothing is simulated. What is ours: the thresholds, the budget, and calling each probe a site.

## #42 Predictive reliability

**The question:** on day T, for every site connected at T, will it have an outage of an hour or more in
the next 30 days?

| | Cut-off T | History used | Outcome |
|---|---|---|---|
| Training | 1 Sep 2025 | 1 Jun to 31 Aug | outages in September |
| **Test** | **1 Dec 2025** | 1 Sep to 30 Nov | outages in December |

**Features** (`integrations/netintel/reliability.py`), from the 90 days before T only:
- outages of an hour or more in the last 30 and 90 days;
- hours offline;
- short drops (under 10 minutes) in the last 30 days;
- days since the last outage of an hour or more;
- the carrier's (ASN's) share of sites with such an outage.

**Policies at the test cut-off.** The budget is backup links for 5% of sites.

| Policy | Flags |
|---|---|
| Recent-outage rule | every site with an outage of an hour or more in the last 30 days |
| Recent-outage rule, capped at 5% | the same, most outages first, up to the budget |
| **Learned risk, top 5%** | logistic regression fitted on the training cut-off only (the NumPy model used for #26) |
| Random 5% | the expected result of choosing blindly |

**Scored on December's real outages:**
- precision (flagged sites that had an outage);
- the share of all sites with an outage that were flagged;
- **the share of December's outage hours at flagged sites:** the downtime a backup link would have
  covered;
- for the learned policy, the median lead time to the first outage.

## #43 Capacity and capital allocation

**The signal:** a link short of capacity shows busy-hour queueing. Its round-trip time rises in the
local evening and falls at night. High latency on its own usually just means distance.

**Per site and day, in local time** (UTC offset from longitude, `integrations/netintel/capacity.py`):
- **inflation** = median RTT 19:00 to 23:00, minus median RTT 03:00 to 06:00;
- a site is **congested** in a period when its median daily inflation is **10 ms or more**, over at
  least 7 days with both windows measured.

**Budget:** upgrades for 5% of sites (20 of 400), chosen from October's data.

| Policy | Upgrades |
|---|---|
| Highest average latency (conventional) | the 20 sites with the highest median RTT in October |
| **Highest busy-hour inflation** | the 20 sites with the highest October inflation |

**Scored on November's real measurements:**
- precision (chosen sites still congested in November);
- the share of November's congested sites addressed;
- how many congested sites persisted from October to November.

## Telegraph

None is used, because there is no fitting intent. `SERVER_UPTIME_MONITOR_GENERAL` has 24 miners but
no request or response format (`ready: false`, read 5 Dec 2026). The report states this as a gap.

## Limits stated in advance

- **A probe is a stand-in for a site's line.** A disconnect can also be the probe's own power or reboot.
- **Measurement 1001 pings one root-server target.** Busy-hour inflation can come from anywhere on the
  path, not only the access link.
- **The US only, one test month for #42, two two-week windows for #43.**
- **Local time comes from longitude,** without daylight-saving adjustment.
