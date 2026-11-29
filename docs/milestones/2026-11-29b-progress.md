# 29 Nov progress update for #198 (paste-ready)

Posted as a comment on `telegraphprotocol/bounties#198`. Every number comes from a committed report
in `eval/reports/`, and every network claim from the node API output saved there.

---

/progress AdversarialEval / Dependency.Guard: an NVIDIA miner on Telegraph, a verification tool for agents, and creative QA

Repo: https://github.com/Ritapossible/AdversarialEval · Check it without a wallet: `REPRODUCE.md`

**New since the last update (29 Nov)**

**1. A Telegraph miner powered by NVIDIA Nemotron (commercial use cases 16, 17, 18)**
- **Nemotron Security Reviewer** serves `SECURITY_REVIEW_GENERAL`. Nemotron reads the question and
  reviews code, but every advisory id and count comes from OSV, so it can't invent one. Anything it
  can't verify gets an honest "can't verify", never "Secure", and never an error code.
- **Registered** as miner **6231** (tx `0x4e57…e44d`). The node **validated** it: 4 of 5 graded,
  approved, active and routable.
  [Report and node API output](https://github.com/Ritapossible/AdversarialEval/blob/main/eval/reports/2026-11-29-miner-registration.md)
- **Benchmark:** on the same 46 public cases and grader we used for the network's miners, it scored
  **33 of 36 in 1.2 s**, against 83% in 9.1 s for the best existing miner. The small Nemotron Bolt
  tied the 550B Ultra. The rule was frozen before the run, and package truth comes from OSV, so code
  is the fair test (9 of 12).
  [Report](https://github.com/Ritapossible/AdversarialEval/blob/main/eval/reports/2026-11-29-nemotron-miner.md)
- **Used by our own app:** the Dependency.Guard Mind bought its answers through Anjoman and decided
  3 BLOCK, 1 PASS and 1 FLAG on 5 packages, all correct, for $0.06.
  [Report](https://github.com/Ritapossible/AdversarialEval/blob/main/eval/reports/2026-11-29-mind-with-nemotron-miner.md)

**2. Telegraph Guard for OpenClaw and Hermes (use cases 19, 20)**
- **One MCP server and a skill:** `check_package` (Dependency.Guard), `review_code` (the NVIDIA
  miner), `ask_telegraph` (any intent) and `telegraph_budget`, with a spending cap and a receipt for
  every answer. It installs with `uvx`, no clone needed.
  [Integration](https://github.com/Ritapossible/AdversarialEval/tree/main/integrations/telegraph_guard)
- **8 real tasks, rule frozen first:** a Nemotron agent without the tool made **3 unsafe installs**,
  including the @solana/web3.js key-stealing release. With the tool it got **8 of 8**, for $0.08.
  [Report](https://github.com/Ritapossible/AdversarialEval/blob/main/eval/reports/2026-11-29-agent-tasks.md)

**3. Independent creative QA for ByteDance Seedream ads (use case 05)**
- **How it works:** NVIDIA Nemotron VL reads each ad, code checks it against the client's brief,
  claims are fact-checked and moderated through Telegraph, and our Mind decides.
- **What it found:** from loose briefs, Seedream invented **9 unapproved claims** and printed
  **"$89,99"** for $89.99. All of them were caught. The fix loop corrected 2 of 3 ads; the wrong
  price survived 2 rounds and was blocked each time.
- **Against a person:** a careful human review agreed with the QA on 7 of 11 ads, and passed the
  wrong price twice.
  [Report](https://github.com/Ritapossible/AdversarialEval/blob/main/eval/reports/2026-11-29-creative-qa.md)

**4. Evaluators: a MiniCheck adapter, not registered**
- After the move to MiniCheck, we trained one adapter under a rule frozen before training. It scored
  **60% on the independent test**, below the 70% floor, so it isn't registered. Reported as it is.
  [Report](https://github.com/Ritapossible/AdversarialEval/blob/main/eval/reports/2026-11-29-minicheck-adapter.md)

**Next (before 1 Dec)**
- An in-app demo of the Mind covering all three, and a combined video.
- The miner's network score, once its first epoch is scored.
- Final submission through anjoman.ai.

**Blocked**
- Use case 14 (Monad): the node accepts payment on Base Sepolia, Solana devnet and Sepolia escrow,
  but not Monad. We've asked whether Monad settlement is planned.
