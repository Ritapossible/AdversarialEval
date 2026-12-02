"""Network service assurance: is each carrier delivering what the contract says, and which credit claims stand?
(use case 44)

For each circuit, from Statseeker reachability of the customer edge router (cdt_device ping_lost_percent,
5-minute values over the contract month):
- an outage interval is one with at least 99% loss (the contract's definition);
- outage intervals inside notified maintenance windows are excluded;
- an outage that starts on a day of severe weather at the site is excluded in full (force majeure).
  This needs evidence; without it the claim is "needs review", never guessed.

availability = 1 - counted outage intervals / intervals measured in the month (an interval with no data at
all, None, is neither up nor down). The credit is the highest tier the
availability falls below, as a percentage of the monthly charge.

Three ways to decide a claim, compared in the benchmark:
- "naive": availability only; ignores every exclusion. This is what a simple uptime report supports.
- "contract": applies maintenance exclusions, but can't settle force majeure: "needs review".
- "contract + evidence": also applies force majeure from verified weather evidence.
"""
from __future__ import annotations

from datetime import datetime, timedelta

INTERVAL_S = 300


def outages(loss: list, min_intervals: int = 1) -> list[tuple[int, int]]:
    """Contiguous runs of outage intervals as (start index, length), at least min_intervals long."""
    runs, start = [], None
    for i, x in enumerate(loss + [0]):
        down = isinstance(x, (int, float)) and x >= 99
        if down and start is None:
            start = i
        elif not down and start is not None:
            if i - start >= min_intervals:
                runs.append((start, i - start))
            start = None
    return runs


def day_of(month: str, index: int, utc_offset_hours: float = 0) -> str:
    """The calendar day of an interval at the site (the month's values start at 00:00 UTC on day 1)."""
    y, m = map(int, month.split("-"))
    return (datetime(y, m, 1) + timedelta(seconds=index * INTERVAL_S, hours=utc_offset_hours)).date().isoformat()


def maintenance_mask(month: str, windows: list[dict], n: int) -> set[int]:
    masked = set()
    for w in windows:
        h, mi = map(int, w["start"].split(":"))
        k = ((w["day"] - 1) * 1440 + h * 60 + mi) * 60 // INTERVAL_S
        masked.update(range(k, min(n, k + w["minutes"] * 60 // INTERVAL_S)))
    return masked


def credit(availability_pct: float, contract: dict) -> int:
    pct = 0
    for t in contract["credit_tiers"]:
        if availability_pct < t["below_pct"]:
            pct = max(pct, t["credit_pct"])
    return pct


def assess_claim(claim: dict, loss: list, contract: dict, mode: str, weather=None, material_only: bool = False) -> dict:
    """Decide one claim. mode: naive | contract | evidence. weather(claim, date) returns checked evidence.

    material_only (rule version 2) gates spending, never measurement: every outage still counts toward
    availability, but weather is bought only while the answer could still change the credit. Outages are
    asked about longest first; once counting or excluding all the unasked ones gives the same credit, the
    rest are counted without asking.
    contract["min_outage_intervals"] (default 1): the shortest run that counts as an outage."""
    n = sum(isinstance(x, (int, float)) for x in loss)  # intervals actually measured
    runs = outages(loss, contract.get("min_outage_intervals", 1))
    excluded, notes, review = set(), [], False
    if mode in ("contract", "evidence"):
        maint = maintenance_mask(claim["month"], claim.get("maintenance_notified", []), len(loss))
        for s, ln in runs:
            hit = set(range(s, s + ln)) & maint
            if hit:
                excluded |= hit
                notes.append(f"{len(hit) * 5} outage minutes inside notified maintenance")
        if claim["carrier_response"].get("reason") == "force_majeure":
            if mode == "contract":
                review = True
                notes.append("the carrier cites force majeure; without weather evidence this can't be settled")
            else:
                unasked = sorted(runs, key=lambda r: -r[1]) if material_only else list(runs)
                while unasked:
                    if material_only:
                        counted_now = sum(ln for _, ln in runs) - len(excluded)
                        rest = sum(ln for _, ln in unasked)
                        best = credit(round(100 * (1 - (counted_now - rest) / n), 3), contract)
                        worst = credit(round(100 * (1 - counted_now / n), 3), contract)
                        if best == worst:
                            notes.append(f"{len(unasked)} outage(s), {rest * 5} minutes, counted without buying "
                                         f"weather: no answer could change the credit")
                            break
                    s, ln = unasked.pop(0)
                    d = day_of(claim["month"], s, claim.get("utc_offset_hours", 0))
                    ev = weather(claim, d) if weather else None
                    if not ev or ev.get("check") != "verified":
                        review = True
                        notes.append(f"weather on {d}: {ev.get('check') if ev else 'none'}; a person decides")
                    elif ev.get("severe"):
                        excluded |= set(range(s, s + ln))
                        notes.append(f"severe weather verified on {d}: the {ln * 5}-minute outage is excluded")
                    else:
                        notes.append(f"no severe weather on {d} (verified): force majeure does not apply")
    counted = sum(ln for s, ln in runs) - len(excluded)
    availability = round(100 * (1 - counted / n), 3)
    pct = credit(availability, contract)
    if review:
        decision = "needs review"
    else:
        decision = "valid" if pct else "not valid"
    return {"claim": claim["claim"], "circuit": claim["circuit"], "mode": mode,
            "outage_minutes": sum(ln for s, ln in runs) * 5, "unmeasured_minutes": (len(loss) - n) * 5,
            "excluded_minutes": len(excluded) * 5,
            "availability_pct": availability, "credit_pct": pct if decision == "valid" else 0,
            "credit_usd": round(contract["monthly_charge_usd"] * pct / 100) if decision == "valid" else 0,
            "decision": decision, "notes": notes}
