"""Worked examples with known answers must be reproduced exactly."""

import numpy as np
import pytest
from scipy import stats as sps

from bench.config import seed_from_name
from bench.stats import (
    holm,
    mcnemar_exact,
    non_inferiority,
    paired_bootstrap,
    paired_se_diff,
    sign_flip_test,
    unpaired_se_diff,
    wilson,
)

SEED = seed_from_name("test_stats")


# Paired example: n = 1000, b = 60, c = 30.
def test_paired_example_se():
    assert round(paired_se_diff(60, 30, 1000) * 100, 3) == 0.944


def test_paired_example_unpaired_se():
    # Marginal accuracies 70% vs 67% (difference = (b - c) / n = 3 points).
    assert round(unpaired_se_diff(0.70, 0.67, 1000) * 100, 2) == 2.08


def test_paired_example_mcnemar():
    assert round(mcnemar_exact(60, 30), 4) == 0.0021


def test_mcnemar_small():
    assert round(mcnemar_exact(12, 4), 4) == 0.0768


def test_mcnemar_no_discordant_pairs():
    assert mcnemar_exact(0, 0) == 1.0


# Holm example with four p-values.
def test_holm_example():
    adjusted = holm([0.004, 0.011, 0.020, 0.040])
    assert adjusted == pytest.approx([0.016, 0.033, 0.040, 0.040])


def test_holm_keeps_input_order_and_clips():
    assert holm([0.9, 0.01, 0.5]) == pytest.approx([1.0, 0.03, 1.0])


# Sign-flip example, n = 4 (exhaustive).
def test_sign_flip_example_exact():
    assert sign_flip_test([0.10, 0.05, -0.02, 0.07], seed=SEED) == 0.25


def test_sign_flip_monte_carlo_is_seeded_and_bounded():
    rng = np.random.default_rng(1)
    d = rng.normal(0.02, 0.1, size=200)
    p1 = sign_flip_test(d, seed=SEED)
    assert p1 == sign_flip_test(d, seed=SEED)
    assert 1 / 10_001 <= p1 <= 1.0
    assert sign_flip_test(np.zeros(50), seed=SEED) == 1.0


@pytest.mark.parametrize("k,n", [(0, 10), (3, 10), (10, 10), (450, 900), (731, 900), (1, 1)])
def test_wilson_matches_reference(k, n):
    ref = sps.binomtest(k, n).proportion_ci(confidence_level=0.95, method="wilson")
    lo, hi = wilson(k, n)
    assert lo == pytest.approx(ref.low, abs=1e-9)
    assert hi == pytest.approx(ref.high, abs=1e-9)


def test_paired_bootstrap_seeded_and_sane():
    rng = np.random.default_rng(2)
    d = rng.normal(0.03, 0.2, size=300)
    lo, hi = paired_bootstrap(d, seed=SEED)
    assert (lo, hi) == paired_bootstrap(d, seed=SEED)
    assert lo < d.mean() < hi
    assert paired_bootstrap([0.5] * 20, seed=SEED) == pytest.approx((0.5, 0.5))


def test_non_inferiority():
    assert non_inferiority(-0.02, -0.03)
    assert not non_inferiority(-0.04, -0.03)


def test_seed_from_name_is_first_8_bytes_big_endian():
    import hashlib

    digest = hashlib.sha256(b"x").digest()
    assert seed_from_name("x") == int.from_bytes(digest[:8], "big")
