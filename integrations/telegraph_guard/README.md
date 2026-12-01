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

You need [`uv`](https://docs.astral.sh/uv/) (or Python 3.11+) and an Anjoman API key with test USDC
([anjoman.ai](https://anjoman.ai)). No clone is needed: `uvx` runs the server straight from GitHub.

**Print the exact config for your agent:**

```bash
uvx --from git+https://github.com/Ritapossible/AdversarialEval telegraph-guard-mcp --print-config hermes     # or: openclaw, mcporter
```

### Hermes Agent

1. Add the server to `~/.hermes/config.yaml`:

   ```yaml
   mcp_servers:
     telegraph-guard:
       command: "uvx"
       args: ["--from", "git+https://github.com/Ritapossible/AdversarialEval", "telegraph-guard-mcp"]
       timeout: 120
       env:
         ANJOMAN_API_KEY: "your-anjoman-key"
         TELEGRAPH_MAX_USD: "0.50"
   ```

2. Add the skill, so the agent knows when to verify. Use either of these:

   ```bash
   hermes skills install Ritapossible/AdversarialEval/skills/telegraph-verify
   hermes skills install well-known:https://adversarialeval.vercel.app/.well-known/skills/telegraph-verify
   ```

3. Start a new session and check it: `hermes mcp test telegraph-guard`. Hermes names the tools
   `mcp__telegraph_guard__check_package`, `mcp__telegraph_guard__review_code`,
   `mcp__telegraph_guard__ask_telegraph` and `mcp__telegraph_guard__telegraph_budget`. The prefix is
   `mcp__<server>__<tool>`, with the hyphen in the server name turned into an underscore.

### OpenClaw

1. Register the server with OpenClaw's own MCP config, then add the skill to your workspace:

   ```bash
   openclaw mcp set telegraph-guard '{"command":"uvx","args":["--from","git+https://github.com/Ritapossible/AdversarialEval","telegraph-guard-mcp"],"env":{"ANJOMAN_API_KEY":"your-anjoman-key","TELEGRAPH_MAX_USD":"0.50"}}'
   mkdir -p <workspace>/skills/telegraph-verify
   curl -fsSL https://raw.githubusercontent.com/Ritapossible/AdversarialEval/main/skills/telegraph-verify/SKILL.md \
     -o <workspace>/skills/telegraph-verify/SKILL.md
   ```

2. Check it: `openclaw skills check` should list `telegraph-verify` as ready. The skill gates only on
   `uvx` or `python3` being on `PATH`.

**Or through mcporter.** Print the config with `--print-config mcporter`, save it as
`config/mcporter.json`, then:

```bash
mcporter list telegraph-guard --schema
mcporter call telegraph-guard.check_package --args '{"target":"lodash@4.17.21 (npm)"}'
mcporter call telegraph-guard.review_code --args '{"code":"os.system(\"ping -c 1 \" + host)"}'
```

### From a clone (to read or change the code)

```bash
git clone https://github.com/Ritapossible/AdversarialEval && cd AdversarialEval
python -m venv .venv && .venv/bin/pip install -r integrations/telegraph_guard/requirements.txt
.venv/bin/python integrations/telegraph_guard/server.py --print-config hermes   # fills in this clone's paths
```

### Any other MCP client

Run `uvx --from git+https://github.com/Ritapossible/AdversarialEval telegraph-guard-mcp` as a stdio
server, with `ANJOMAN_API_KEY` in its environment.

### Publishing the skill

- **GitHub and well-known.** The skill ([`skills/telegraph-verify/SKILL.md`](../../skills/telegraph-verify/SKILL.md))
  installs straight from GitHub. It is also served at
  `https://adversarialeval.vercel.app/.well-known/skills/index.json`, the Agent Skills discovery
  convention that Hermes searches.
- **ClawHub**, OpenClaw's registry, needs the owner's account:

  ```bash
  npm i -g clawhub && clawhub login
  clawhub skill publish ./skills/telegraph-verify
  ```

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

## Sources for the agent setup

Every Hermes and OpenClaw detail above comes from the projects' own files, read on 29 Nov 2026 and
pinned here to those exact commits.

**Hermes Agent** (`NousResearch/hermes-agent` @ `0e389af`):
- [`cli-config.yaml.example`, line 1673](https://github.com/NousResearch/hermes-agent/blob/0e389af6fa8095b2da4e2e948271154f8eced678/cli-config.yaml.example#L1673): `mcp_servers`, with
  `command`, `args`, `env` and `timeout`.
- [`tools/mcp_tool_schema.py`, lines 151 to 163](https://github.com/NousResearch/hermes-agent/blob/0e389af6fa8095b2da4e2e948271154f8eced678/tools/mcp_tool_schema.py#L151-L163): tool names
  are `mcp__<server>__<tool>`, with hyphens turned into underscores.
- [`website/docs/user-guide/features/mcp.md`, line 904](https://github.com/NousResearch/hermes-agent/blob/0e389af6fa8095b2da4e2e948271154f8eced678/website/docs/user-guide/features/mcp.md#L904):
  `hermes mcp test <name>`.
- [`website/docs/user-guide/features/skills.md`, lines 790 to 812](https://github.com/NousResearch/hermes-agent/blob/0e389af6fa8095b2da4e2e948271154f8eced678/website/docs/user-guide/features/skills.md#L790-L812):
  installing skills from GitHub paths and from `/.well-known/skills/index.json`.
- [`CONTRIBUTING.md`, lines 57 to 66](https://github.com/NousResearch/hermes-agent/blob/0e389af6fa8095b2da4e2e948271154f8eced678/CONTRIBUTING.md#L57-L66): community skills belong in a
  Skills Hub, not in the core repository.

**OpenClaw** (`openclaw/openclaw` @ `159176a`):
- [`docs/gateway/config-extensions.md`, MCP section](https://github.com/openclaw/openclaw/blob/159176a33a674e7481b9841a35b36b40c365d396/docs/gateway/config-extensions.md#L14):
  `mcp.servers` and `openclaw mcp set`.
- [`docs/cli/mcp/transports.md`, stdio transport](https://github.com/openclaw/openclaw/blob/159176a33a674e7481b9841a35b36b40c365d396/docs/cli/mcp/transports.md#L21): `command`,
  `args` and `env` for a local server.
- [`docs/tools/skills.md`, gating](https://github.com/openclaw/openclaw/blob/159176a33a674e7481b9841a35b36b40c365d396/docs/tools/skills.md#L521): `metadata.openclaw.requires`,
  `homepage`, nested YAML metadata, and workspace `skills/` folders.
- [`docs/tools/creating-skills.md`, publishing to ClawHub](https://github.com/openclaw/openclaw/blob/159176a33a674e7481b9841a35b36b40c365d396/docs/tools/creating-skills.md#L207):
  `clawhub login` and `clawhub skill publish`.

## Limits

- **Testnet only.** It spends test USDC, and nothing here is production usage.
- **Code reviews are one opinion.** Public data can't settle code, so a review is never labelled
  verified.
- **We didn't run Hermes or OpenClaw themselves here.** The cloud sandbox doesn't allow installing a
  full agent with shell access. The install steps follow each project's own documentation and
  source ([links](#sources-for-the-agent-setup)):
  - Hermes: `mcp_servers` in `~/.hermes/config.yaml`, tool names `mcp__<server>__<tool>`, and
    `hermes mcp test`;
  - OpenClaw: `openclaw mcp set`, skill gating through `metadata.openclaw`, and ClawHub publishing.

  The packaged server was tested end to end over stdio MCP, the protocol both use. It was started
  with `uvx` from the package, listed its tools, and made a paid `check_package` call: PASS, with a
  receipt.
- **Disclosure:** `review_code` defaults to our own miner. Pass a different miner through
  `ask_telegraph` to compare.

## Checking an answer yourself

Every paid answer includes:
- `receipt`: the Anjoman escrow receipt;
- `signal_hash` and `verify_url`: when the network returns a signal, the link is
  `https://devnode.telegraphprotocol.com/engine/v1/signal/<hash>`, the node's own record of the
  request and the answer.

So a person, or another agent, can confirm what was bought without trusting this server.
