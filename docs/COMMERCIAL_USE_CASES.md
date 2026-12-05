# Commercial use cases (from Ahmed, 29 Nov 2026)

Ahmed opened a Commercial Use Cases thread on Discord with 21 opportunities across Tencent,
ByteDance, Virtuals, Visa, Monad, NVIDIA, OpenClaw and Hermes. The organizers are already in
discussions with some of these companies and want to show builders' products to them.

- **Priority (organizers):** Tencent, ByteDance and Virtuals.
- **Recommended for us (Ahmed's DM, 29 Nov):** #05, #14, #16 and #17, "given your experience".
- **Order:** finish current use cases first (ours: Alibaba, Solana, Animoca Minds), then pick up
  unclaimed ones here.
- It is part of Season II, under the existing tracks, prizes and rules.

## Our four recommended use cases

| # | Company | Use case | Status |
|---|---|---|---|
| 05 | ByteDance | Independent Creative Quality Assurance | **done 29 Nov:** Seedream ads read by NVIDIA Nemotron VL, checked against the brief, claims through Telegraph, decided by the Mind ([report](../eval/reports/2026-11-29-creative-qa.md)) |
| 07 | Virtuals | Telegraph Intelligence Marketplace for ACP | **done 30 Nov:** an ACP seller ("Telegraph Intel") sells Telegraph security answers checked against OSV; a buyer agent completes a job only when it reproduces the decision itself. 5 real ACP jobs on Base mainnet: 3 completed and paid, 2 FLAGs rejected and refunded, all reconciled on Base ([report](../eval/reports/2026-11-30-acp-virtuals.md)) |
| 13 | Monad | Telegraph x402 Settlement Integration | **done 30 Nov:** the Monad gateway (`/api/monad`) takes x402 v2 USDC on Monad testnet and settles only for an answer the free check verified; three of our apps (a buyer script, the Telegraph Guard MCP tool, the Dependency.Guard connector) pay through it with one reusable client; 9 charged answers and every free FLAG confirmed on Monad ([report](../eval/reports/2026-11-30-monad-gateway.md)) |
| 14 | Monad | Autonomous Financial Intelligence | payment path built (see #13); the DeFi agent is not built |
| 16 | NVIDIA | NVIDIA-Powered Specialist Miners | **done 29 Nov:** Nemotron Security Reviewer, registered as miner 6231 and active; paid asks answered ([report](../eval/reports/2026-11-29-miner-registration.md)) |
| 17 | NVIDIA | Performance-Based Intelligence Distribution | **done 29 Nov:** 33 of 36 on the 46-case benchmark against 83% for the best existing miner, same grader ([report](../eval/reports/2026-11-29-nemotron-miner.md)) |

## Built 29 Nov (one product, five use cases)

| # | Use case | What we built | Evidence |
|---|---|---|---|
| 05 | Independent Creative Quality Assurance (ByteDance) | 11 Seedream ads: loose briefs invented 9 unapproved lines and a $89,99 price, all caught; fix loop; the Mind decided, one usable ad per brief | [creative QA](../eval/reports/2026-11-29-creative-qa.md) |
| 16 | NVIDIA-Powered Specialist Miners | Nemotron Security Reviewer: NVIDIA Nemotron grounded in OSV, registered on Telegraph (6231) | [registration](../eval/reports/2026-11-29-miner-registration.md), [Mind run](../eval/reports/2026-11-29-mind-with-nemotron-miner.md) |
| 17 | Performance-Based Distribution | Measured against the network's miners on the same 46 cases and grader: 92% vs 83%, 1.2 s vs 9.1 s | [benchmark](../eval/reports/2026-11-29-nemotron-miner.md) |
| 18 | Commercialisation of Specialist Models | The small Nemotron 3.5 Bolt tied the 550B Nemotron 3 Ultra (33 of 36) at an eighth of the time | [benchmark](../eval/reports/2026-11-29-nemotron-miner.md) |
| 19 | Native Telegraph Integration (OpenClaw, Hermes) | Telegraph Guard MCP server, `telegraph-verify` skill (GitHub and `/.well-known/skills`), `--print-config` | [integration](../integrations/telegraph_guard/README.md) |
| 20 | Independent Agent Task Verification | A Nemotron agent on 8 real tasks: 3 unsafe installs without the tools, 8 of 8 with them, $0.08 | [agent tasks](../eval/reports/2026-11-29-agent-tasks.md) |

Video: [An NVIDIA miner, and a check any agent can install](https://adversarialeval.vercel.app/videos#nvidia-telegraph-guard) (2:08).

### First read of fit (not decided; to check before claiming)

- **#17: strongest fit.** We already measured miners by independent accuracy: 3,680 paid calls,
  the best miner right 83% of the time against 67% for a free lookup, while the default route
  followed rank 1. What's new: NVIDIA-powered providers competing on the same tasks.
- **#16: good fit.** It asks for "independent evaluation material", which is our Evaluators work
  (264 public pairs, the paid benchmark). What's new: a miner running an NVIDIA model or inference
  service, which we haven't built (our miner was marked not pursued). It needs NVIDIA access.
- **#14: partial fit.** We have x402 payments on Solana and verified market resolution. What's new:
  DeFi data (rates, liquidity, protocol risk) and settlement on Monad. Check that Telegraph's x402
  supports Monad first.
- **#05: weakest fit.** Our checks are text-only. It needs image and video evaluation (product
  appearance, text in images, visual continuity). What carries over: checking output against the
  customer's original requirements, and measuring rejections and cost.
- **Also close to what we have** (not recommended to us, listed for reference): #03 (Tencent agent
  verification), #08 (ACP job evaluation), #12 (verified procurement), #20 (agent task
  verification). Each is "check the answer before acting on it", which is Dependency.Guard.

