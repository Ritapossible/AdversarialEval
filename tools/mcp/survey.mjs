// Telegraph MCP survey: the free tools only (no asks, nothing billed), through the official Telegraph MCP.
// For each intent: its schema (telegraph_intent), its ranking (telegraph_ranking) and the Miners that
// serve it (telegraph_find_miners). Used before building a Miner, to design against the intent's real
// fields and to see what the current Miners cover.
//
//   cd tools/mcp && npm ci
//   TELEGRAPH_API_KEY=anjoman_... NODE_USE_ENV_PROXY=1 node survey.mjs out.json INTENT [INTENT...]
//
// The key is read by the MCP server from the environment; this script never prints or stores it.
import fs from 'node:fs';
import {Client} from '@modelcontextprotocol/sdk/client/index.js';
import {StdioClientTransport} from '@modelcontextprotocol/sdk/client/stdio.js';

const [outPath, ...intents] = process.argv.slice(2);
if (!outPath || !intents.length) { console.error('usage: node survey.mjs out.json INTENT [INTENT...]'); process.exit(2); }
const serverPkg = JSON.parse(fs.readFileSync(new URL('./node_modules/@telegraphprotocol/telegraph-protocol-mcp/package.json', import.meta.url)));
const transport = new StdioClientTransport({
  command: process.execPath,
  args: [new URL('./node_modules/@telegraphprotocol/telegraph-protocol-mcp/dist/index.js', import.meta.url).pathname],
  env: {...process.env}, stderr: 'ignore',
});
const client = new Client({name: 'adversarialeval-survey', version: '1.0.0'});
await client.connect(transport);

const out = {server: client.getServerVersion(), server_package: `${serverPkg.name}@${serverPkg.version}`,
  started_at: new Date().toISOString(), billed: false, calls: []};
async function tool(name, args) {
  const at = new Date().toISOString();
  const r = await client.callTool({name, arguments: args}, undefined, {timeout: 120000});
  const text = r.content.map(x => x.text || '').join('\n');
  let parsed = null; try { parsed = JSON.parse(text); } catch { /* plain text */ }
  out.calls.push({at, tool: name, arguments: args, isError: !!r.isError, result: parsed ?? text});
  fs.writeFileSync(outPath, JSON.stringify(out, null, 1));
}
for (const intent of intents) {
  await tool('telegraph_intent', {intent});
  await tool('telegraph_ranking', {intent});
  await tool('telegraph_find_miners', {intent});
}
out.finished_at = new Date().toISOString();
fs.writeFileSync(outPath, JSON.stringify(out, null, 1));
await client.close();
console.log(`${out.calls.length} calls, ${out.calls.filter(c => c.isError).length} errors -> ${outPath}`);
