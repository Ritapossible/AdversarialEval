# Selling NVIDIA NIM-powered intelligence on Telegraph: the provider kit

How to turn a service built on an NVIDIA NIM model into a paid Telegraph provider, then measure it
against the competition. Every step below is one we ran for our own miner, the Nemotron Security
Reviewer (registration 6231), which now answers paid requests on Telegraph.

## 1. Build the service on a NIM

- **Pattern:** [`verify/miner.py`](../verify/miner.py).
  - `NemotronLLM` calls NVIDIA's hosted NIM API (`integrate.api.nvidia.com/v1`, OpenAI-compatible)
    with `NVIDIA_API_KEY`.
  - `handle()` serves one request.
- **Ground the facts:** the model reads and explains; a public source supplies the facts (OSV here).
  That's what let the small `nemotron-3.5-bolt-e4b` match the 550B Ultra.
- **Never return an error code for a question you can't answer.** Answer an honest "can't verify"
  instead: a 4xx or 5xx response scores 0.

## 2. Host it

- **Any HTTPS endpoint works.** Ours is a Vercel function ([`site/api/miner.py`](../site/api/miner.py));
  a Kaggle notebook template is in [`deploy/kaggle/`](../deploy/kaggle/).
- **Expose a health check** that reports `model_configured`.

## 3. Describe it

- **The descriptor:** copy [`miner/nemotron-security-reviewer.yaml`](../miner/nemotron-security-reviewer.yaml).
  It sets the endpoint, the intent mapping from your output to the intent's fields, the signal
  mapping and the limits.
- **Host the YAML at a URL pinned to a commit,** so its bytes can't change behind the hash.

## 4. Register it

```bash
python tools/register_miner.py --yaml-url <raw URL pinned to a commit> --local my-miner.yaml \
  --intents MY_INTENT_GENERAL --health-url https://my-host/health --key-file ~/.my-burner.key   # dry run
# add --send to approve the $1 test-USDC bond and register
```

- **Checks before anything is sent:**
  - the hosted YAML must match your local file byte for byte;
  - the service must report a configured model;
  - the registration is simulated first.
- **Signing:** done locally; keys are never printed.
- **After registering:** check activation, validation and the score with `GET /api/miners/<registration>`
  on the node.

## 5. Contribute evaluation material

- **Why:** independent evaluation material is how the network learns to rank providers correctly.
- **Our example:** the AdversarialEval dataset, released under the Evaluators track: 264 train, 87
  validation and 40 independent test `SECURITY_REVIEW` pairs.
  - [Hugging Face](https://huggingface.co/datasets/Ritapossible/adversarialeval-security-review)
  - [`release/`](../release/adversarialeval-security-review-v1/)

## 6. Measure it against the market, and keep measuring

```bash
python bench/anjoman_round.py --out bench/out/round-N --targets <your id>,<competitors>,auto
python bench/economics.py bench/out/round-2 ... bench/out/round-N --rank <id>=<node rank>,...
```

This gives cost per correct task, reliability and latency per provider, on a fixed workload and
grader, over time.

On 1 Dec, our NIM-backed miner came out the most accurate (33/36) and the cheapest per correct task
($0.011) of the four providers measured
([report](../eval/reports/2026-12-01-ai-provider-economics.md)).

## What it has earned so far

- **Validated by the network:** 4 of 5 graded questions.
- **Scored:** in epochs 84 to 89, at ranks 9 to 10.
- **Independent buyers:** bought by onchaindc's Nightshift; that purchase is verified on the node.
- **Used by our own apps:** the Dependency.Guard Mind, the Telegraph Guard MCP tool and the NeMo
  Agent Toolkit workflow.

Reports:
- [registration](../eval/reports/2026-11-29-miner-registration.md)
- [benchmark](../eval/reports/2026-11-29-nemotron-miner.md)
