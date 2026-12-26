# MCP tools

- `survey.mjs`, `compare.mjs`, `evidence.mjs`: record requests made through the official Telegraph
  MCP (`@telegraphprotocol/telegraph-protocol-mcp`), with a hard spending limit.
- `cascade-mcp.mjs`: the Cascade MCP server, described below.

## Cascade MCP

A stdio MCP server that gives an agent what the [Cascade page](https://adversarialeval.vercel.app/cascade)
shows. Nothing is bought and no key is needed.

```
cd tools/mcp && npm ci
claude mcp add cascade -- node tools/mcp/cascade-mcp.mjs
```

| Tool | What it returns |
|---|---|
| `cascade_watch` | The Australian cyber incidents disclosed on the ASX that the watcher follows: company, date, headline, ASX link, later updates, and the share move against the ASX 200. |
| `cascade_changes` | What changed since a time: new incidents, new updates and market moves. |
| `cascade_share_reaction` | An ASX company's listing, market value and share move after a date, against the S&P/ASX 200. |
| `cascade_company` | A company's entry in its official register (GLEIF, Brreg or Sirene), including the registered office. |

The same data is available without MCP:
- https://adversarialeval.vercel.app/data/cascade/watch.json
- https://adversarialeval.vercel.app/data/cascade/feed.json
- https://adversarialeval.vercel.app/data/cascade/feed.xml (Atom)

A disclosure or a share move is never a finding of cause.
