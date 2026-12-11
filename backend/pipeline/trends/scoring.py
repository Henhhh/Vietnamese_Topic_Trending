"""Main method for trend scoring: weighted sum of growth, article count, sources and novelty (0-100).

Every part is scaled to 0..1 before weighting. The weights and status thresholds are provisional
guesses, to be checked against the count-only baseline (P5-7).
"""
from __future__ import annotations

from math import log1p

WEIGHTS = {"growth": 0.4, "count": 0.3, "sources": 0.2, "novelty": 0.1}
GROWTH_CAP = 2.0     # +200% or more counts as full growth
RISING_AT = 0.5      # growth of +50% or more -> rising
FALLING_AT = -0.3    # growth of -30% or less -> falling


def growth_ratio(count: int, prev: int, min_baseline: int) -> float | None:
    """(count - prev) / prev, or None when the previous period is too small to say anything."""
    if prev < min_baseline:
        return None
    return (count - prev) / prev


def status_of(is_new: bool, growth: float | None) -> str:
    """new, rising, falling or stable from the growth against the previous period."""
    if is_new:
        return "new"
    if growth is None:
        return "stable"
    if growth >= RISING_AT:
        return "rising"
    if growth <= FALLING_AT:
        return "falling"
    return "stable"


def trend_score(count: int, max_count: int, source_count: int, source_total: int,
                growth: float | None, is_new: bool) -> float:
    """The 0-100 score: growth 40%, article count 30%, source count 20%, novelty 10%."""
    parts = {
        "growth": 0.0 if growth is None else min(max(growth, 0.0), GROWTH_CAP) / GROWTH_CAP,
        "count": log1p(count) / log1p(max_count) if max_count else 0.0,
        "sources": source_count / source_total if source_total else 0.0,
        "novelty": 1.0 if is_new else 0.0,
    }
    return round(100 * sum(WEIGHTS[k] * v for k, v in parts.items()), 2)
