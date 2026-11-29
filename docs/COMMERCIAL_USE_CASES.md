# Commercial use cases (from Ahmed, 29 Nov 2026)

Ahmed has opened a Commercial Use Cases thread on Discord with 21 opportunities across Tencent,
ByteDance, Virtuals, Visa, Monad, NVIDIA, OpenClaw and Hermes. Some of these companies are already
talking with the organizers, who plan to show builders' products to them.

**Priority from the organizers:** Tencent, ByteDance and Virtuals first.

**What he asked for:**
- separate products, each with its own commercial purpose;
- reuse existing components, with no need to start from scratch;
- one app can cover several use cases;
- Miners and Evaluators builders should also build apps and agents, or collaborate;
- post what we take on in the thread, and tag him if blocked.

## Recommended for us (Ahmed's DM, 29 Nov)

He'd "particularly encourage" these four, given our experience:

| # | Company | Title and brief | Status |
|---|---|---|---|
| 05 | ByteDance | _details to get_ | not started |
| 14 | Monad | _details to get_ | not started |
| 16 | NVIDIA | _details to get_ | not started |
| 17 | NVIDIA | _details to get_ | not started |

His DM also listed: #04 to #06 ByteDance, #10 and #11 Visa, #13 to #15 Monad, #16 and #17 NVIDIA.
We replied on 29 Nov asking for each one's problem, first version, deadline and reward, and contact.

## Tencent (priority company; details as posted)

**01. Enterprise Decision Assurance.** Build a Hunyuan-powered enterprise agent that independently
investigates suppliers, investments, contracts and counterparties before businesses make important
financial or operational decisions. Use Telegraph to obtain specialist intelligence, cross-check
evidence, identify material risks and investigate missing information. Demonstrate a real business
decision where the intelligence materially changes the outcome.

**02. Continuous Enterprise Intelligence.** Build an agent that continuously monitors competitors,
suppliers, customers, regulations and market developments for a business. Whenever something
significant happens, investigate it through Telegraph, assess its implications and deliver
evidence-backed recommendations. Think of something Tencent Cloud could offer its enterprise
customers as an ongoing intelligence service.

**03. Independent Enterprise Agent Verification.** Build a reusable verification capability for
agents developed using Tencent Cloud ADP or Hunyuan. Independently assess whether an agent has
correctly and completely fulfilled its assigned task, verify consequential claims, identify missing
information and obtain additional intelligence where necessary. Demonstrate this across several
different enterprise tasks.

**Early fit (not decided):** #03 is closest to what we already have. Dependency.Guard already
checks a paid or model-written answer against public sources before anyone acts on it, and the
Qwen code test does the same for an agent's work. #01 could reuse the same check for
counterparty and contract claims.

## Next

1. Finish the MiniCheck adapter registration (`eval/RULE-minicheck-registration.md`).
2. Get the details for #05, #14, #16 and #17, then choose, and claim them in the thread.
3. Final submission by Dec 1, 23:59 UTC.
