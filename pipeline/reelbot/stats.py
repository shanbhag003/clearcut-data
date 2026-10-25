"""Small, dependency-free statistics helpers.

Every number shown in a reel comes from code like this, never from the LLM.
"""

from __future__ import annotations

import math
from dataclasses import dataclass


def normal_sf(z: float) -> float:
    """P(Z > z) for a standard normal."""
    return 0.5 * math.erfc(z / math.sqrt(2))


@dataclass
class ProportionTest:
    rate_a: float
    rate_b: float
    n_a: int
    n_b: int
    diff: float  # rate_a - rate_b
    p_value: float  # two-sided
    mde: float  # minimum detectable effect at 80% power, alpha 0.05


def two_proportion_test(hits_a: int, n_a: int, hits_b: int, n_b: int) -> ProportionTest:
    rate_a, rate_b = hits_a / n_a, hits_b / n_b
    pooled = (hits_a + hits_b) / (n_a + n_b)
    se = math.sqrt(pooled * (1 - pooled) * (1 / n_a + 1 / n_b)) or 1e-12
    z = (rate_a - rate_b) / se
    # 1.96 (alpha 0.05 two-sided) + 0.84 (80% power)
    mde = 2.8 * se
    return ProportionTest(rate_a, rate_b, n_a, n_b, rate_a - rate_b, 2 * normal_sf(abs(z)), mde)


def verdict_for_claim(test: ProportionTest, claim_direction: int, practical: float = 0.01) -> tuple[str, str]:
    """Verdict + confidence for a claim that group A is higher (+1) or lower (-1) than B.

    A non-significant result only counts as "MYTH" when the sample was big enough
    to have detected a meaningful effect; otherwise it is honestly "INCONCLUSIVE".
    """
    significant = test.p_value < 0.05
    supports = test.diff * claim_direction > 0
    if significant and supports and abs(test.diff) >= practical:
        conf = "HIGH" if test.p_value < 0.001 else "MEDIUM" if test.p_value < 0.01 else "LOW"
        return ("TRUE" if abs(test.diff) >= 3 * practical else "MOSTLY TRUE"), conf
    if significant and not supports:
        return "MYTH", "HIGH"
    if test.mde <= 0.03:
        return "MYTH", "HIGH"
    if test.mde <= 0.06:
        return "MYTH", "MEDIUM"
    return "INCONCLUSIVE", "LOW"


def format_p(p: float) -> str:
    return "< 0.001" if p < 0.001 else f"{p:.3f}" if p < 0.01 else f"{p:.2f}"
