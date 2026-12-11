"""Small-set cross-check using inclusion-exclusion, not the production sweep."""
import itertools
import math
import random
import unittest

from experiments.ieee_access_readiness_review.neutral_hypervolume import hypervolume_3d


def inclusion_exclusion(points, lower, reference):
    volume = 0.0
    for count in range(1, len(points) + 1):
        for subset in itertools.combinations(points, count):
            corner = [max(p[i] for p in subset) for i in range(3)]
            box = math.prod((reference[i] - corner[i]) / (reference[i] - lower[i]) for i in range(3))
            volume += box if count % 2 else -box
    return volume


class IndependentHypervolumeTest(unittest.TestCase):
    def test_random_small_sets(self):
        rng = random.Random(41029)
        lower, reference = (-3.0, 2.0, 10.0), (7.0, 12.0, 30.0)
        for _ in range(300):
            points = [tuple(rng.uniform(lo, hi) for lo, hi in zip(lower, reference))
                      for _ in range(rng.randrange(7))]
            with self.subTest(points=points):
                self.assertAlmostEqual(hypervolume_3d(points, lower, reference),
                                       inclusion_exclusion(points, lower, reference), places=11)

    def test_duplicate_dominated_and_order(self):
        bounds = ((0., 0., 0.), (1., 1., 1.))
        base = [(0.2, 0.4, 0.5), (0.4, 0.2, 0.3)]
        extended = [base[1], base[0], base[0], (0.8, 0.8, 0.8)]
        self.assertAlmostEqual(hypervolume_3d(base, *bounds), hypervolume_3d(extended, *bounds))

    def test_empty_and_invalid_points(self):
        bounds = ((0., 0., 0.), (1., 1., 1.))
        self.assertEqual(hypervolume_3d([], *bounds), 0.)
        for point in [(1., 0.2, 0.3), (-0.1, 0.2, 0.3), (math.nan, 0.2, 0.3)]:
            with self.subTest(point=point), self.assertRaises(ValueError):
                hypervolume_3d([point], *bounds)


if __name__ == '__main__':
    unittest.main()
