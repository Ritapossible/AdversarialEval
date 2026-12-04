# Security operations alert triage on real indicators (Tencent use case #33; 4 Dec 2026)

**The question:** when a security alert carries an indicator (a URL, a file hash, a TLS host), what
decides it best?
- escalating everything;
- an AI analyst alone;
- the analyst with one bought threat-intelligence answer;
- two independent operators that must agree.

**Rule:** [`bench/RULE-soc.md`](../../bench/RULE-soc.md), frozen in `1773dfc` before any purchase.
**Amendment 1** (`c63a3e7`, wording corrected in `094e8e3`) was committed before any of its purchases.

**Code:** [`integrations/soc/`](../../integrations/soc/).

**Raw records:**
- [`bench/out/soc/run3/`](../../bench/out/soc/run3/) (scored);
- `run1/` and `run2/`, where Anjoman refused the ranked route (see below).

## Data: 20 real indicators, each with independent truth

| Kind | Malicious (GENUINE) | Benign (FALSE_ALARM) | Truth source |
|---|---|---|---|
| URL | 5 live phishing URLs | 5 popular sites (Tranco ranks 1,000 to 5,000) | OpenPhish's public feed, 4 Dec; Tranco |
| File hash | 3 malware samples from ESET investigations (Turla, TeleBots, Stantinko) | 3 official installers (Node.js, Go) | ESET's malware-ioc repository; vendors' checksum lists |
| TLS host | expired.badssl.com, self-signed.badssl.com | github.com, www.python.org | badssl's documented test hosts |

Only the one-line alert wording is ours.

## Results (run 3)

| Way | Correct | **Missed threats** | False escalations | To a person |
|---|---:|---:|---:|---:|
| Escalate everything | 10 / 20 | 0 | 10 | 0 |
| Analyst alone (NVIDIA Nemotron 3 Ultra) | 3 / 20 | 2 | 0 | 15 |
| **Analyst + one Telegraph answer** | **10 / 20** | 2 | **0** | 8 |
| Two operators must agree | 9 / 20 | **4** | 0 | 7 |

**By kind:**

| | Analyst alone | Analyst + one answer | Two operators |
|---|---|---|---|
| **Malware hashes** (3 malicious, 3 clean) | all 6 to a person | **3 of 3 malware caught**; clean files to a person | all 6 to a person |
| **Phishing URLs** (5 phishing, 5 benign) | 1 caught, 4 to a person; 2 benign closed | 1 caught, 4 to a person; **4 benign closed** | **4 phishing wrongly closed**; 5 benign closed |
| **Certificates** (2 broken, 2 valid) | **2 broken closed as safe** | **2 broken closed as safe** | **all 4 right** |

## What it shows

**1. Agreement between two operators is not protection when both share a blind spot.**
- On four live phishing URLs, TxLens and Telegraph Sentinel, which are different operators, **both**
  said "not malicious". So the two-operator rule closed 4 real threats.
- Fresh phishing pages are hours old and in nobody's blocklist yet. Two feeds that both lag agree with
  each other, and agree wrongly.
- **The lesson:** independence of operators doesn't mean independence of data. For fresh URLs, "not
  in any list" must not mean "safe".

**2. One good specialist answer helps a lot, where specialists have the data.**
- TxLens flagged **all 3** real malware samples. With that answer, the analyst caught all 3; alone, it
  sent all 6 hashes to a person.
- It also closed 4 of 5 benign URLs correctly, with no false escalation.

**3. The analyst overrode correct evidence on certificates.**
- LiveCert and CertCheck were right on all 4 hosts.
- But Nemotron closed both deliberately broken badssl certificates as false alarms, even when given
  LiveCert's "invalid" answer. It reasoned that badssl.com is a known test site.
- That is fair real-world judgement, but it contradicts the alert. The two-operator rule, which doesn't
  reason about the hostname, got all 4 right. This limit was stated in the frozen rule.

**4. "Unknown" is honest, and expensive.**
- GuardWire answered "no record; unknown" for all 6 hashes, malware and clean alike. That is better
  than a wrong answer, but under the two-operator rule it sent every hash to a person.

## Telegraph answers, by operator

| Miner (operator) | Kind | Right | Wrong | Unusable |
|---|---|---:|---:|---:|
| 6121 TxLens (`0x6f47…`) | URLs, hashes | 9 | **4** (all fresh phishing called safe) | 3 (clean hashes: "no threats detected", no yes/no field) |
| 6229 Telegraph Sentinel (`0x6811…`) | URLs | 5 (the benign sites) | **5** (all phishing called safe) | 0 |
| 4446 GuardWire (`0x8b22…`) | hashes | 0 | 0 | 6 ("unknown") |
| 6126 LiveCert (`0xdad2…`) | certificates | 4 | 0 | 0 |
| 6232 CertCheck (`0xd90d…`) | certificates | 4 | 0 | 0 |

40 answers, **$0.40**. The escrow moved from $5.34 to $5.14. Receipts and signal hashes are in
`answers.ndjson`.

**The URL intent's operator concentration** (from the node's miner list): 11 of its 23 miners belong
to one operator, and several are hard-wired to a single indicator ("OTX IP 8.8.8.8").

## Why runs 1 and 2 are not scored

The frozen rule used Anjoman's ranked route for the first opinion. It refused every ranked ask:
- **Run 1:** "this call costs $5.000000", against an escrow of $0.71.
- **Run 2:** after a top-up, "insufficient escrow for delivery: unbilled=6660000 μUSDC + price=5000000
  μUSDC > balance=7000000 μUSDC". That was while the escrow's own record showed $0.36 unbilled and
  $5.34 effective.

Amendment 1 moved the first opinion to named miners, before any of its purchases. Runs 1 and 2 bought
only the 20 named second opinions, which run 3 reuses.

## What a SOC should take from this

- **Buy evidence per indicator type, from the specialists that have the data:** certificate checkers
  for TLS, a malware-hash specialist for files.
- **Treat "not listed" on a fresh URL as unknown, not safe.** That is the gap every operator here
  shares.
- **Let rules, not the model's opinion of a hostname, decide when the evidence is clear.**
- **Check how independent the data is,** not just the operators. Two feeds can share the same lag.

## Mind review (`mind/evidence/2026-12-04-four-use-cases.mind.json`)

The Dependency.Guard Mind reviewed this with no new purchases.

**Its arithmetic doubt resolves.** For "analyst + one answer":
- the 8 sent to a person were 4 phishing URLs, 1 benign URL and 3 clean hashes;
- the 2 missed threats were the two badssl certificates;
- so 10 + 8 + 2 = 20.

That means the analyst escalated 4 of the 10 threats (all 3 malware samples and 1 phishing URL). The
bought answers mostly bought **decisions in place of referrals**, plus the malware catches.

**It accepts** the certificate result as the cleanest single failure, and rejects "10 of 20" as an
accuracy headline: it is largely a referral rate.

**It would freeze next:**
- a "not listed" verdict resolves to UNKNOWN, never SAFE;
- a safety verdict needs a positive record naming the host, or a fetch of the content;
- count feeds, not operators, and require each answer to name its upstream;
- a certificate specialist's "invalid" outranks the analyst's "test site".

## Limits

- **20 alerts** is a small set.
- **Fresh phishing URLs are hard by design.** That is the realistic case, but it favours escalating
  everything.
- **"Benign" Tranco sites are popular, not certified.**
- **badssl hosts are test hosts,** and the analyst recognised them.
- **Tencent Hunyuan isn't the analyst here.** NVIDIA Nemotron is; Hunyuan was tested through Telegraph
  in use case #31.
