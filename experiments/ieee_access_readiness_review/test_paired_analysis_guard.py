import math
import random
import unittest
from experiments.ieee_access_readiness_review.paired_analysis_guard import (analyze_pair, adjust_family,
    interaction_2x2, percentile_interval_paired_median)


def row(method, seed, value, status='ok'):
    return {'instance': 'case', 'method': method, 'seed': seed, 'value': value, 'status': status}


class PairGuardTest(unittest.TestCase):
    def analyze(self, rows, higher=True, seeds=(1, 2)):
        return analyze_pair(rows, instance='case', left='a', right='b', expected_seeds=seeds, higher_is_better=higher)

    def test_direction_and_seed_order(self):
        rows = [row('b', 2, 3), row('a', 1, 3), row('b', 1, 4), row('a', 2, 2)]
        self.assertEqual(self.analyze(rows)['differences_right_favorable_positive'], [1, 1])
        self.assertEqual(self.analyze(rows, higher=False)['differences_right_favorable_positive'], [-1, -1])

    def test_reject_missing_duplicate_unexpected(self):
        valid = [row('a', 1, 1), row('b', 1, 1), row('a', 2, 1), row('b', 2, 1)]
        for data in (valid[:-1], valid + [valid[0]], valid + [row('a', 3, 1)]):
            with self.assertRaises(ValueError): self.analyze(data)

    def test_reject_failure_and_nonfinite(self):
        for value, status in [(math.nan, 'ok'), (math.inf, 'ok'), (1, 'timeout'), (True, 'ok')]:
            with self.assertRaises(ValueError): self.analyze([row('a', 1, 1), row('b', 1, value, status)], seeds=(1,))

    def test_zero_and_family(self):
        t = self.analyze([row('a', 1, 1), row('b', 1, 1)], seeds=(1,))
        self.assertEqual(t['test']['n'], 0)
        self.assertEqual(adjust_family([t]), [1.0])
        with self.assertRaises(ValueError): adjust_family([])

    def test_reject_duplicate_expected(self):
        with self.assertRaises(ValueError): self.analyze([], seeds=(1, 1))

    def test_interaction_four_cells_and_direction(self):
        rows = [row('factorial_2d_pareto', 1, 1), row('factorial_2d_constraint', 1, 3),
                row('factorial_5d_pareto', 1, 2), row('factorial_5d_constraint', 1, 7)]
        result = interaction_2x2(rows, instance='case', expected_seeds=[1])
        self.assertEqual(result['interaction_5d_minus_2d'], [3])
        with self.assertRaises(ValueError): interaction_2x2(rows[:-1], instance='case', expected_seeds=[1])
        with self.assertRaises(ValueError): interaction_2x2(rows + [rows[0]], instance='case', expected_seeds=[1])

    def test_bootstrap_determinism_constant_and_rng_isolation(self):
        random.seed(983)
        state = random.getstate()
        a = percentile_interval_paired_median([2, 2, 2], bootstrap_seed=42, resamples=100)
        self.assertEqual(random.getstate(), state)
        self.assertEqual((a['lower'], a['median_difference'], a['upper']), (2, 2, 2))
        self.assertEqual(a, percentile_interval_paired_median([2, 2, 2], bootstrap_seed=42, resamples=100))
        b = percentile_interval_paired_median([-2, 1, 5, 8], bootstrap_seed=7, resamples=1000)
        self.assertEqual(b, percentile_interval_paired_median([-2, 1, 5, 8], bootstrap_seed=7, resamples=1000))
        self.assertLessEqual(b['lower'], b['upper'])

    def test_bootstrap_invalid_inputs(self):
        for values in ([], [math.nan], [math.inf], [True]):
            with self.assertRaises(ValueError): percentile_interval_paired_median(values, bootstrap_seed=1)
        with self.assertRaises(ValueError): percentile_interval_paired_median([1], bootstrap_seed=1, resamples=1)
        with self.assertRaises(ValueError): percentile_interval_paired_median([1], bootstrap_seed=True)
        with self.assertRaises(ValueError): percentile_interval_paired_median([1], bootstrap_seed=1, confidence=1)


if __name__ == '__main__': unittest.main()
