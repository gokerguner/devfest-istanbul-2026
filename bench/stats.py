"""Interval estimates and paired tests (PREREG §6).

Every randomized function takes an explicit seed; callers derive it with
bench.config.seed_from_name(test_name).
"""

from __future__ import annotations

import itertools
import math
from collections.abc import Sequence

import numpy as np
from scipy import stats

Z95 = 1.959963984540054  # two-sided 95% normal quantile


def wilson(k: int, n: int, z: float = Z95) -> tuple[float, float]:
    """Wilson score interval for k successes out of n."""
    if n == 0:
        return (0.0, 1.0)
    p = k / n
    denom = 1 + z**2 / n
    center = (p + z**2 / (2 * n)) / denom
    half = z * math.sqrt(p * (1 - p) / n + z**2 / (4 * n**2)) / denom
    return (max(0.0, center - half), min(1.0, center + half))


def paired_se_diff(b: int, c: int, n: int) -> float:
    """SE of the difference of two paired proportions from the discordant counts."""
    return math.sqrt((b + c) / n - ((b - c) / n) ** 2) / math.sqrt(n)


def unpaired_se_diff(p1: float, p2: float, n: int) -> float:
    """SE of the difference of two proportions if the samples were independent."""
    return math.sqrt(p1 * (1 - p1) / n + p2 * (1 - p2) / n)


def paired_bootstrap(
    d: Sequence[float], seed: int, B: int = 10_000, chunk: int = 1_000
) -> tuple[float, float]:
    """Percentile 95% interval of mean(d), resampling items with replacement."""
    x = np.asarray(d, dtype=float)
    rng = np.random.default_rng(seed)
    means = np.empty(B)
    for start in range(0, B, chunk):
        size = min(chunk, B - start)
        idx = rng.integers(0, len(x), size=(size, len(x)))
        means[start : start + size] = x[idx].mean(axis=1)
    lo, hi = np.percentile(means, [2.5, 97.5])
    return (float(lo), float(hi))


def mcnemar_exact(b: int, c: int) -> float:
    """Two-sided exact McNemar test: binomial test of b against b + c at 0.5."""
    if b + c == 0:
        return 1.0
    return float(stats.binomtest(b, b + c, 0.5).pvalue)


def sign_flip_test(
    d: Sequence[float], seed: int, B: int = 10_000, exhaustive_max_n: int = 16
) -> float:
    """Two-sided paired sign-flip test of mean(d) = 0.

    n <= 16: exact over all 2^n sign vectors.
    Otherwise Monte Carlo: p = (1 + #{|T*| >= |T|}) / (1 + B).
    """
    x = np.asarray(d, dtype=float)
    n = len(x)
    t_obs = abs(x.mean())
    tol = 1e-12
    if n <= exhaustive_max_n:
        signs = np.array(list(itertools.product((1.0, -1.0), repeat=n)))
        t_star = np.abs((signs * x).mean(axis=1))
        return float(np.mean(t_star >= t_obs - tol))
    rng = np.random.default_rng(seed)
    signs = rng.choice((-1.0, 1.0), size=(B, n))
    t_star = np.abs((signs * x).mean(axis=1))
    return float((1 + np.sum(t_star >= t_obs - tol)) / (1 + B))


def holm(pvals: Sequence[float]) -> list[float]:
    """Holm step-down adjusted p-values: running maximum, clipped at 1."""
    p = np.asarray(pvals, dtype=float)
    m = len(p)
    order = np.argsort(p, kind="stable")
    adjusted = np.empty(m)
    running = 0.0
    for rank, i in enumerate(order):
        running = max(running, (m - rank) * p[i])
        adjusted[i] = min(1.0, running)
    return adjusted.tolist()


def non_inferiority(ci_lo: float, margin: float) -> bool:
    """True if the lower CI bound of (new - reference) lies above the margin (e.g. -0.03)."""
    return ci_lo > margin
