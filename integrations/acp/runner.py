#!/usr/bin/env python3
"""Run the ACP seller or buyer through the official Virtuals ACP CLI (@virtuals-protocol/acp-cli).

    # the seller agent ("Telegraph Intelligence"): answers funded jobs until stopped or --max-jobs
    python -m integrations.acp.runner seller --config-dir DIR --out bench/out/acp/run1 [--max-jobs 5]

    # the buyer agent: finds the seller with ACP search, opens one job per target, funds it, checks
    # the deliverable itself, then completes (pays) or rejects (refund)
    python -m integrations.acp.runner buyer --config-dir DIR --out bench/out/acp/run1 \
        --search "Telegraph Intelligence" pkg:npm/minimist@1.2.5 ...

Each role uses its own CLI config folder (the CLI keeps one active agent per folder), so the two
agents can run at the same time. Keys never pass through this code: the CLI signs with its own
keystore. Every step is appended to <out>/<role>.ndjson as it happens; the seller keeps its own
state in <out>/seller-state.json so a restart never answers a job twice.

Environment: ACP_BIN (the acp executable), ANJOMAN_API_KEY for the seller (or the session proxy),
NODE_USE_ENV_PROXY / NODE_EXTRA_CA_CERTS where a proxy is needed.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import threading
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
from integrations.acp.core import (OFFERING_NAME, PRICE_USD, build_deliverable, buyer_review,  # noqa: E402
                                   read_requirement)

BASE = 8453  # Base mainnet
USDC_UNITS = 1_000_000


class CliError(Exception):
    pass


class Cli:
    """A thin wrapper: one acp command, --json, parsed. Nothing secret is passed or printed."""

    def __init__(self, config_dir: str, acp_bin: str | None = None, timeout: int = 900):
        self.env = {**os.environ, "ACP_CONFIG_DIR": config_dir}
        self.env.pop("IS_TESTNET", None)
        self.bin, self.timeout = acp_bin or os.environ.get("ACP_BIN", "acp"), timeout

    approvals: Path | None = None  # where approval links are written as soon as they appear

    def __call__(self, *args: str) -> dict:
        """Run one command. stderr is read live: an approval link the CLI asks a person to open is
        printed and saved at once, instead of being hidden until the command gives up."""
        p = subprocess.Popen([self.bin, *args, "--json"], env=self.env, stdout=subprocess.PIPE,
                             stderr=subprocess.PIPE, text=True)
        err_lines: list[str] = []
        seen: set[str] = set()

        def read_err():
            for line in p.stderr:
                err_lines.append(line)
                m = re.search(r"https?://\S*approve\S*", line)
                ident = re.search(r"Approval(?: ID:)?\s+([0-9a-f]{8}-[0-9a-f-]{27})", line)
                url = m.group(0) if m else (
                    f"https://app.virtuals.io/wallet/approve-transaction?id={ident.group(1)}" if ident else None)
                if url and url not in seen:
                    seen.add(url)
                    msg = f"APPROVAL NEEDED ({' '.join(args[:2])}): {url}"
                    print(msg, flush=True)
                    if self.approvals:
                        with open(self.approvals, "a") as f:
                            f.write(time.strftime("%H:%M:%SZ ", time.gmtime()) + msg + "\n")
        t = threading.Thread(target=read_err, daemon=True)
        t.start()
        try:
            out, _ = p.communicate(timeout=self.timeout)
        except subprocess.TimeoutExpired:
            p.kill()
            raise CliError(f"acp {' '.join(args[:2])}: no result in {self.timeout}s; "
                           f"stderr: {''.join(err_lines)[-300:]}")
        t.join(timeout=2)
        out = (out or "").strip()
        try:
            body = json.loads(out.splitlines()[-1]) if out else {}
        except (json.JSONDecodeError, IndexError):
            body = {"raw": out[-400:]}
        if p.returncode != 0 or (isinstance(body, dict) and body.get("error")):
            raise CliError(f"acp {' '.join(args[:2])}: {body.get('error') if isinstance(body, dict) else out[-1500:]}"
                           f" | {''.join(err_lines).strip()[-300:]}")
        return body

    def jobs(self) -> list[dict]:
        return self("job", "list").get("jobs", [])

    def history(self, job_id: str, chain: int = BASE) -> dict:
        return self("job", "history", "--job-id", str(job_id), "--chain-id", str(chain))


def requirement_of(history: dict):
    for e in history.get("entries", []):
        if e.get("kind") != "system" and e.get("contentType") == "requirement":
            return e.get("content")
    return None


def deliverable_of(history: dict):
    """The submitted deliverable: a 'deliverable' message, or the submitted event's payload."""
    for e in reversed(history.get("entries", [])):
        if e.get("kind") != "system" and e.get("contentType") in ("deliverable", "submission"):
            return e.get("content")
        ev = e.get("event") or {}
        if e.get("kind") == "system" and "submit" in str(ev.get("type", "")).lower():
            for k in ("deliverable", "content", "data"):
                if ev.get(k):
                    return ev[k]
    return None


