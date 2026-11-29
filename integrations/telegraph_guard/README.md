# Telegraph Guard: an MCP tool for OpenClaw and Hermes

Use cases 19 (native Telegraph integration) and 20 (independent agent task verification).

Install one MCP server, and any OpenClaw or Hermes agent can buy specialist intelligence from
Telegraph's ranked market and check it before acting. There are no individual providers, APIs or
models to integrate.

| Tool | What it does | Cost |
|---|---|---|
| `check_package` | **Dependency.Guard.** One paid security answer, then a free check against OSV and the registry, then PASS, BLOCK or FLAG, with the advisories and the receipt | ~$0.01 |
| `review_code` | A paid security review of code, by default from our **NVIDIA Nemotron miner** (29112026). Returns HOLD with CWE ids, NO ISSUES FOUND, or REVIEW. Never labelled verified | ~$0.01 |
| `ask_telegraph` | Any Telegraph intent (prices, event outcomes, weather and more), with a receipt. The answer comes back as untrusted data | ~$0.01 |
| `telegraph_budget` | Spend so far, the session cap, and the Anjoman balance | free |

## Safety, built in

- **Miner text is untrusted.**
  - `check_package` and `review_code` return validated fields only: fixed verdicts, well-formed
    advisory and CWE ids, numbers.
  - `ask_telegraph` wraps the answer as untrusted data and cuts long strings.
  - A provider is named by its numeric id only, because a miner chooses its own name.
- **Spending cap.** Each call reserves its worst case ($0.02) against `TELEGRAPH_MAX_USD` (default
  $0.50) before anything is paid. An unknown cost counts as the worst case.
- **No answer means no yes.** A failed or unpaid ask returns FLAG or REVIEW, never a guess.

## Install

You need Python 3.11+, this repository, and an Anjoman API key with test USDC
([anjoman.ai](https://anjoman.ai)).

```bash
git clone https://github.com/Ritapossible/AdversarialEval && cd AdversarialEval
python -m venv .venv && .venv/bin/pip install -r integrations/telegraph_guard/requirements.txt
```

**Get your config with real paths filled in:**

```bash
.venv/bin/python integrations/telegraph_guard/server.py --print-config hermes     # or: openclaw
```

### Hermes Agent

Add the server to `~/.hermes/config.yaml`:

```yaml
mcp_servers:
  telegraph-guard:
    command: /path/to/AdversarialEval/.venv/bin/python
    args: ["/path/to/AdversarialEval/integrations/telegraph_guard/server.py"]
    env:
      ANJOMAN_API_KEY: "your-anjoman-key"
      TELEGRAPH_MAX_USD: "0.50"
```

Then add the skill, so the agent knows when to verify. Use either of these:

```bash
hermes skills install Ritapossible/AdversarialEval/skills/telegraph-verify          # from GitHub
hermes skills install well-known:https://adversarialeval.vercel.app/.well-known/skills/telegraph-verify
```

### OpenClaw

```bash
openclaw mcp set telegraph-guard '{"command":"/path/to/AdversarialEval/.venv/bin/python","args":["/path/to/AdversarialEval/integrations/telegraph_guard/server.py"],"env":{"ANJOMAN_API_KEY":"your-anjoman-key","TELEGRAPH_MAX_USD":"0.50"}}'
mkdir -p <workspace>/skills/telegraph-verify
cp skills/telegraph-verify/SKILL.md <workspace>/skills/telegraph-verify/
```

The skill ([`skills/telegraph-verify/SKILL.md`](../../skills/telegraph-verify/SKILL.md)) is
also served at `https://adversarialeval.vercel.app/.well-known/skills/index.json`, the Agent Skills
discovery convention that Hermes searches.

### Any other MCP client

Run `python integrations/telegraph_guard/server.py` as a stdio server, with `ANJOMAN_API_KEY` set
in its environment.

## Package names agents actually write

`check_package` reads one exact version, in any of these forms:
- `pkg:npm/minimist@1.2.5`
- `lodash@4.17.21 (npm)`
- `npm:@solana/web3.js@1.95.6`
- `npm install lodash@4.17.21`
- `jinja2==3.1.5`
- `pip install jinja2==3.1.5`
- `minimist 1.2.5 on npm`

Some inputs are refused, free and with a hint saying what to send:
- **ranges or tags** (`^1.2.5`, `18.x`, `latest`), because they aren't the version that will be
  installed;
- **a bare `name@version` with no ecosystem.**

The reply's `checked` field shows the exact version that was checked.

**What the check is for** ([`evidence/2026-11-29-missing-version.json`](evidence/2026-11-29-missing-version.json)):
asked about `lodash@99.0.0 (npm)`, a version that was never published, the paid answer said
**"Secure", 0 vulnerabilities**. The free check found "lodash 99.0.0 is not published on npm" and
returned **FLAG**, so the agent asks a person instead of installing it.

## Check it works

```bash
ANJOMAN_API_KEY=... python integrations/telegraph_guard/smoke.py   # four calls, about $0.03
python tests/test_telegraph_guard.py                                # offline, free
```

The smoke run on 29 Nov ([`evidence/2026-11-29-smoke.json`](evidence/2026-11-29-smoke.json)):

| Call | Result |
|---|---|
| `check_package` minimist 1.2.5 | BLOCK, verified against OSV |
| `review_code` (an SQL injection) | HOLD, CWE-89, answered by the NVIDIA miner |
| `ask_telegraph` CRYPTO_PRICE_USD ETH | $1,629.40 |

Each call had a receipt, and the run cost $0.03.

## Limits

- **Testnet only.** It spends test USDC, and nothing here is production usage.
- **Code reviews are one opinion.** Public data can't settle code, so a review is never labelled
  verified.
- **We didn't run Hermes or OpenClaw themselves here.** The install steps follow each project's own
  documentation (Hermes `mcp_servers` in `~/.hermes/config.yaml`, OpenClaw `openclaw mcp set`).
  The tools were tested end to end over stdio MCP, the same protocol both use.
- **Disclosure:** `review_code` defaults to our own miner. Pass a different miner through
  `ask_telegraph` to compare.
