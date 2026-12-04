"""Which drives to replace before they fail (use case #26): policies over a real Backblaze fleet snapshot.

Policies (bench/RULE-maintenance.md):
- run to failure: replace nothing early;
- Backblaze's SMART rule: replace every drive with any of SMART 5, 187, 188, 197, 198 above zero;
- learned risk: logistic regression fitted on an earlier quarter's snapshot and outcomes, ranking the fleet;
  replace the top-ranked drives within a budget;
- learned risk + investigator: NVIDIA Nemotron reads each top-ranked drive's readings and 14-day trend and
  says REPLACE_NOW or WATCH; only REPLACE_NOW is replaced.

Costs are assumptions, stated and the same for every policy: a planned replacement $300 (drive and
labour), an unplanned failure $1,000 (emergency swap, rebuild, risk to data). So a proactive replacement
pays only when at least 30% of replaced drives would really have failed.
"""
from __future__ import annotations

import math

import numpy as np

CRITICAL = ["smart_5_raw", "smart_187_raw", "smart_188_raw", "smart_197_raw", "smart_198_raw"]
PLANNED_USD, UNPLANNED_USD = 300, 1000


def rule_flag(d: dict) -> bool:
    return any((d.get(k) or 0) > 0 for k in CRITICAL)


def model_prior(train: dict) -> dict:
    """Smoothed failure share per model in the training window (unknown models get the fleet rate)."""
    n, f = {}, {}
    for d in train.values():
        n[d["model"]] = n.get(d["model"], 0) + 1
        f[d["model"]] = f.get(d["model"], 0) + bool(d["failed_on"])
    base = sum(f.values()) / max(1, sum(n.values()))
    k = 2000  # pseudo-drives of the fleet rate
    return {"_base": base, **{m: (f[m] + k * base) / (n[m] + k) for m in n}}


def growth(d: dict) -> float:
    h = d.get("history") or []
    if not h:
        return 0.0
    first = sum((h[0].get(k) or 0) for k in ("smart_5_raw", "smart_197_raw", "smart_198_raw"))
    now = sum((d.get(k) or 0) for k in ("smart_5_raw", "smart_197_raw", "smart_198_raw"))
    return max(0.0, now - first)


def features(d: dict, prior: dict) -> list[float]:
    x = [math.log1p(max(0.0, d.get(k) or 0)) for k in CRITICAL]
    x += [float(rule_flag(d)), (d.get("smart_9_raw") or 0) / 8760, (d.get("smart_194_raw") or 0) / 10,
          d.get("capacity_tb") or 0, math.log(prior.get(d["model"], prior["_base"])), math.log1p(growth(d)),
          float(d.get("smart_5_raw") is None)]
    return x


NAMES = [*CRITICAL, "any_critical", "power_on_years", "temp_c_10", "capacity_tb", "log_model_prior",
         "log1p_14d_growth", "smart_missing"]


def fit(X: np.ndarray, y: np.ndarray, l2: float = 1.0, iters: int = 50) -> dict:
    """Logistic regression by Newton's method on standardised features, positives weighted to balance."""
    mu, sd = X.mean(0), X.std(0) + 1e-9
    Z = np.hstack([np.ones((len(X), 1)), (X - mu) / sd])
    w = np.where(y == 1, (len(y) - y.sum()) / max(1, y.sum()), 1.0)
    b = np.zeros(Z.shape[1])
    for _ in range(iters):
        p = 1 / (1 + np.exp(-Z @ b))
        g = Z.T @ (w * (p - y)) + l2 * np.r_[0, b[1:]]
        H = (Z * (w * p * (1 - p))[:, None]).T @ Z + l2 * np.diag(np.r_[0, np.ones(len(b) - 1)])
        step = np.linalg.solve(H, g)
        b -= step
        if np.abs(step).max() < 1e-6:
            break
    return {"mu": mu.tolist(), "sd": sd.tolist(), "coef": b.tolist(), "names": NAMES}


def score(model: dict, X: np.ndarray) -> np.ndarray:
    Z = np.hstack([np.ones((len(X), 1)), (X - np.array(model["mu"])) / np.array(model["sd"])])
    return 1 / (1 + np.exp(-Z @ np.array(model["coef"])))


def outcome(replaced: set, failed: set, fleet: int) -> dict:
    caught, false = len(replaced & failed), len(replaced - failed)
    missed = len(failed - replaced)
    saving = caught * (UNPLANNED_USD - PLANNED_USD) - false * PLANNED_USD
    return {"replaced": len(replaced), "caught": caught, "false_alarms": false, "missed": missed,
            "recall": round(caught / max(1, len(failed)), 3), "precision": round(caught / max(1, len(replaced)), 3),
            "saving_vs_run_to_failure_usd": saving, "fleet": fleet}
