# Reproduce in 20 minutes (no wallet, no key)

Everything below is free and read-only. You need `curl`, Python 3.11+ and `git`.

## 1. Ask the NVIDIA miner (2 minutes)

```bash
# Health: is a model configured?
curl -s https://adversarialeval.vercel.app/api/miner

# A package version: advisory ids come from OSV, never from the model
curl -s -X POST https://adversarialeval.vercel.app/api/miner \
  -H 'Content-Type: application/json' -d '{"target":"pkg:npm/minimist@1.2.5"}'

# A plain question: Nemotron reads the package and version, then OSV supplies the facts
curl -s -X POST https://adversarialeval.vercel.app/api/miner \
  -H 'Content-Type: application/json' -d '{"target":"Is lodash 4.17.15 on npm safe to use?"}'

# Code: Nemotron reviews it and may name only CWE categories
curl -s -X POST https://adversarialeval.vercel.app/api/miner \
  -H 'Content-Type: application/json' \
  -d '{"target":"Python: subprocess.run(\"ping -c 1 \" + request.args[\"host\"], shell=True)"}'

# Something it can't verify: an honest "Needs changes", verified false, never "Secure"
curl -s -X POST https://adversarialeval.vercel.app/api/miner \
  -H 'Content-Type: application/json' -d '{"target":"Is example.com safe?"}'
```

## 2. Re-grade the benchmark from the committed records (2 minutes)

```bash
git clone https://github.com/Ritapossible/AdversarialEval && cd AdversarialEval
python bench/score_v2.py bench/out/nemotron/N0 bench/out/nemotron/N1 bench/out/nemotron/N2
```

The records are the raw replies of the live miner, one call per case. The grader is the same one
that scored the network's miners in `bench/out/round-2` to `round-4`. Compare with
`eval/reports/2026-11-29-nemotron-miner.md`. The rule was frozen before any run:
`bench/RULE-nemotron.md`.

## 3. Run the offline tests (1 minute)

```bash
python tests/test_miner.py     # the miner's rules, with no network and no model
bash scripts/ci_local.sh       # everything CI runs
```

## 4. Check the miner's registration (1 minute)

```bash
sha256sum miner/nemotron-security-reviewer.yaml   # must equal the yamlHash registered on-chain
curl -s https://devnode.telegraphprotocol.com/api/miners/<registration id>
```

The registration id, its transaction and the node's answer are in the registration report in
`eval/reports/`.

## 5. Verify the signed evidence (5 minutes)

```bash
node tools/evidence_manifest.mjs verify      # every signed evidence file against its Ed25519 manifest
(cd bench && npm ci) && NODE_PATH=bench/node_modules node tools/anchor_evidence.mjs verify   # manifest vs its Solana anchor
```

`docs/SUBMISSION_EVIDENCE.md` maps every claim in the submission to its report and raw data.
