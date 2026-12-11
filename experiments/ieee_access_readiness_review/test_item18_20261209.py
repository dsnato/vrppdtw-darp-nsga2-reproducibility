"""Unit tests for item 18 (9/12/2026): tight-window rule, HV rule of the analysis, points reader, family rules."""
import json
import math
import tempfile
import unittest
from pathlib import Path

from experiments.ieee_access_readiness_review import analisar_item18_20261209 as A
from experiments.ieee_access_readiness_review.fixar_caixas_item18_20261209 import run_points
from experiments.ieee_access_readiness_review.gerar_janelas_apertadas_item18_20261209 import variant

BOX = {'lower': [0, 0, 0], 'reference': [10.0, 10.0, 10.0]}


class TestTightWindows(unittest.TestCase):
    def test_counts_and_widths(self):
        for slack in (0, 15):
            text, stats = variant('a2-16', slack)
            self.assertEqual(stats, {'outbound': 8, 'inbound': 8, 'unchanged': 0, 'clipped_at_zero': 0})
            nodes = [ln.split() for ln in text.splitlines()[1:]]
            widths = [int(f[6]) - int(f[5]) for f in nodes if 1 <= int(f[0]) <= 32]
            self.assertLessEqual(max(widths), 16 + slack)

    def test_deterministic(self):
        self.assertEqual(variant('b2-16', 0)[0], variant('b2-16', 0)[0])

    def test_only_open_end_changes(self):
        orig = [ln.split() for ln in Path(A.HERE.parents[1] / 'benchmarks/cordeau_darp/official/a2-16')
                .read_text(encoding='utf-8').splitlines()[1:] if ln.strip()]
        new = [ln.split() for ln in variant('a2-16', 0)[0].splitlines()[1:]]
        for o, n in zip(orig, new):
            self.assertEqual([float(x) for x in o[:5]], [float(x) for x in n[:5]])
            if int(o[6]) - int(o[5]) < 1440:
                self.assertEqual((int(o[5]), int(o[6])), (int(n[5]), int(n[6])))


class TestHV(unittest.TestCase):
    def test_empty_is_zero(self):
        r = A.hv([], BOX)
        self.assertEqual((r['hv'], r['outside'], r['best_distance']), (0.0, 0, None))

    def test_outside_excluded_and_counted(self):
        r = A.hv([(5.0, 5.0, 5.0), (11.0, 1.0, 1.0), (10.0, 1.0, 1.0)], BOX)
        self.assertEqual(r['outside'], 2)
        self.assertAlmostEqual(r['hv'], 0.125)
        self.assertEqual(r['best_distance'], 5.0)  # best distance over all feasible points, inside or not

    def test_dominated_points_do_not_change_hv(self):
        self.assertAlmostEqual(A.hv([(5.0, 5.0, 5.0), (6.0, 6.0, 6.0)], BOX)['hv'], 0.125)

    def test_union_of_boxes(self):
        self.assertAlmostEqual(A.hv([(5.0, 0.0, 0.0), (0.0, 5.0, 0.0)], BOX)['hv'], 0.75)


class TestRunPoints(unittest.TestCase):
    def test_curve_points_budget_filter(self):
        with tempfile.TemporaryDirectory() as d:
            Path(d, 'curve_points.json').write_text(json.dumps(
                {'points': [[1, 2, 3, 10], [4, 5, 6, 999], [0.5, 1, 1, 1000]]}), encoding='utf-8')
            self.assertEqual(run_points(Path(d)), {(1, 2, 3), (4, 5, 6)})

    def test_sidecar(self):
        with tempfile.TemporaryDirectory() as d:
            Path(d, 'neutral_evaluated.json').write_text(json.dumps(
                {'points': [{'objectives': [1, 2, 3]}, {'objectives': [1, 2, 3]}]}), encoding='utf-8')
            self.assertEqual(run_points(Path(d)), {(1, 2, 3)})

    def test_missing_raises(self):
        with tempfile.TemporaryDirectory() as d, self.assertRaises(FileNotFoundError):
            run_points(Path(d))


class TestFamily(unittest.TestCase):
    def rows(self, inst, seeds, right_better=True):
        out = []
        for i, s in enumerate(seeds):
            for m, v in ((A.LEFT, 0.5), (A.RIGHT, 0.5 + (0.01 * (i + 1) if right_better else 0.0))):
                out.append({'instance': inst, 'method': m, 'seed': s,
                            'hv': {'primary': {'hv': v, 'outside': 0, 'best_distance': 1.0}}})
        return out

    def test_missing_run_gives_p_one_and_keeps_family_size(self):
        seeds = list(range(1, 11))
        rows = self.rows('x', seeds) + self.rows('y', seeds)[:-1]
        fam = A.family(['x', 'y'], rows, seeds)
        self.assertEqual(len(fam), 2)
        self.assertFalse(fam[1]['evaluable'])
        self.assertEqual(fam[1]['p_holm'], 1.0)
        self.assertFalse(fam[1]['reject_at_alpha_holm'])

    def test_all_positive_rejects(self):
        seeds = list(range(1, 11))
        fam = A.family(['x'], self.rows('x', seeds), seeds)
        self.assertTrue(math.isclose(fam[0]['test']['p_value'], 2 / 2 ** 10))
        self.assertTrue(fam[0]['reject_at_alpha_holm'])
        self.assertGreater(fam[0]['bootstrap_descriptive']['lower'], 0)


class TestReserveBox(unittest.TestCase):
    def test_none_without_points(self):
        self.assertIsNone(A.fallback_box(set()))

    def test_margins(self):
        b = A.fallback_box({(1.0, 4.0, 2.0), (2.0, 1.0, 3.0)})
        self.assertEqual(b['calibration_maxima'], [2.0, 4.0, 3.0])
        self.assertEqual(b[A.ARMS['primary']]['reference'], [3.0, 6.0, 4.5])
        self.assertEqual([round(x, 9) for x in b[A.ARMS['sensitivity']]['reference']], [2.4, 4.8, 3.6])

    def test_all_zero_differences_give_p_one(self):
        seeds = list(range(1, 31))
        rows = [{'instance': 'z', 'method': m, 'seed': s, 'hv': {'primary': {'hv': 0.0}}}
                for s in seeds for m in (A.LEFT, A.RIGHT)]
        fam = A.family(['z'], rows, seeds)
        self.assertEqual(fam[0]['test']['p_value'], 1.0)
        self.assertFalse(fam[0]['reject_at_alpha_holm'])


if __name__ == '__main__':
    unittest.main()
