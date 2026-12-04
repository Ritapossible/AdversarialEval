# Rule: security operations alert triage on real indicators (use case #33; frozen 4 Dec 2026, before any purchase)

**The question:** when a SOC alert carries an indicator (a URL, a file hash, a TLS host), how should it
be decided, so that real threats are acted on and false alarms are closed?

The options compared:
- escalate everything;
- let an AI analyst decide alone;
- give the analyst one bought threat-intelligence answer;
- require two independent operators to agree.

## Data: 20 real indicators

Built by `integrations/soc/build_alerts.py`, frozen in `integrations/soc/data/alerts.json`.

| Kind | Malicious (GENUINE) | Benign (FALSE_ALARM) | Truth source |
|---|---|---|---|
| URL | 5 live phishing URLs | 5 popular sites (Tranco ranks 1,000 to 5,000) | OpenPhish public feed, read 4 Dec; Tranco list JZYLY |
| File hash (SHA-256) | 3 samples from ESET investigations (Turla, TeleBots, Stantinko) | 3 official installers (Node.js 22.11.0 x2, Go 1.23.3) | ESET malware-ioc (BSD); vendors' own checksum lists |
| TLS host | expired.badssl.com, self-signed.badssl.com | github.com, www.python.org | badssl.com's documented test hosts; major public sites |

- **Real:** the indicators and their truth.
- **Ours:** only the one-line alert wording around each indicator (a proxy, EDR or TLS-inspection
  alert).
- **Keys:** a malicious indicator is GENUINE; a benign one is FALSE_ALARM.

## The four ways

| Way | How it decides |
|---|---|
| **Conventional** | Escalates every alert as GENUINE. |
| **Analyst alone** | NVIDIA Nemotron 3 Ultra (`nvidia/nemotron-3-ultra-550b-a55b`, temperature 0, reasoning off) reads the alert and decides GENUINE, FALSE_ALARM or INCOMPLETE. |
| **Analyst + one answer** | The same analyst, given the answer bought from the ranked route. URLs use `THREAT_INTELLIGENCE_INDICATOR` (`malicious`), hashes `MALWARE_DETECTION_HASH` (`malicious`), hosts `SSL_VERIFICATION_CERT` (`certificate_valid`). |
| **Two operators** | The ranked answer, plus a second answer from a miner run by a **different operator** (fee address, read from the node's miner list at run time). The second opinion is the first miner in a frozen list whose operator differs: URL 6229, 6121, 5157, 6255, 6170; hash 4446, 6121, 6183, 6255; cert 6232, 6126, 6292, 6220. If both answers carry the field and agree, the rule decides. Otherwise the alert is INCOMPLETE and goes to a person. |

**Spend:** at most 40 asks, capped at $0.65. Every answer is logged as it arrives and never bought
twice.

## Scored

**For each way:**
- correct decisions, out of 20;
- **missed threats** (FALSE_ALARM on a GENUINE alert: the worst error);
- false escalations;
- alerts sent to a person.

INCOMPLETE is counted as sent to a person, not as wrong.

**For Telegraph:** every answer's miner and operator, whether it was right, wrong or unusable against
the truth, the cost, and the receipts and signal hashes. All are checked on the node afterwards.

## Limits stated in advance

- **20 alerts** is a small set.
- **Fresh phishing URLs are hard on purpose.** New URLs may not be in any provider's data yet, which
  is the realistic case.
- **"Benign" for Tranco sites means a popular site,** not a guarantee.
- **badssl hosts are test hosts,** and providers may know them.
- **Hunyuan is not used.** The Tencent group asks for it, but no Hunyuan key is available here, so the
  analyst is NVIDIA Nemotron.

## Amendment 1 (4 Dec 2026, before any of its purchases): the first opinion is a named miner

**Why:** the ranked route can't be used.
- **Run 1:** Anjoman refused every ranked ask while the escrow held $0.71 ("this call costs $5.000000").
- **Run 2:** after a top-up to $5.70, the escrow's own record showed $0.36 unbilled and $5.34
  effective. But the ranked route's delivery check refused all 20 asks with "insufficient escrow for
  delivery: unbilled=6660000 μUSDC + price=5000000 μUSDC > balance=7000000 μUSDC".
- The errors are kept in `bench/out/soc/run2/answers.ndjson`.

**The change:** the first opinion is asked of a named miner instead of the ranked route, from a frozen
list per kind:
- URL and hash: 6121 TxLens;
- certificate: 6126 LiveCert.

**Unchanged:** the second opinion is still the first miner on its frozen list whose operator (fee
address) differs from the first opinion's operator, so the two opinions never share an operator. The
four ways, the keys and the scoring are all as frozen. "Analyst + one answer"
now means one named answer.

The scored run is run 3 (`bench/out/soc/run3/`). It reuses the second-opinion answers already bought,
where the rule picks the same miner.