## What the organizers are looking for (as posted)

Across all these use cases:
- Actual working functionality using the relevant ecosystem.
- Real intelligence consumption through Telegraph, with receipts.
- Independently sourced evidence and measurable results.
- A clear commercial purpose: who would use it, why they would pay and how it could generate
  recurring revenue.
- A repository, walkthrough video, actual results and a live demonstration where applicable.
- Applications listed on Anjoman where relevant.
- Clearly distinguish sandbox or testnet demonstrations from production functionality.

You don't need to build everything from scratch. Extend your existing applications, reuse Miners
and Evaluators, and collaborate with other contributors. One application can address several of
these use cases. Working agents, integrations and reproducible workflows are equally valuable.
Don't spend time building unnecessary frontends if you can demonstrate the complete functionality
without one.

## How to get involved (as posted)

Reply in the thread with:
1. the use case number you're picking;
2. what you intend to build or extend;
3. any Miners, Evaluators or other capabilities you need;
4. your repository, progress and results as you develop them.

If you identify something even more commercially valuable for any of these ecosystems, share it in
the thread. Tag Ahmed directly for guidance, access to intelligence providers or help.

Links: [Missions](https://anjoman.ai/dashboard/hackathon/season-2/missions) ·
[Bounties](https://github.com/telegraphprotocol/bounties) ·
[Rules](https://anjoman.ai/dashboard/hackathon/season-2/rules) ·
[Apps](https://anjoman.ai/dashboard/apps)

## All 21 use cases (as posted)

### Tencent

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

### ByteDance

**04. Autonomous Advertising Campaigns.** Build an agent that takes a real product and marketing
objective and produces a complete advertising campaign using ByteDance's Seedance, Seedream or
other relevant models. Use Telegraph to investigate the product, competitors, customer
preferences, pricing and market trends before generating advertisements. Independently assess
whether the resulting content accurately represents the product and meets the campaign
requirements.

**05. Independent Creative Quality Assurance.** Build a system that independently evaluates
AI-generated videos and images against the customer's original requirements. Check product
appearance, factual claims, text accuracy, brand consistency and visual continuity. Identify
specific problems and demonstrate how they can be corrected. Measure whether this reduces rejected
generations, manual review and the cost of producing commercially usable content.

**06. Continuous Creative Intelligence.** Build an agent that continuously monitors products,
competitors, prices, customer preferences and market trends. Identify when existing advertising
campaigns become outdated or commercially less relevant, then use ByteDance's generative models to
produce updated creative material based on independently sourced intelligence. Think of something
advertisers and e-commerce businesses could use continuously rather than just once.

### Virtuals

**07. Telegraph Intelligence Marketplace for ACP.** Make Telegraph's specialist intelligence
accessible to agents through Virtuals' Agent Commerce Protocol. An agent should be able to
discover and purchase independently ranked intelligence without having to integrate individual
providers. Demonstrate actual ACP jobs using intelligence purchased through Telegraph, including
payments, receipts and completed results.

**08. Independent Agent Commerce Evaluation.** Build an independent ACP evaluator that determines
whether an agent has actually fulfilled a purchased job. For example, if an agent purchases a
corporate due diligence report, independently verify its claims, supporting evidence and
completeness before accepting the work. Demonstrate correct, incorrect and incomplete submissions,
and show how the evaluator distinguishes between them.

**09. Autonomous Intelligence Businesses.** Build a Virtuals agent that operates an actual
commercial intelligence business. It could sell investment research, security investigations,
market intelligence, corporate due diligence or another valuable service through ACP. The agent
purchases specialist intelligence through Telegraph, verifies and delivers the finished work,
receives payment and tracks its revenue, expenditure and operating margins. Think about building
an agent that could genuinely attract paying customers and operate profitably.

### Visa

**10. Visa CLI × Telegraph: Intelligence Purchasing.** Enable agents to purchase specialist
intelligence through Telegraph using Visa CLI or its supported machine payment infrastructure.
Demonstrate an agent completing a commercially valuable task by purchasing multiple pieces of
independently ranked intelligence within an authorised budget. Show the complete workflow, payment
evidence, intelligence receipts and final results.

**11. Autonomous Paid Commercial Work.** Build an agent that accepts a commercial task, purchases
the intelligence necessary to complete it using Visa-supported payment infrastructure, verifies
its work and earns revenue from the completed task. Demonstrate the economics of the entire
workflow, including what the customer pays, what the intelligence costs and whether the agent can
operate profitably.

**12. Verified Autonomous Procurement.** Build an agent that independently investigates merchants,
suppliers, products, pricing and contractual conditions before making an authorised payment. After
the purchase, verify whether the merchant actually delivered what was agreed. Demonstrate an
unsuitable purchase being prevented, an appropriate purchase being completed and the resulting
deliverable being independently assessed.

### Monad

**13. Telegraph x402 Settlement Integration.** Build a reusable integration enabling agents and
applications to purchase Telegraph intelligence through x402 with settlement on Monad. Demonstrate
multiple applications consuming intelligence through the same integration, with confirmed
transactions and actual results. The integration should be reusable by other developers.

**14. Autonomous Financial Intelligence.** Build an agent that continuously investigates DeFi
positions, lending rates, liquidity, protocol risks, market movements and financial opportunities.
Use independently ranked intelligence through Telegraph to produce actionable findings, with
intelligence payments settled on Monad. Think about something traders, funds or institutions would
pay to use regularly.

**15. Machine-Operated Intelligence Businesses.** Build an autonomous commercial agent that
purchases specialist intelligence, verifies results and sells valuable services to customers or
other agents, with payments settled on Monad. Demonstrate actual paid intelligence consumption,
recurring tasks and the economics of operating the service.

### NVIDIA

**16. NVIDIA-Powered Specialist Miners.** Deploy NVIDIA-powered models or inference services as
Telegraph Miners competing on specific commercial tasks. Rather than offering another generic model
endpoint, identify tasks where specialised models can provide particularly accurate, fast or
economical intelligence. Contribute independent evaluation material and demonstrate actual
intelligence consumption.

**17. Performance-Based Intelligence Distribution.** Demonstrate how agents can discover and
purchase NVIDIA-powered intelligence based on its independently measured performance. Have
multiple providers compete on the same tasks, with transparent rankings, actual results and paid
requests. The opportunity is to create another distribution channel for developers operating
NVIDIA-powered intelligence services.

**18. Commercialisation of Specialist Models.** Investigate whether smaller, specialised
NVIDIA-powered models can outperform more expensive general-purpose models on particular commercial
tasks. Deploy them as Miners, independently evaluate their performance and demonstrate how they
could attract paying customers based on accuracy, latency and cost.

### OpenClaw & Hermes

**19. Native Telegraph Integration.** Build native Telegraph skills, plugins or MCP integrations
for OpenClaw and Hermes. Users should be able to install Telegraph into their existing agents and
immediately access specialist intelligence without manually integrating individual APIs, models or
providers. Publish installation instructions, working examples and contribute upstream wherever
possible.

**20. Independent Agent Task Verification.** Enable OpenClaw and Hermes agents to independently
verify consequential claims, investigate uncertain answers, identify missing intelligence and
recover incomplete results through Telegraph. Demonstrate several real tasks where specialist
intelligence makes the agent materially more capable or reliable.

**21. Continuous Autonomous Intelligence.** Build agents within OpenClaw or Hermes that
continuously perform commercially valuable tasks such as investment monitoring, business
intelligence, security investigations or market research. The agents should automatically
discover and purchase relevant specialist intelligence within authorised budgets, verify their
findings and notify users when something significant happens.

## Next

1. Finish the MiniCheck adapter registration (`eval/RULE-minicheck-registration.md`).
2. Choose among #05, #14, #16 and #17 (and check the open questions above: NVIDIA access, Monad
   x402 support), then claim in the thread with what we'll build.
3. Final submission by Dec 1, 23:59 UTC.

## Additional use cases (30 Nov): status

| # | Company | Use case | Status |
|---|---|---|---|
| 23 | NVIDIA | Agent Ecosystem × Telegraph | **done 30 Nov:** a NeMo Agent Toolkit workflow with checked Telegraph tools (packages against OSV, CVSS against NVD, balances against an Ethereum node). Small Nemotron: 8/12 correct with the tools, 1/12 without, $0.014 per correct task ([report](../eval/reports/2026-11-30-nemo-agent-toolkit.md)) |
| 49 | P2P.org / Ethereum | Institutional Blockchain Infrastructure Assurance | **done 30 Nov:** 11 public Ethereum RPC providers judged by quorum over 6 rounds; no wrong values, but only 1 provider answered everything and 3 return `null` for an existing receipt. Telegraph matched the providers on all 3 balances it answered (one historical) but answered only 3 of 8 asks ([report](../eval/reports/2026-11-30-rpc-assurance.md)) |
| 22 | NVIDIA | Enterprise AI Performance & Economics Intelligence | **done 1 Dec:** round 5 re-measured the same workload (152 paid calls): the NVIDIA Nemotron Bolt miner was most accurate (33/36) and cheapest per correct task ($0.011); the node's rank 1 got 0/36; the default route cost $0.034 per correct task. Small Bolt matched the 550B Ultra at about 9x the speed ([report](../eval/reports/2026-12-01-ai-provider-economics.md)) |
| 25 | NVIDIA | Commercial Intelligence Distribution for NVIDIA NIM | **covered 1 Dec:** our NIM-backed miner 6231 (registered, validated, scored, bought independently, best value in round 5) and a reusable provider kit ([claims](../eval/reports/2026-12-01-claims-25-53-57.md), [kit](NIM_PROVIDER_KIT.md)) |
| 53 | Ethereum | Independently Evaluated Agentic Commerce | **covered 1 Dec:** Virtuals' ACP contract on Base carries every ERC-8183 job function (checked by selector); our 5 ACP jobs completed correct deliverables and rejected incomplete ones ([claims](../eval/reports/2026-12-01-claims-25-53-57.md)) |
| 57 | Animoca | Minds & Portfolio Intelligence Commercialisation | **partly covered:** the Dependency.Guard Mind plus the same checks sold as Telegraph miner 6231; not yet a Skills Bazaar skill ([claims](../eval/reports/2026-12-01-claims-25-53-57.md)) |
| 39, 40, 41, 44 | Statseeker | Retail and pharmacy continuity, root cause, service assurance | **done 2 Dec:** business-impact engine on Statseeker-shaped telemetry with checked Telegraph weather: both recovery queues exact, no dispatch into a hurricane, 8/8 causes, 5/6 credit claims ([report](../eval/reports/2026-12-02-statseeker-netintel.md)). Re-run on **real RIPE Atlas reachability** (Milton, Beryl, calm-weather outages, 7 real circuit-months): both queues exact, 0 crews into a hurricane, 11/11 causes, $1,500 of wrong claims blocked ([report](../eval/reports/2026-12-02-statseeker-netintel-observed.md)); version 2 with the Mind's changes: 6/7 claims at $0.13 ([report](../eval/reports/2026-12-02-statseeker-netintel-observed-v2.md)) |
| 42, 43 | Statseeker | Predictive reliability; capacity and capital allocation | **done 5 Dec:** real RIPE Atlas history for 1,877 US sites: a learned 5% backup-link budget held 14.5% of December's real downtime (2.9x random), 10.5 days ahead; busy-hour congestion was almost absent, and average latency points at the wrong sites ([report](../eval/reports/2026-12-05-statseeker-reliability-capacity.md)) |
| 45, 47 | P2P.org | Staking reward and performance assurance; validator reliability and incident intelligence | **done 2 Dec:** P2P.org's Lido validators from the on-chain registry (reconciles exactly), live two-node reward record (0 missed source or target votes, 99.914% vs 99.012% network sample; misses traced to other operators' missed blocks), Telegraph stake specialists grouped by operator ([report](../eval/reports/2026-12-02-p2p-staking-assurance.md)) |
| 26 | NVIDIA | Predictive maintenance | **done 4 Dec:** real Backblaze drive telemetry (334,360 drives, 675 real failures): learned risk catches 161 failures within a 0.5% budget against 28 for the SMART rule; Nemotron review doubles precision on a sample; no Telegraph miner sells drive failure rates ([report](../eval/reports/2026-12-04-predictive-maintenance.md)) |
| 27 | NVIDIA | Visual inspection | **done 4 Dec:** 96 real VisA units with real defects; a reference image lifts Nemotron Super VL from 21 to 34 of 48 defects caught; consensus rejects no good unit but holds 24% ([report](../eval/reports/2026-12-04-visual-inspection.md)) |
| 31 | Tencent | Insurance claims intelligence | **done 4 Dec:** 12 claims on real NOAA storm records; Hunyuan through Telegraph confirmed all 12 including 6 frauds with invented events, $261,150 paid wrongly when trusted; NOAA's public record catches all ([report](../eval/reports/2026-12-04-insurance-claims.md)) |
| 33 | Tencent | Security operations intelligence | **done 4 Dec:** 20 real indicators (OpenPhish, ESET, vendor checksums, badssl): one Telegraph answer lifts the analyst from 3 to 10 of 20; two operators agreed wrongly on 4 fresh phishing URLs ([report](../eval/reports/2026-12-04-security-operations.md)) |
