"""Tests for the dependency-free statistics helpers."""

import pytest

from experiments.statsutil import (
    average_ranks,
    bootstrap_ci,
    pearson_r,
    rank_auc,
    spearman_rho,
    wilson_interval,
)


def test_pearson_perfect_positive():
    assert pearson_r([1, 2, 3, 4], [2, 4, 6, 8]) == pytest.approx(1.0)


def test_pearson_perfect_negative():
    assert pearson_r([1, 2, 3, 4], [8, 6, 4, 2]) == pytest.approx(-1.0)


def test_pearson_zero_variance():
    assert pearson_r([1, 1, 1], [1, 2, 3]) == 0.0


def test_average_ranks_ties():
    # [10, 20, 20, 30] → ranks [1, 2.5, 2.5, 4]
    assert average_ranks([10, 20, 20, 30]) == [1, 2.5, 2.5, 4]


def test_spearman_monotonic_nonlinear():
    # monotonic but non-linear → Spearman 1.0
    x = [1, 2, 3, 4, 5]
    y = [1, 8, 27, 64, 125]
    assert spearman_rho(x, y) == pytest.approx(1.0)


def test_spearman_reversed():
    assert spearman_rho([1, 2, 3], [3, 2, 1]) == pytest.approx(-1.0)


def test_spearman_known_value():
    # classic textbook example with one displaced pair
    x = [1, 2, 3, 4, 5]
    y = [1, 3, 2, 4, 5]
    # d = [0, -1, 1, 0, 0]; rho = 1 - 6*2 / (5*24) = 0.9
    assert spearman_rho(x, y) == pytest.approx(0.9)


def test_rank_auc_perfect_separation():
    scores = [1, 2, 3, 10, 11, 12]
    labels = [0, 0, 0, 1, 1, 1]
    assert rank_auc(scores, labels) == pytest.approx(1.0)


def test_rank_auc_no_separation():
    # identical scores → every pair is a tie → AUC 0.5
    assert rank_auc([5, 5, 5, 5], [0, 1, 0, 1]) == pytest.approx(0.5)


def test_rank_auc_known_value():
    # positives {3, 1}, negatives {2, 0}: wins 3>2, 3>0, 1>0 = 3 of 4 pairs
    assert rank_auc([3, 2, 1, 0], [1, 0, 1, 0]) == pytest.approx(0.75)


def test_rank_auc_requires_both_classes():
    with pytest.raises(ValueError):
        rank_auc([1, 2, 3], [1, 1, 1])


def test_bootstrap_ci_brackets_estimate():
    x = list(range(30))
    y = [v + (1 if v % 3 == 0 else -1) for v in x]
    rho = spearman_rho(x, y)
    lo, hi = bootstrap_ci(x, y, spearman_rho, n_boot=500)
    assert lo <= rho <= hi
    assert lo > 0.8  # strongly monotonic data → tight positive CI


def test_wilson_known_value():
    # 8/10 → [0.4902, 0.9433] (Wilson 1927; matches statsmodels proportion_confint)
    lo, hi = wilson_interval(8, 10)
    assert lo == pytest.approx(0.4902, abs=1e-4)
    assert hi == pytest.approx(0.9433, abs=1e-4)


def test_wilson_bounds_at_extremes():
    lo, hi = wilson_interval(10, 10)
    assert hi == pytest.approx(1.0)
    assert 0.69 < lo < 0.73  # 10/10 is not proof of 100%
    lo, hi = wilson_interval(0, 10)
    assert lo == pytest.approx(0.0)
    assert 0.27 < hi < 0.31


def test_wilson_rejects_bad_counts():
    with pytest.raises(ValueError):
        wilson_interval(1, 0)
    with pytest.raises(ValueError):
        wilson_interval(5, 4)
