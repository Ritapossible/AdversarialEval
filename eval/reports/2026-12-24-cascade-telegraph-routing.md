# Cascade: questions routed through Telegraph (24 Dec 2026)

**What changed.** The Cascade app at [/cascade](https://adversarialeval.vercel.app/cascade) used to call
each Miner's own endpoint. Every question that has a registered Telegraph intent now goes to Telegraph,
whose ranking chooses the Miner:

```
browser -> POST /api/telegraph {intent, params}
        -> POST https://backend.telegraphprotocol.com/engine/ask
           {intent, params, maxBudgetUsd: 0.01, idempotencyKey}
```

The serverless function is [`site/api/telegraph.py`](../../site/api/telegraph.py), with 11 offline tests in
[`tests/test_telegraph_proxy.py`](../../tests/test_telegraph_proxy.py) (Telegraph faked, nothing paid).

| Intent | Cascade question |
|---|---|
| `CORPORATE_REGISTRY_LOOKUP_GENERAL` | Who is this organisation (legal entity, status)? |
| `SANCTIONS_SCREENING_MATCH_GENERAL` | Is it on a sanctions list? |
| `REGULATORY_FILING_MONITOR_GENERAL` | What has it filed with regulators in the period? |
| `EMAIL_SECURITY_GENERAL` | Does its domain publish a DMARC policy? |
| `VULNERABILITY_TRIAGE_GENERAL` | How severe is this CVE? (CVE tab) |

## Rules the function enforces

- **The request is checked before it is sent.** Params must match the intent's request fields as the
  node publishes them (`GET /engine/v1/intents/<id>`), so a request Telegraph would refuse costs nothing.
- **One Miner billed, never twice.** `maxBudgetUsd` and `idempotencyKey` are the two fields the official
  Telegraph MCP (2.4.4, `askAuto`) sends.
  - Without the cap Telegraph reserved **$10** of escrow per routed question and refused once less than
    $10 was free:
    `insufficient escrow for delivery: unbilled=7140000 μUSDC + price=10000000 μUSDC > balance=17000000 μUSDC`.
  - With the cap the reservation is one cent.
- **We never pay our own Miners.**
  - A Miner id of ours is never named.
  - Before a routed question, our Miner's rank on that intent is read from the node's public list
    (`GET /api/miners?intent=<id>`, cached 10 minutes). If ours ranks first, the question is not sent and
    the page asks our endpoint directly, unpaid.
  - An answer that still comes from one of ours is marked on its card.
- **Spending is capped.**
  - The same question within 15 minutes reuses the first answer and its receipt.
  - Questions are limited to 30 per visitor per minute and 500 paid questions per instance per day.
- **Failures are shown, not hidden.** If Telegraph refuses payment, the rest of that run asks the
  Miners' endpoints directly and each card says so. Questions with no matching intent (supplier links
  from Footing, shared providers, ownership from GLEIF Level 2) are asked directly and labelled that way.

## Live run

- Page: https://adversarialeval.vercel.app/cascade, commit `3242d7d`, 24 Dec 2026 about 08:55 UTC.
- Example: "Woolworths, seen from Coles".
- Function status (`GET /api/telegraph`): `"paid_by": "anjoman key"`.
- No browser errors.

| Question | Answered by (Telegraph's choice) | Rank | Receipt | Cost |
|---|---|---|---|---|
| Sanctions: Woolworths Group Limited | 6255 PREFLIGHT Infrastructure Signals | 1 | `0x33047df3…c92143` | $0.01 |
| Regulatory filings, last 24 months | 6623 US SEC EDGAR Regulatory Filings Monitor | 1 | `0xd2cf3240…b46705` | $0.01 |
| DMARC, `_dmarc.woolworths.com.au` | 6255 PREFLIGHT Infrastructure Signals | 1 | `0x6f49e1ff…68f41f` | $0.01 |
| Company register, Australia | 6229 Telegraph Sentinel Risk Intelligence | 3 | `0x0772e5a2eb142781f811226b158fff103b1b0aa87d2ccbf74a76a5c3039dc936` | $0.01 |
| CVE-2021-44228 (CVE tab) | 6183 TelegraphIntent | 1 | `0x2f8218fb…68aa12` | $0.01 |

None of the five answers came from one of our Miners.

Our own ranks when the guard read them:

| Our Miner | Intent | Rank |
|---|---|---|
| 6678 | `CORPORATE_REGISTRY_LOOKUP_GENERAL` | 6 |
| 6677 | `SANCTIONS_SCREENING_MATCH_GENERAL` | 16 |
| 6758 | `REGULATORY_FILING_MONITOR_GENERAL` | 15 |
| 6494 | `EMAIL_SECURITY_GENERAL` | unranked |
| 6493 | `VULNERABILITY_TRIAGE_GENERAL` | 10 |

So every question was routed.

## A mistake, recorded

- At 07:45 UTC, while checking the reply format, one paid ask was sent by hand to our own Miner 6493
  (`POST /engine/ask/6493`, CVE-2021-44228).
- It cost $0.01 test USDC, with receipt
  `0xc1c55ecde085903c8afed679f128134965ac5b2de2b3ba5d7e322639070188db`, epoch 263.
- It is not demand and should not be counted.
- The proxy now refuses to name any of our Miners, so the page cannot repeat it.
