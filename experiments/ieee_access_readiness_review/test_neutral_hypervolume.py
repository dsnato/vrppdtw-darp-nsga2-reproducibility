import unittest
import itertools
import random
from experiments.ieee_access_readiness_review.neutral_hypervolume import hypervolume_3d


class NeutralHypervolumeTest(unittest.TestCase):
    def test_single_box_and_empty(self):
        self.assertAlmostEqual(hypervolume_3d([(1, 1, 1)], (0, 0, 0), (2, 2, 2)), 0.125)
        self.assertEqual(hypervolume_3d([], (0, 0, 0), (2, 2, 2)), 0.0)

    def test_overlap_and_dominated_point(self):
        points = [(0, 1, 1), (1, 0, 1), (1, 1, 1)]
        self.assertAlmostEqual(hypervolume_3d(points, (0, 0, 0), (2, 2, 2)), 0.375)

    def test_reject_outside_bounds(self):
        with self.assertRaises(ValueError):
            hypervolume_3d([(3, 1, 1)], (0, 0, 0), (2, 2, 2))

    def test_random_against_inclusion_exclusion_oracle(self):
        # Independent exact box-union formula; exponential but suitable for
        # validating small sets, not for production archives.
        rng = random.Random(20261125)
        for n in range(1, 8):
            for _ in range(30):
                points = [tuple(rng.random() for _ in range(3)) for _ in range(n)]
                expected = 0.0
                for size in range(1, n + 1):
                    for subset in itertools.combinations(points, size):
                        box = 1.0
                        for dim in range(3):
                            box *= 1.0 - max(p[dim] for p in subset)
                        expected += box if size % 2 else -box
                self.assertAlmostEqual(hypervolume_3d(points, (0, 0, 0), (1, 1, 1)), expected, places=10)


if __name__ == '__main__':
    unittest.main()
