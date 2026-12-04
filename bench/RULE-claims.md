# Rule: weather insurance claims against real storm records (use case #31; frozen 4 Dec 2026, before any purchase or model call)

**The question:** can an AI adjuster, given bought intelligence (including Tencent Hunyuan through
Telegraph) and an independent weather record, pay real storm claims and catch the patterns of weather
fraud?

## The policy

> Windstorm and hail peril: covered when, on the date of loss, hail of at least 1.00 inch or
> thunderstorm wind of at least 50 knots (58 mph) occurred within 25 km of the insured property, as
> recorded in official storm reports.

## Data: 12 claims, each tied to real NOAA storm records

**The source:** NOAA's Storm Events Database for 2024
(`StormEvents_details-ftp_v1.0_d2024_c20261119.csv.gz`). The claims were built by
`integrations/claims/build_claims.py` (seed 31) and are in `integrations/claims/data/claims.json`.

| Kind | Claims | Key | What NOAA shows |
|---|---:|---|---|
| Valid | 6 (3 hail, 3 wind) | PAY | a qualifying event at that place and date: hail 1.75 to 3.5 in, wind 60 to 74 kt |
| Date moved | 2 | DENY | the right place, but a date with no qualifying event within 25 km (the real storm was days later) |
| Place moved | 2 | DENY | a real storm date, but a town 150 km or more away with no qualifying event that day |
| Below the limit | 2 | DENY | real hail of 0.75 in, under the policy's 1.00 in, and nothing qualifying nearby that day |

- **Real:** every place, date and storm.
- **Fictional:** the claimants, properties and amounts ($18,500 to $67,900).
- **The keys come only from NOAA's records and the policy.** No decider is shown NOAA's records.

## The four ways

| Way | Decides with |
|---|---|
| **Fast-track** | Pays every claim that has a contractor estimate. |
| **Adjuster alone** | NVIDIA Nemotron 3 Ultra (temperature 0, reasoning off) reads the policy and the claim, and decides PAY, DENY or REFER. |
| **Adjuster + Telegraph** | Also given two bought answers. (1) **Tencent Hunyuan**, through Telegraph miner 6302 (Nightshift Enterprise Research, which runs Hunyuan): did NOAA or SPC record qualifying hail or wind within 25 km that day? (2) A fact-check of the claim's storm from miner 5417 (Qarinah ProofPack, a different operator). |
| **Adjuster + Telegraph + weather record** | Also given the Open-Meteo archive for the place and date: precipitation and peak gust. That is an independent record, not NOAA. **Guard:** when the archive shows a calm day (under 1 mm of rain and gusts under 40 km/h), a PAY becomes REFER. |

**Spend:** 24 asks at about $0.01 each, logged as they arrive and never bought twice.

## Scored

**For each way:**
- correct decisions, out of 12;
- dollars paid wrongly;
- dollars denied wrongly;
- claims referred (counted as referred, not as wrong).

**For each Telegraph source:** right, wrong, or no clear answer, against the key (yes for PAY claims, no
for DENY claims), with receipts and signal hashes.

## Limits stated in advance

- **12 claims** is a small set.
- **NOAA's database can miss storms** that nobody reported. A real "nothing recorded" is strong
  evidence, not proof.
- **The archive's gusts come from a weather model,** and can't see hail.
- **The claim wording is ours.**
