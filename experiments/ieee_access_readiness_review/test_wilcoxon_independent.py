"""Small exact enumeration checks independent of subset-sum implementation."""
import itertools
import random
import unittest
from scripts.analyze_objective_reduction_validation import exact_wilcoxon, holm_adjust


def brute_p(diffs):
    values = [x for x in diffs if abs(x) > 1e-12]
    if not values:
        return 1.0
    ranks = []
    for x in values:
        smaller = sum(abs(y) < abs(x) - 1e-12 for y in values)
        tied = sum(abs(abs(y) - abs(x)) <= 1e-12 for y in values)
        ranks.append(smaller + (tied + 1) / 2)
    observed = abs(sum(r if x > 0 else -r for r, x in zip(ranks, values)))
    scores = [abs(sum(sign * rank for sign, rank in zip(signs, ranks)))
              for signs in itertools.product((-1, 1), repeat=len(values))]
    return sum(score >= observed - 1e-12 for score in scores) / len(scores)


class WilcoxonTest(unittest.TestCase):
    def test_enumeration_with_zeros_and_ties(self):
        rng = random.Random(20261125)
        for n in range(1, 9):
            for _ in range(30):
                values = [rng.choice((-3, -2, -1, 0, 1, 2, 3)) for _ in range(n)]
                self.assertAlmostEqual(exact_wilcoxon(values)['p_value'], brute_p(values))

    def test_holm_example_and_all_zero(self):
        results = [{'p_value': p} for p in (0.01, 0.04, 0.03)]
        holm_adjust(results)
        self.assertEqual([round(x['p_holm'], 2) for x in results], [0.03, 0.06, 0.06])
        self.assertEqual(exact_wilcoxon([0, 0])['p_value'], 1.0)


if __name__ == '__main__':
    unittest.main()
