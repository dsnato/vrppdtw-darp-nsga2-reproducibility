"""Unit tests for alns_item17_20261209 (item 17, ALNS inspired by Ropke and Pisinger 2006). Small and fast (a2-16, b2-16).

  python -m unittest experiments.ieee_access_readiness_review.test_alns_item17_20261209
"""
from __future__ import annotations

import json
import random
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
from experiments.ieee_access_readiness_review import alns_item17_20261209 as alns  # noqa: E402
from src.independent_route_validator import validate_routes_independently  # noqa: E402
from src.instance_readers.cordeau_reader import read_cordeau_instance  # noqa: E402
from src.route_schedule_optimizer import optimize_route_schedule  # noqa: E402

A2 = ROOT / 'benchmarks/cordeau_darp/official/a2-16'
B2 = ROOT / 'benchmarks/cordeau_darp/official/b2-16'


class _FixedRandom(random.Random):
    def __init__(self, value):
        super().__init__(0)
        self.value = value

    def random(self):
        return self.value


def _all_requests_once(solver, routes, bank):
    seen = []
    for route in routes:
        assert route[0] == solver.start and route[-1] == solver.end
        for node in route[1:-1]:
            if node in solver.pickups:
                req = solver.req_of_node[node]
                p, d = solver.requests[req]
                assert route.index(p) < route.index(d)
                seen.append(req)
    return sorted(seen + list(bank)) == list(range(solver.n))


