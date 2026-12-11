"""Unit tests for the item-15 analysis metrics and the enumeration certification rule (9/12/2026)."""
import math
import unittest

from experiments.ieee_access_readiness_review.analisar_item15_20261209 import (
    coverage, igd_plus, nondominated, normalizer)
from experiments.ieee_access_readiness_review.enumerar_frente_item15_20261209 import certified

REF = [(0.0, 10.0), (5.0, 5.0), (10.0, 0.0)]


class TestMetrics(unittest.TestCase):
    def test_nondominated(self):
        self.assertEqual(nondominated([(1, 5), (2, 4), (2, 6), (3, 4), (1, 5)]), [(1, 5), (2, 4)])

    def test_igd_plus_zero_on_reference(self):
        self.assertAlmostEqual(igd_plus(REF, REF, normalizer(REF)), 0.0)

    def test_igd_plus_dominating_set_is_zero(self):
        self.assertAlmostEqual(igd_plus([(-1.0, -1.0)], REF, normalizer(REF)), 0.0)

    def test_igd_plus_known_value(self):
        # single point (5, 5): normalized (0.5, 0.5); refs (0,1),(0.5,0.5),(1,0) -> d+ = 0.5, 0, 0.5
        self.assertAlmostEqual(igd_plus([(5.0, 5.0)], REF, normalizer(REF)), 1.0 / 3.0)

    def test_igd_plus_only_counts_worse_components(self):
        v = igd_plus([(6.0, 6.0)], [(5.0, 5.0), (10.0, 0.0), (0.0, 10.0)], normalizer(REF))
        expected = (math.hypot(0.1, 0.1) + 0.6 + 0.6) / 3
        self.assertAlmostEqual(v, expected)

    def test_coverage(self):
        self.assertEqual(coverage(REF, REF), 1.0)
        self.assertAlmostEqual(coverage([(5.0, 5.0)], REF), 1 / 3)
        self.assertEqual(coverage([(5.0 + 1e-7, 5.0)], [(5.0, 5.0)]), 1.0)
        self.assertEqual(coverage([(5.001, 5.0)], [(5.0, 5.0)]), 0.0)


class TestCertified(unittest.TestCase):
    def test_rule(self):
        ok = {'stage1': {'status': 'Optimal'}, 'stage2': {'status': 'Optimal', 'independent_feasible': True}}
        self.assertTrue(certified(ok))
        self.assertFalse(certified({'stage1': {'status': 'Time limit reached'}, 'stage2': ok['stage2']}))
        self.assertFalse(certified({'stage1': {'status': 'Optimal'},
                                    'stage2': {'status': 'Optimal', 'independent_feasible': False}}))
        self.assertFalse(certified({'stage1': {'status': 'Optimal'}}))


if __name__ == '__main__':
    unittest.main()