def log(out: Path, role: str, rec: dict) -> None:
    rec = {"time_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), **rec}
    with open(out / f"{role}.ndjson", "a") as f:
        f.write(json.dumps(rec) + "\n")
    print(json.dumps(rec)[:300], flush=True)


# ---------------------------------------------------------------- seller
def run_seller(cli: Cli, out: Path, max_jobs: int, poll: int, idle_exit: int, guard_fn, src) -> None:
    state_path = out / "seller-state.json"
    state = json.loads(state_path.read_text()) if state_path.exists() else {"budget_set": [], "submitted": []}
    save = lambda: state_path.write_text(json.dumps(state, indent=1) + "\n")  # noqa: E731
    me = None
    idle_since = time.time()
    while len(state["submitted"]) < max_jobs:
        try:
            jobs = cli.jobs()
        except CliError as e:
            log(out, "seller", {"error": str(e)[:300]})
            time.sleep(poll)
            continue
        acted = False
        for j in jobs:
            jid, status = str(j.get("onChainJobId")), str(j.get("jobStatus", "")).lower()
            if me and str(j.get("providerAddress", "")).lower() != me:
                continue
            if status == "open" and jid not in state["budget_set"]:
                h = cli.history(jid, j.get("chainId", BASE))
                target, why = read_requirement(requirement_of(h))
                if target is None:
                    cli("message", "send", "--job-id", jid, "--chain-id", str(j.get("chainId", BASE)), "--content", why)
                    log(out, "seller", {"job": jid, "step": "refused", "reason": why})
                else:
                    cli("provider", "set-budget", "--job-id", jid, "--amount", f"{PRICE_USD:.2f}",
                        "--chain-id", str(j.get("chainId", BASE)))
                    log(out, "seller", {"job": jid, "step": "budget_set", "target": target, "usd": PRICE_USD})
                state["budget_set"].append(jid)
                save()
                acted = True
            elif status == "funded" and jid not in state["submitted"]:
                h = cli.history(jid, j.get("chainId", BASE))
                target, why = read_requirement(requirement_of(h))
                if target is None:
                    continue
                t0 = time.time()
                status_code, g = guard_fn(json.dumps({"target": target}).encode(), src)
                d = build_deliverable(target, status_code, g)
                cli("provider", "submit", "--job-id", jid, "--deliverable", json.dumps(d, separators=(",", ":")),
                    "--chain-id", str(j.get("chainId", BASE)))
                state["submitted"].append(jid)
                save()
                log(out, "seller", {"job": jid, "step": "submitted", "target": target, "decision": d["decision"],
                                    "check": d["check"], "telegraph": d["telegraph"],
                                    "seconds": round(time.time() - t0, 1)})
                acted = True
        if acted:
            idle_since = time.time()
        elif idle_exit and time.time() - idle_since > idle_exit:
            log(out, "seller", {"step": "stopped", "reason": f"idle for {idle_exit}s"})
            return
        time.sleep(poll)
    log(out, "seller", {"step": "stopped", "reason": f"--max-jobs {max_jobs} reached"})


# ---------------------------------------------------------------- buyer
def wait_status(cli: Cli, jid: str, want: set[str], timeout: int, poll: int) -> dict:
    end = time.time() + timeout
    while time.time() < end:
        h = cli.history(jid)
        if str(h.get("status", "")).lower() in want:
            return h
        time.sleep(poll)
    raise TimeoutError(f"job {jid}: no {sorted(want)} within {timeout}s")


def find_seller(cli: Cli, search: str, seller_wallet: str | None) -> dict:
    """ACP search first. New agents start unlisted (sandbox), so a known wallet is the fallback, and
    the record says which one was used."""
    found = cli("browse", search)
    agents = found.get("agents") or found.get("data") or found.get("results") or []
    for a in agents:
        wallet = str(a.get("walletAddress") or a.get("wallet_address") or "").lower()
        offers = [o.get("name") for o in a.get("offerings") or []]
        if OFFERING_NAME in offers and (not seller_wallet or wallet == seller_wallet.lower()):
            return {"wallet": wallet, "name": a.get("name"), "offerings": offers, "found_by": "acp browse"}
    if seller_wallet:
        return {"wallet": seller_wallet.lower(), "name": None, "offerings": [OFFERING_NAME],
                "found_by": f"known wallet (acp browse '{search}' returned {len(agents)} agents)"}
    raise CliError(f"no agent offering '{OFFERING_NAME}' found by ACP search '{search}'")


def run_buyer(cli: Cli, out: Path, targets: list[str], search: str, seller_wallet: str | None, max_usd: float,
              timeout: int, poll: int, src) -> None:
    seller = find_seller(cli, search, seller_wallet)
    log(out, "buyer", {"step": "discovered", "search": search, **seller})
    spent = 0.0
    for t in targets:
        rec = {"target": t}
        try:
            r = cli("client", "create-job", "--provider", seller["wallet"], "--offering-name", OFFERING_NAME,
                    "--requirements", json.dumps({"target": t}), "--chain-id", str(BASE))
            jid = str(r.get("jobId"))
            rec["job"] = jid
            log(out, "buyer", {**rec, "step": "created"})
            h = wait_status(cli, jid, {"budget_set"}, timeout, poll)
            budget = next((j for j in cli.jobs() if str(j.get("onChainJobId")) == jid), {}).get("budget")
            usd = int(budget) / USDC_UNITS if budget else PRICE_USD
            if usd > PRICE_USD + 1e-9 or spent + usd > max_usd + 1e-9:
                log(out, "buyer", {**rec, "step": "not_funded", "reason": f"budget ${usd} over the price or the cap"})
                continue
            cli("client", "fund", "--job-id", jid, "--amount", f"{usd:.2f}", "--chain-id", str(BASE))
            spent += usd
            log(out, "buyer", {**rec, "step": "funded", "usd": usd})
            h = wait_status(cli, jid, {"submitted"}, timeout, poll)
            ok, why, own = buyer_review(t, deliverable_of(h), src)
            cli("client", "complete" if ok else "reject", "--job-id", jid, "--chain-id", str(BASE),
                "--reason", why[:240])
            if not ok:
                spent -= usd  # escrow goes back to the buyer
            log(out, "buyer", {**rec, "step": "completed" if ok else "rejected", "reason": why, "buyer_check": own,
                               "deliverable": deliverable_of(h)})
            final = cli.history(jid)
            (out / f"job-{jid}.json").write_text(json.dumps(final, indent=1) + "\n")
        except (CliError, TimeoutError) as e:
            log(out, "buyer", {**rec, "step": "error", "error": str(e)[:3000]})
    log(out, "buyer", {"step": "done", "paid_usd": round(spent, 2)})


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("role", choices=["seller", "buyer"])
    ap.add_argument("targets", nargs="*")
    ap.add_argument("--config-dir", required=True)
    ap.add_argument("--out", required=True, type=Path)
    ap.add_argument("--max-jobs", type=int, default=10)
    ap.add_argument("--idle-exit", type=int, default=0, help="seller: stop after this many idle seconds")
    ap.add_argument("--search", default="Telegraph Intelligence")
    ap.add_argument("--seller-wallet")
    ap.add_argument("--max-usd", type=float, default=0.10)
    ap.add_argument("--timeout", type=int, default=900)
    ap.add_argument("--poll", type=int, default=10)
    a = ap.parse_args()
    a.out.mkdir(parents=True, exist_ok=True)
    from verify.sources import LiveSources
    src = LiveSources(None, timeout=20)
    cli = Cli(a.config_dir)
    cli.approvals = a.out / "approvals.txt"
    if a.role == "seller":
        from verify.guard import Budget, anjoman_ask, guard
        budget = Budget(float(os.environ.get("ACP_TELEGRAPH_MAX_USD", "0.20")))
        key = os.environ.get("ANJOMAN_API_KEY", "proxy-injected")
        miner = os.environ.get("ACP_TELEGRAPH_MINER")  # a named miner, or the ranked route when unset
        ask = (lambda t, k: anjoman_ask(t, k, miner=miner)) if miner else None
        log(a.out, "seller", {"step": "started", "telegraph_route": f"miner {miner}" if miner else "ranked route"})
        run_seller(cli, a.out, a.max_jobs, a.poll, a.idle_exit,
                   lambda body, s: guard(body, s, budget, ask=ask, key=key), src)
    else:
        if not a.targets:
            sys.exit("give at least one target purl")
        run_buyer(cli, a.out, a.targets, a.search, a.seller_wallet, a.max_usd, a.timeout, a.poll, src)


if __name__ == "__main__":
    main()