class ALNSItem17Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.inst = read_cordeau_instance(A2)
        cls.inst_b = read_cordeau_instance(B2)
        cls.run_a = alns.ALNS(cls.inst, seed=7, max_evaluations=40).run()

    def _solver(self, seed=3, inst=None, budget=100):
        return alns.ALNS(inst or self.inst, seed=seed, max_evaluations=budget)

    def _greedy(self, solver):
        empty = [(solver.start, solver.end)] * solver.m
        return solver.insert(empty, list(range(solver.n)), 'basic_greedy', noise=False)

    # ---------------------------------------------------------------- operator set
    def test_insertion_operator_set(self):
        self.assertEqual(alns.insertion_operators(2), ('basic_greedy', 'regret_2'))
        self.assertEqual(alns.insertion_operators(3), ('basic_greedy', 'regret_2', 'regret_3'))
        self.assertEqual(alns.insertion_operators(6), ('basic_greedy', 'regret_2', 'regret_3', 'regret_4', 'regret_6'))

    def test_cooling_modes(self):
        self.assertEqual(alns.cooling_rate('paper', 999), alns.COOLING_RATE_PAPER)
        c = alns.cooling_rate('scaled', 999)
        self.assertAlmostEqual(c ** 999, alns.COOLING_RATE_PAPER ** alns.PAPER_ITERATIONS, places=12)

    # ---------------------------------------------------------------- feasibility machinery
    def test_quick_screen_is_only_a_necessary_condition(self):
        for inst in (self.inst, self.inst_b):
            solver = self._solver(inst=inst)
            routes, _ = self._greedy(solver)
            rng = random.Random(11)
            checked = 0
            for route in routes:
                reqs = sorted({solver.req_of_node[x] for x in route[1:-1]})
                for req in rng.sample(reqs, min(3, len(reqs))):
                    p, d = solver.requests[req]
                    base = tuple(x for x in route if x not in (p, d))
                    for i in range(1, len(base)):
                        for j in range(i, len(base)):
                            new = base[:i] + (p,) + base[i:j] + (d,) + base[j:]
                            if not solver.quick_screen(new):
                                ok, _ = solver.schedule(new)
                                self.assertFalse(ok, new)
                                checked += 1
            self.assertGreater(checked, 0)

    def test_best_insertion_matches_brute_force(self):
        solver = self._solver()
        routes, _ = self._greedy(solver)
        route = routes[0]
        reqs = sorted({solver.req_of_node[x] for x in route[1:-1]})[:3]
        for req in reqs:
            p, d = solver.requests[req]
            base = tuple(x for x in route if x not in (p, d))
            best = alns.INF
            for i in range(1, len(base)):
                for j in range(i, len(base)):
                    new = base[:i] + (p,) + base[i:j] + (d,) + base[j:]
                    res = optimize_route_schedule(self.inst, list(new))
                    m = res.metrics
                    load_ok = all(0 <= sum(solver.q[x] for x in new[:k + 1]) <= solver.cap for k in range(len(new)))
                    if load_ok and m.time_window_violation + m.ride_time_violation + m.route_duration_violation <= 1e-9:
                        best = min(best, solver.route_distance(new) - solver.route_distance(base))
            delta, new = solver.best_insertion(req, base)
            self.assertAlmostEqual(delta, best, places=9)
            self.assertAlmostEqual(solver.route_distance(new) - solver.route_distance(base), delta, places=9)

    # ---------------------------------------------------------------- removal operators
    def test_removal_operators_remove_whole_requests(self):
        solver = self._solver()
        routes, bank = self._greedy(solver)
        routes = [tuple(r) for r in routes]
        for op in alns.REMOVAL_OPERATORS:
            partial, removed = getattr(solver, op)(routes, 5)
            self.assertEqual(len(removed), 5, op)
            self.assertEqual(len(set(removed)), 5, op)
            left = {x for r in partial for x in r}
            for req in removed:
                p, d = solver.requests[req]
                self.assertNotIn(p, left)
                self.assertNotIn(d, left)
            self.assertTrue(_all_requests_once(solver, partial, list(bank) + removed), op)

    def test_worst_removal_with_y_zero_takes_largest_saving(self):
        solver = self._solver()
        routes, _ = self._greedy(solver)
        routes = [tuple(r) for r in routes]
        best_saving, best_req = -1.0, None
        for route in routes:
            for x in route[1:-1]:
                if x in solver.pickups:
                    req = solver.req_of_node[x]
                    p, d = solver.requests[req]
                    s = solver.route_distance(route) - solver.route_distance(tuple(y for y in route if y not in (p, d)))
                    if s > best_saving + 1e-12:
                        best_saving, best_req = s, req
        solver.rng = _FixedRandom(0.0)
        _, removed = solver.worst_removal(routes, 1)
        self.assertEqual(removed, [best_req])

    def test_shaw_relatedness_is_zero_for_itself(self):
        solver = self._solver()
        routes, _ = self._greedy(solver)
        times = solver._service_times([tuple(r) for r in routes])
        req = solver.req_of_node[routes[0][1]]
        self.assertEqual(solver.relatedness(req, req, times), 0.0)

    # ---------------------------------------------------------------- insertion operators
    def test_insertion_operators_produce_feasible_routes(self):
        solver = self._solver()
        routes, bank = self._greedy(solver)
        routes = [tuple(r) for r in routes]
        for op in solver.insertion_ops:
            for noise in (False, True):
                partial, removed = solver.random_removal(routes, 6)
                new, new_bank = solver.insert(partial, sorted(set(bank) | set(removed)), op, noise)
                self.assertTrue(_all_requests_once(solver, new, new_bank), op)
                for r in new:
                    self.assertTrue(solver.schedule(tuple(r))[0], (op, r))

    # ---------------------------------------------------------------- evaluation counting
    def test_evaluation_budget_is_exact(self):
        out = self.run_a
        self.assertEqual(out['evaluations_used'], 40)
        self.assertEqual(out['iterations'], 39)
        solver = self._solver(budget=1)
        routes, bank = self._greedy(solver)
        solver.evaluate(routes, bank)
        with self.assertRaises(alns.BudgetExhausted):
            solver.evaluate(routes, bank)
        self.assertEqual(solver.evaluations, 1)

    # ---------------------------------------------------------------- determinism
    def test_same_seed_same_run(self):
        again = alns.ALNS(self.inst, seed=7, max_evaluations=40).run()
        self.assertEqual(again['trace'], self.run_a['trace'])
        self.assertEqual(again['best'].routes, self.run_a['best'].routes)
        self.assertEqual(again['operator_usage'], self.run_a['operator_usage'])
        self.assertEqual(again['final_weights'], self.run_a['final_weights'])

    # ---------------------------------------------------------------- reported feasibility
    def test_reported_feasible_passes_independent_validator(self):
        for inst, out in ((self.inst, self.run_a), (self.inst_b, alns.ALNS(self.inst_b, seed=5, max_evaluations=30).run())):
            bf = out['best_feasible']
            if bf is None:
                self.assertFalse(out['best'].feasible)
                continue
            profiles = [optimize_route_schedule(inst, r).profile for r in bf.routes]
            self.assertEqual(profiles, bf.profiles)
            v = validate_routes_independently(inst, bf.routes, profiles, tolerance=1e-9)
            self.assertTrue(v.is_feasible)
            self.assertAlmostEqual(v.total_distance, bf.distance, places=9)
            self.assertEqual(bf.bank, ())

    # ---------------------------------------------------------------- runner
    def test_runner_exclusive_outputs(self):
        with tempfile.TemporaryDirectory() as tmp:
            out_dir = Path(tmp) / 'run'
            res = alns.execute(A2, out_dir, seed=3, max_evaluations=15)
            self.assertEqual(sorted(p.name for p in out_dir.iterdir()), ['result.json', 'started.json'])
            saved = json.loads((out_dir / 'result.json').read_text(encoding='utf-8'))
            self.assertEqual(saved['evaluations_used'], 15)
            self.assertEqual(saved['best_feasible_distance'], res['best_feasible_distance'])
            with self.assertRaises(FileExistsError):
                alns.execute(A2, out_dir, seed=3, max_evaluations=15)


if __name__ == '__main__':
    unittest.main()
