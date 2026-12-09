"""Small statistics helpers, written out so the project needs no extra packages.

- wilson: a 95% confidence interval for a proportion;
- mcnemar_exact: the exact two-sided McNemar test for paired yes/no outcomes;
- cluster_bootstrap: a confidence interval for a difference between two modes, resampling
  whole cases, because the five runs of one case are not independent.
"""

import math
import random


def wilson(successes, n, z=1.96):
    """(low, high) of the Wilson score interval, as proportions."""
    if n == 0:
        return (0.0, 0.0)
    p = successes / n
    centre = (p + z * z / (2 * n)) / (1 + z * z / n)
    half = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / (1 + z * z / n)
    return (max(0.0, centre - half), min(1.0, centre + half))


def mcnemar_exact(only_first, only_second):
    """Two-sided p-value: pairs where only the first mode succeeded, and only the second."""
    n = only_first + only_second
    if n == 0:
        return 1.0
    k = min(only_first, only_second)
    tail = sum(math.comb(n, i) for i in range(k + 1)) / 2 ** n
    return min(1.0, 2 * tail)


def cluster_bootstrap(pairs_by_case, reps=10000, seed=7374):
    """95% interval of the mean difference (second minus first), resampling cases.

    pairs_by_case: {case: [(first, second), ...]} with outcomes 0 or 1.
    Returns (difference, low, high).
    """
    cases = sorted(pairs_by_case)
    if not cases:
        return (0.0, 0.0, 0.0)

    def mean_difference(sample):
        pairs = [pair for case in sample for pair in pairs_by_case[case]]
        return sum(second - first for first, second in pairs) / len(pairs)

    observed = mean_difference(cases)
    rng = random.Random(seed)
    values = sorted(mean_difference([rng.choice(cases) for _ in cases]) for _ in range(reps))
    return (observed, values[int(0.025 * reps)], values[int(0.975 * reps) - 1])


def cohen_kappa(first, second):
    """Agreement of two raters beyond chance, for two equal-length lists of labels."""
    n = len(first)
    if n == 0 or n != len(second):
        raise ValueError('need two label lists of the same, non-zero length')
    observed = sum(a == b for a, b in zip(first, second)) / n
    labels = set(first) | set(second)
    expected = sum((first.count(label) / n) * (second.count(label) / n) for label in labels)
    return 1.0 if expected == 1 else (observed - expected) / (1 - expected)


def percent(part, whole, digits=0):
    return '-' if whole == 0 else format(100 * part / whole, '.' + str(digits) + 'f') + '%'
