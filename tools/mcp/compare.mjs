// Ask named Miners one question each through the official Telegraph MCP (telegraph_ask_miner), to compare
// the shape of their answers with ours. Each ask is capped at per_ask_usd, and the run stops before
// spending past limit_usd.
//
//   cd tools/mcp && npm ci
//   TELEGRAPH_API_KEY=anjoman_... NODE_USE_ENV_PROXY=1 node compare.mjs plan.json out.json
//
// plan.json: {"limit_usd": 0.02, "per_ask_usd": 0.01, "asks": [{miner, intent, question, params}]}
// The key is read by the MCP server from the environment; this script never prints or stores it.
import fs from 'node:fs';
import {Client} from '@modelcontextprotocol/sdk/client/index.js';
import {StdioClientTransport} from '@modelcontextprotocol/sdk/client/stdio.js';

const [planPath, outPath] = process.argv.slice(2);
if (!planPath || !outPath) { console.error('usage: node compare.mjs plan.json out.json'); process.exit(2); }
const plan = JSON.parse(fs.readFileSync(planPath, 'utf8'));
const serverPkg = JSON.parse(fs.readFileSync(new URL('./node_modules/@telegraphprotocol/telegraph-protocol-mcp/package.json', import.meta.url)));
const transport = new StdioClientTransport({
  command: process.execPath,
  args: [new URL('./node_modules/@telegraphprotocol/telegraph-protocol-mcp/dist/index.js', import.meta.url).pathname],
  env: {...process.env}, stderr: 'ignore',
});
const client = new Client({name: 'adversarialeval-compare', version: '1.0.0'});
await client.connect(transport);

const out = {server: client.getServerVersion(), server_package: `${serverPkg.name}@${serverPkg.version}`,
  limit_usd: plan.limit_usd, per_ask_usd: plan.per_ask_usd, started_at: new Date().toISOString(), asks: []};
const save = () => fs.writeFileSync(outPath, JSON.stringify(out, null, 1));
let spent = 0;
for (const a of plan.asks) {
  if (spent + plan.per_ask_usd > plan.limit_usd + 1e-9) { out.stopped = `limit reached before ${a.miner}`; break; }
  const args = {miner: a.miner, intent: a.intent, question: a.question, params: a.params};  // ask_miner pays the miner's listed price; checked against per_ask_usd before the run
  const at = new Date().toISOString();
  const r = await client.callTool({name: 'telegraph_ask_miner', arguments: args}, undefined, {timeout: 300000});
  const text = r.content.map(x => x.text || '').join('\n');
  let result = null; try { result = JSON.parse(text); } catch { result = text; }
  const cost = Number(result && typeof result === 'object' ? result.cost_usd ?? NaN : NaN);
  spent += isFinite(cost) ? cost : plan.per_ask_usd;   // unknown cost counts as the full cap
  out.asks.push({at, arguments: args, isError: !!r.isError, result});
  save();
}
out.spent_usd_upper_bound = Math.round(spent * 1e6) / 1e6;
out.finished_at = new Date().toISOString();
save();
await client.close();
console.log(`${out.asks.length} asks, at most $${out.spent_usd_upper_bound} -> ${outPath}`);
