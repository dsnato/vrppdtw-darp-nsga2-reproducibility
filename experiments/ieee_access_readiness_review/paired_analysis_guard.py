"""Strict exploratory building blocks; not an approved confirmatory protocol."""
from __future__ import annotations

import math
import random
import statistics
from scripts.analyze_objective_reduction_validation import exact_wilcoxon, holm_adjust


def analyze_pair(rows, *, instance, left, right, expected_seeds, higher_is_better):
    """Compare a named pair with a complete, explicitly supplied seed roster.

    Each row has instance, method, seed, status and value. Positive signed
    differences and effects favor the right method for either metric direction.
    No missing, duplicate, failed or nonfinite observations are silently removed.
    """
    if left == right or not isinstance(higher_is_better, bool):
        raise ValueError('Distinct methods and an explicit metric direction are required')
    seeds = list(expected_seeds)
    if not seeds or len(set(seeds)) != len(seeds):
        raise ValueError('Expected seeds must be nonempty and unique')
    wanted = set(seeds)
    observed = {}
    for row in rows:
        if row['instance'] != instance or row['method'] not in (left, right):
            continue
        key = (row['method'], row['seed'])
        if row['seed'] not in wanted:
            raise ValueError(f'Unexpected seed: {key}')
        if key in observed:
            raise ValueError(f'Duplicate observation: {key}')
        value = row['value']
        if row['status'] != 'ok' or isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
            raise ValueError(f'Failed or invalid observation: {key}')
        observed[key] = float(value)
    required = {(method, seed) for method in (left, right) for seed in seeds}
    missing = required - set(observed)
    if missing:
        raise ValueError(f'Missing observations: {sorted(missing)}')
    sign = 1 if higher_is_better else -1
    differences = [sign * (observed[right, seed] - observed[left, seed]) for seed in seeds]
    if not all(math.isfinite(x) for x in differences):
        raise ValueError('Nonfinite paired difference')
    result = exact_wilcoxon(differences)
    return {'instance': instance, 'left': left, 'right': right, 'pairs': len(seeds),
            'differences_right_favorable_positive': differences, 'test': result}


def interaction_2x2(rows, *, instance, expected_seeds):
    """Return per-block (5D constraint - Pareto) - (2D constraint - Pareto).

    Inputs are HV values where higher is better. Each dimension is independently
    validated against the same explicit seed roster before contrasts are formed.
    """
    seeds = list(expected_seeds)
    two = analyze_pair(rows, instance=instance, left='factorial_2d_pareto',
                       right='factorial_2d_constraint', expected_seeds=seeds, higher_is_better=True)
    five = analyze_pair(rows, instance=instance, left='factorial_5d_pareto',
                        right='factorial_5d_constraint', expected_seeds=seeds, higher_is_better=True)
    differences = [b - a for a, b in zip(two['differences_right_favorable_positive'],
                                         five['differences_right_favorable_positive'])]
    if not all(math.isfinite(x) for x in differences):
        raise ValueError('Nonfinite interaction contrast')
    return {'instance': instance, 'pairs': len(seeds), 'interaction_5d_minus_2d': differences,
            'test': exact_wilcoxon(differences)}


def percentile_interval_paired_median(differences, *, bootstrap_seed, resamples=10000, confidence=0.95):
    """Percentile interval for median of paired differences; linear quantiles.

    Resamples whole difference blocks, not the two methods independently. Uses
    a private RNG and leaves global random state untouched. An interval from a
    small or discrete sample may be degenerate and is not a proof of certainty.
    """
    values = list(differences)
    if not values or any(isinstance(x, bool) or not isinstance(x, (int, float)) or not math.isfinite(x) for x in values):
        raise ValueError('Finite nonempty differences required')
    if isinstance(bootstrap_seed, bool) or not isinstance(bootstrap_seed, int):
        raise ValueError('An explicit integer bootstrap seed is required')
    if isinstance(resamples, bool) or not isinstance(resamples, int) or resamples < 2:
        raise ValueError('At least two bootstrap resamples are required')
    if isinstance(confidence, bool) or not isinstance(confidence, (int, float)) or not 0 < confidence < 1:
        raise ValueError('Confidence must be between 0 and 1')
    rng = random.Random(bootstrap_seed)
    n = len(values)
    medians = sorted(statistics.median([values[rng.randrange(n)] for _ in range(n)]) for _ in range(resamples))
    def quantile(q):
        position = (resamples - 1) * q
        low = math.floor(position)
        high = math.ceil(position)
        return medians[low] + (medians[high] - medians[low]) * (position - low)
    alpha = (1 - confidence) / 2
    return {'median_difference': statistics.median(values), 'lower': quantile(alpha),
            'upper': quantile(1 - alpha), 'confidence': confidence, 'resamples': resamples,
            'bootstrap_seed': bootstrap_seed, 'quantile': 'linear interpolation, (n-1)q', 'paired_blocks': n}


def adjust_family(tests):
    """Return fresh adjusted p-values for the full explicitly provided family."""
    family = [dict(p_value=t['test']['p_value']) for t in tests]
    if not family:
        raise ValueError('The hypothesis family must not be empty')
    holm_adjust(family)
    return [entry['p_holm'] for entry in family]
