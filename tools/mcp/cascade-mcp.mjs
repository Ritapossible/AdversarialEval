#!/usr/bin/env node
// Cascade MCP server (stdio): gives an agent what the Cascade page shows, from the same public sources.
//   cascade_watch            incidents the scheduled watcher follows, with updates and share moves
//   cascade_changes          what changed since a time (new incidents, updates, market moves)
//   cascade_share_reaction   an ASX company's listing, market value and share move after a date
//   cascade_company          a company's register entry (GLEIF, Brreg, Sirene): name, LEI, registered office
// Nothing is bought and no key is needed. A disclosure or a share move is never a finding of cause.
//   claude mcp add cascade -- node tools/mcp/cascade-mcp.mjs
import {McpServer} from '@modelcontextprotocol/sdk/server/mcp.js';
import {StdioServerTransport} from '@modelcontextprotocol/sdk/server/stdio.js';
import {z} from 'zod';

const SITE = process.env.CASCADE_SITE || 'https://adversarialeval.vercel.app';
const get = async p => { const r = await fetch(SITE + p, {cache: 'no-store'}); if (!r.ok) throw new Error(`${p}: HTTP ${r.status}`); return r.json(); };
const post = async (p, body) => { const r = await fetch(SITE + p, {method: 'POST', headers: {'content-type': 'application/json'}, body: JSON.stringify(body)}); return r.json(); };
const out = x => ({content: [{type: 'text', text: JSON.stringify(x, null, 1)}]});

const s = new McpServer({name: 'cascade', version: '1.0.0'});
s.tool('cascade_watch', 'Australian cyber incidents disclosed on the ASX that Cascade watches: company, date, headline, link, later updates, and the share move against the ASX 200.',
  {limit: z.number().int().min(1).max(50).optional()},
  async ({limit}) => { const w = await get('/data/cascade/watch.json'); return out({updated: w.updated, rule: w.rule, incidents: w.incidents.slice(0, limit || 10)}); });
s.tool('cascade_changes', 'What changed since a time (ISO 8601, UTC): new incidents, new updates, market moves.',
  {since: z.string().optional()},
  async ({since}) => { const f = await get('/data/cascade/feed.json'); return out({updated: f.updated, changes: f.changes.filter(c => !since || c.at > since)}); });
s.tool('cascade_share_reaction', "An ASX company's listing, market value and share move after a date against the S&P/ASX 200. A market fact, not a cause.",
  {company: z.string().optional(), ticker: z.string().optional(), date: z.string().optional(), days: z.number().int().min(1).max(60).optional()},
  async a => out(await post('/p/asx-share-price/reaction', a)));
s.tool('cascade_company', "A company's entry in its official register (GLEIF, Norway's Brreg, France's Sirene): legal name, identifier, status, registered office.",
  {company: z.string(), jurisdiction: z.string().optional()},
  async ({company, jurisdiction}) => out(await post('/p/company-register-check/company', {company, jurisdiction: jurisdiction || 'Australia'})));
await s.connect(new StdioServerTransport());
