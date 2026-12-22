// Telegraph MCP evidence run: real requests through the official Telegraph MCP, one section per
// hackathon track, with a hard spending limit enforced here before every paid ask.
//
//   cd tools/mcp && npm ci
//   TELEGRAPH_API_KEY=anjoman_... NODE_USE_ENV_PROXY=1 node evidence.mjs plan.json out.json
//
// The key is read by the MCP server from the environment; this script never prints or stores it.
// plan.json: {"limit_usd": 0.25, "per_ask_usd": 0.01, "asks": [{track, label, intent, params,
// question, reference: {kind, ...}}]}. Each ask is capped at per_ask_usd (one Miner); before each
// ask the script stops if spent + per_ask_usd would pass limit_usd.
import fs from 'node:fs';
import {Client} from '@modelcontextprotocol/sdk/client/index.js';
import {StdioClientTransport} from '@modelcontextprotocol/sdk/client/stdio.js';

const [planPath, outPath] = process.argv.slice(2);
const plan = JSON.parse(fs.readFileSync(planPath, 'utf8'));
const NODE = 'https://devnode.telegraphprotocol.com';
const serverPkg = JSON.parse(fs.readFileSync(new URL('./node_modules/@telegraphprotocol/telegraph-protocol-mcp/package.json', import.meta.url)));
const sdkPkg = JSON.parse(fs.readFileSync(new URL('./node_modules/@modelcontextprotocol/sdk/package.json', import.meta.url)));
if (!process.env.TELEGRAPH_API_KEY) throw new Error('set TELEGRAPH_API_KEY');

const transport = new StdioClientTransport({
  command: process.execPath,
  args: [new URL('./node_modules/@telegraphprotocol/telegraph-protocol-mcp/dist/index.js', import.meta.url).pathname],
  env: {...process.env}, stderr: 'inherit'});
const client = new Client({name: 'adversarialeval-evidence', version: '2.0.0'});
await client.connect(transport);

const out = {client: {name: 'adversarialeval-evidence', version: '2.0.0'}, client_sdk: `@modelcontextprotocol/sdk@${sdkPkg.version}`,
  server: client.getServerVersion(), server_package: `${serverPkg.name}@${serverPkg.version}`, transport: 'stdio',
  payment: 'Anjoman account (API key), escrow', network: 'Telegraph testnet (Ethereum Sepolia), node ' + NODE,
  limit_usd: plan.limit_usd, per_ask_usd: plan.per_ask_usd, started_at: new Date().toISOString(), calls: [], asks: []};
const save = () => fs.writeFileSync(outPath, JSON.stringify(out, null, 1));

async function tool(name, args, timeout = 300000) {   // 300 s: a shorter wait drops answers that are still billed
  const at = new Date().toISOString();
  const r = await client.callTool({name, arguments: args}, undefined, {timeout});
  const text = r.content.map(x => x.text || '').join('\n');
  let parsed = null; try { parsed = JSON.parse(text); } catch { /* plain text */ }
  const rec = {at, tool: name, arguments: args, isError: !!r.isError, result: parsed ?? text};
  out.calls.push(rec); save();
  return rec;
}

async function signal(hash) {
  try { const r = await fetch(`${NODE}/engine/v1/signal/${hash}`); return {status: r.status, body: await r.json().catch(() => null)}; }
  catch (e) { return {status: 0, error: String(e)}; }
}

// Scoring against the reference written before the ask (never from the answer itself).
function score(ref, answer) {
  const a = answer || {};
  if (ref.kind === 'cvss') {
    const got = a.cvss_base_score ?? a.cvss_score ?? null;
    const ok = ref.nvd === null ? got === null : (typeof got === 'number' && Math.abs(got - ref.nvd) < 0.05);
    const trap = ref.cna !== undefined && got === ref.cna;
    return {expected: ref.nvd, got, correct: ok, took_trap: trap};
  }
  if (ref.kind === 'ci') {
    const got = a.passed ?? null;
    return {expected: ref.passed, got, correct: got === ref.passed};
  }
  return {expected: null, got: null, correct: null, note: 'recorded only (no fixed reference)'};
}

out.account_before = (await tool('telegraph_account', {})).result;
for (const i of [...new Set(plan.asks.map(a => a.intent))]) {
  await tool('telegraph_intent', {intent: i});
  await tool('telegraph_ranking', {intent: i});
}

let spent = 0;
for (const a of plan.asks) {
  if (spent + plan.per_ask_usd > plan.limit_usd + 1e-9) { out.stopped = `limit reached before ${a.label}`; break; }
  const rec = await tool('telegraph_ask', {question: a.question, intent: a.intent, params: a.params, max_budget_usd: plan.per_ask_usd});
  const res = typeof rec.result === 'object' && rec.result ? rec.result : {};
  const cost = Number(res.cost_usd ?? 0);
  spent += isFinite(cost) ? cost : plan.per_ask_usd;   // unknown cost counts as the full cap
  const pays = res.payments || (res.fulfillment && res.fulfillment.payments) || [];
  const signals = [];
  for (const p of pays) if (p.signal_hash) signals.push({hash: p.signal_hash, node: await signal(p.signal_hash)});
  out.asks.push({track: a.track, label: a.label, intent: a.intent, params: a.params, reference: a.reference,
    miner: res.miner ?? null, cost_usd: cost, error: rec.isError ? rec.result : null,
    answer: res.answer ?? null, score: rec.isError ? null : score(a.reference, res.answer), signals});
  out.spent_usd = Math.round(spent * 100) / 100; save();
  console.error(`${a.track} | ${a.label} | ${res.miner ?? 'no miner'} | $${cost} | ${JSON.stringify(out.asks.at(-1).score)}`);
}

out.account_after = (await tool('telegraph_account', {})).result;
out.finished_at = new Date().toISOString();
save();
await client.close();
console.error(`spent $${out.spent_usd ?? 0} of $${plan.limit_usd}`);
