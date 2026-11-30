# RPC assurance

Is the blockchain data your application reads correct, fresh and complete? This probes Ethereum RPC
providers with identical queries at identical blocks and judges them by quorum. Every failure is
classified, so "rate limited" is kept apart from "silently missing data". Telegraph's ranked
intelligence (`ONCHAIN_METRIC_VERIFY_GENERAL`) is one more independent attester.

```bash
python -m integrations.rpc_assurance.probe --out runs/today --rounds 6 --interval 20            # providers only, free
ANJOMAN_API_KEY=... python -m integrations.rpc_assurance.probe --out runs/today --telegraph     # with Telegraph, about $0.10
python -m integrations.rpc_assurance.probe --score runs/today
```

## Rules (`core.py`, unit-tested)

- **Quorum:** at least 3 providers return the value, and it is a strict majority of those that
  answered.
- **Labels:** each answer is **correct** (matches the quorum), **divergent** (differs from it), or an
  **error**. Error classes: rate_limited, archive_unavailable, missing_data (a `null` for data that
  exists), method_unsupported, needs_key, server_error, timeout, other.
- **Telegraph:** can complete a quorum when it agrees with providers. It never overrules one, and is
  never trusted alone.

## Output

- `observations.ndjson`: every answer.
- `rounds.ndjson`: heads and lags.
- `telegraph.ndjson`: each Telegraph answer, with its receipt and cost.
- `score.json`: the scorecard, divergences, strategies and Telegraph-against-quorum.

## Results

The first measured run of 11 public providers is reported in
[`eval/reports/2026-11-30-rpc-assurance.md`](../../eval/reports/2026-11-30-rpc-assurance.md).
