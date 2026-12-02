"""Two independent public Ethereum beacon nodes, read the same way, so every fact can be cross-checked.

    Lighthouse via PublicNode:   https://ethereum-beacon-api.publicnode.com
    Lodestar via ChainSafe:      https://lodestar-mainnet.chainsafe.io

Both are keyless and public, but neither keeps old states: attestation rewards are available only for
the last two or three epochs. So assurance has to be continuous: collect every epoch, keep the record.
"""
from __future__ import annotations

import json
import ssl
import time
import urllib.request

NODES = {"lighthouse": "https://ethereum-beacon-api.publicnode.com",
         "lodestar": "https://lodestar-mainnet.chainsafe.io"}
SLOTS_PER_EPOCH = 32


def _req(url: str, body=None, timeout: int = 120, tries: int = 6):
    data = json.dumps(body).encode() if body is not None else None
    last = None
    for i in range(tries):
        try:
            req = urllib.request.Request(url, data, {"content-type": "application/json", "User-Agent": "staking-assurance/1.0"})
            with urllib.request.urlopen(req, timeout=timeout, context=ssl.create_default_context()) as r:
                return json.loads(r.read())
        except Exception as e:  # noqa: BLE001  (network, HTTP and JSON errors are all retried, then reported)
            last = e
            time.sleep(10 * (i + 1))  # public nodes rate-limit (HTTP 429): back off, up to about 3.5 minutes
    raise RuntimeError(f"{url}: {last}")


class Beacon:
    def __init__(self, base: str):
        self.base = base.rstrip("/")

    def head_epoch(self) -> int:
        return int(_req(f"{self.base}/eth/v1/beacon/headers/head")["data"]["header"]["message"]["slot"]) // SLOTS_PER_EPOCH

    def finalized(self) -> dict:
        d = _req(f"{self.base}/eth/v1/beacon/states/finalized/finality_checkpoints")["data"]["finalized"]
        return {"epoch": int(d["epoch"]), "root": d["root"]}

    def validators(self, ids: list, state: str = "finalized") -> list[dict]:
        out = []
        for i in range(0, len(ids), 500):
            out += _req(f"{self.base}/eth/v1/beacon/states/{state}/validators", {"ids": [str(x) for x in ids[i:i + 500]]})["data"]
        return out

    def attestation_rewards(self, epoch: int, ids: list) -> dict:
        """{index: (head, target, source, inactivity)} actual rewards in gwei, plus the ideal rewards by
        effective balance."""
        total, ideal = {}, {}
        for i in range(0, len(ids), 500):  # PublicNode rate-limits one large request (HTTP 429); 500 at a time is served
            if i:
                time.sleep(1)
            d = _req(f"{self.base}/eth/v1/beacon/rewards/attestations/{epoch}", [str(x) for x in ids[i:i + 500]])["data"]
            for r in d["total_rewards"]:
                total[int(r["validator_index"])] = tuple(int(r.get(k) or 0) for k in ("head", "target", "source", "inactivity"))
            for r in d["ideal_rewards"]:
                ideal[int(r["effective_balance"])] = tuple(int(r.get(k) or 0) for k in ("head", "target", "source", "inactivity"))
        return {"total": total, "ideal": ideal}


def missed(r: tuple) -> dict:
    """What a validator missed in one epoch, from its actual rewards (head, target, source, inactivity).
    A missed source or target vote is penalised (negative); a missed or late head vote earns 0."""
    head, target, source, _ = r
    return {"source": source < 0, "target": target < 0, "head": head <= 0, "offline": source < 0 and target < 0 and head <= 0}


def shortfall_gwei(r: tuple, ideal: tuple) -> int:
    """Ideal minus actual attestation reward for the epoch: what was lost to missed or late votes."""
    return sum(ideal[:3]) - sum(r[:3])
