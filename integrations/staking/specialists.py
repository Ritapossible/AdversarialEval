"""Score Telegraph specialists' answers about a validator's stake against two beacon nodes."""
from __future__ import annotations

GWEI_PER_ETH = 1_000_000_000


def answered_gwei(result) -> float | None:
    """The effective_balance in an answer, as a number (the intent's unit is gwei)."""
    v = result.get("effective_balance") if isinstance(result, dict) else result
    try:
        return None if v is None or isinstance(v, bool) else float(v)
    except (TypeError, ValueError):
        return None


def score(answer_gwei: float | None, truths: list[int]) -> str:
    """correct | unit_error | wrong | no_answer, against the finalized effective balances read around the ask."""
    if answer_gwei is None:
        return "no_answer"
    if any(abs(answer_gwei - t) <= 1 for t in truths):
        return "correct"
    if any(t and abs(answer_gwei * GWEI_PER_ETH - t) <= GWEI_PER_ETH / 1000 for t in truths):
        return "unit_error"
    return "wrong"
