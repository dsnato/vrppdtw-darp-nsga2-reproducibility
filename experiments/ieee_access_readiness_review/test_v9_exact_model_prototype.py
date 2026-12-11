import json
import hashlib
import csv
import tempfile
import unittest
from pathlib import Path

from experiments.ieee_access_readiness_review.v9_exact_model_prototype import (
    ROOT, build_and_check_fixed_routes, read_cordeau_instance,
    time_relaxation, ride_relaxation, duration_relaxation, assess_bound_consistency,
)


class V9FixedRouteTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.instance = read_cordeau_instance(ROOT / 'instances/v9_ufrpe.txt')
        path = ROOT / 'experiments/article_vrppdtw/kpd_confirmatory_v9_30seeds/runs/v9_ufrpe/small/constraint_kpd3_search/seed_7_results.json'
        doc = json.loads(path.read_text(encoding='utf-8'))
        cls.routes = next(p['rotas'] for p in doc['pareto_front'] if p['distancia'] == 16.0 and p['tempo_total'] == 789.65)

    def test_known_route_accepted_and_independently_verified(self):
        result = build_and_check_fixed_routes(self.instance, self.routes)
        self.assertEqual(result['status'], 'Optimal')
        self.assertAlmostEqual(result['objective_km'], 16.0409, places=7)
        self.assertTrue(result['independent_audit']['is_feasible'])
        self.assertFalse(result['global_optimality_claim'])

    def test_known_route_survives_safe_arc_pruning(self):
        result = build_and_check_fixed_routes(self.instance, self.routes, prune_arcs=True)
        self.assertEqual(result['status'], 'Optimal')
        self.assertAlmostEqual(result['objective_km'], 16.0409, places=7)
        self.assertTrue(result['independent_audit']['is_feasible'])
        self.assertLess(result['arc_pruning']['arcs_after_per_vehicle'], result['arc_pruning']['arcs_before_per_vehicle'])

    def test_delivery_before_pickup_rejected(self):
        routes = [list(route) for route in self.routes]
        index = next(i for i, route in enumerate(routes) if 12 in route)
        p, d = routes[index].index(12), routes[index].index(28)
        routes[index][p], routes[index][d] = routes[index][d], routes[index][p]
        result = build_and_check_fixed_routes(self.instance, routes)
        self.assertEqual(result['status'], 'Infeasible')
        self.assertFalse(result['global_optimality_claim'])

    def test_constructive_reference_accepted(self):
        doc = json.loads((ROOT / 'instances/v9_ufrpe_known_solution.json').read_text(encoding='utf-8'))
        routes = [route['sequence_with_depots'] for route in doc['routes']]
        result = build_and_check_fixed_routes(self.instance, routes)
        self.assertEqual(result['status'], 'Optimal')
        self.assertTrue(result['independent_audit']['is_feasible'])

    def test_eight_historical_routes_from_four_methods(self):
        table = ROOT / 'experiments/ieee_access_readiness_review/auditoria_v9_precisao_30seeds/runs_recalculados.csv'
        with table.open(encoding='utf-8', newline='') as handle:
            rows = list(csv.DictReader(handle))
        methods = ('constraint_only', 'constraint_lite_search', 'constraint_ppdd_search', 'constraint_kpd3_search')
        selected = [r for r in rows if r['method'] in methods and int(r['seed']) in (1, 7)]
        self.assertEqual(len(selected), 8)
        for row in selected:
            with self.subTest(method=row['method'], seed=row['seed']):
                doc = json.loads((ROOT / row['result_path']).read_text(encoding='utf-8'))
                chosen = min((p for p in doc['pareto_front'] if p['viavel']),
                             key=lambda p: (float(p['violacoes']), float(p['distancia'])))
                result = build_and_check_fixed_routes(self.instance, chosen['rotas'])
                self.assertEqual(result['status'], 'Optimal')
                self.assertAlmostEqual(result['objective_km'], float(row['selected_recomputed_km']), places=7)
                self.assertTrue(result['independent_audit']['is_feasible'])

    def test_missing_request_rejected(self):
        routes = [[node for node in route if node not in (12, 28)] for route in self.routes]
        self.assertEqual(build_and_check_fixed_routes(self.instance, routes)['status'], 'Infeasible')

    def test_pickup_and_delivery_on_different_vehicles_rejected(self):
        routes = [list(route) for route in self.routes]
        first = next(i for i, route in enumerate(routes) if 12 in route)
        second = 1 - first
        routes[first].remove(28)
        routes[second].insert(1, 28)
        self.assertEqual(build_and_check_fixed_routes(self.instance, routes)['status'], 'Infeasible')

    def test_relaxation_bounds_cover_worst_window_endpoints(self):
        inst = self.instance
        for i in inst.nodes:
            for j in inst.nodes:
                n_i, n_j = inst.nodes[i], inst.nodes[j]
                m = time_relaxation(n_i.latest, n_i.service_time, inst.time_matrix[i][j], n_j.earliest)
                self.assertGreaterEqual(n_j.earliest + m + 1e-9, n_i.latest + n_i.service_time + inst.time_matrix[i][j])
        for request in inst.requests:
            p, d = inst.nodes[request.pickup_id], inst.nodes[request.delivery_id]
            m = ride_relaxation(d.latest, p.earliest, p.service_time, inst.max_ride_time)
            self.assertLessEqual(d.latest - p.earliest - p.service_time, inst.max_ride_time + m + 1e-9)
        start, end = inst.nodes[inst.start_depot_id], inst.nodes[inst.end_depot_id]
        m = duration_relaxation(end.latest, start.earliest, inst.max_route_duration)
        self.assertLessEqual(end.latest - start.earliest, inst.max_route_duration + m + 1e-9)

    def test_bound_consistency_is_not_a_certificate(self):
        self.assertEqual(assess_bound_consistency(None, 10.0, True), 'bound_unavailable')
        self.assertEqual(assess_bound_consistency(float('inf'), 10.0, True), 'bound_unavailable')
        self.assertEqual(assess_bound_consistency(9.0, 10.0, False), 'no_validated_incumbent')
        self.assertEqual(assess_bound_consistency(9.0, 10.0, True), 'consistent')
        self.assertEqual(assess_bound_consistency(11.0, 10.0, True), 'inconsistent')

    def test_fixed_route_artifacts_and_no_overwrite(self):
        with tempfile.TemporaryDirectory(dir=ROOT / 'experiments/ieee_access_readiness_review') as temp:
            bundle = Path(temp) / 'bundle'
            result = build_and_check_fixed_routes(self.instance, self.routes, artifact_dir=bundle)
            manifest = json.loads((bundle / 'manifest.json').read_text(encoding='utf-8'))
            saved = json.loads((bundle / 'result.json').read_text(encoding='utf-8'))
            self.assertEqual(manifest['status'], 'validated')
            self.assertEqual(manifest['scope'], 'fixed_routes_only')
            self.assertEqual(manifest['solver_options']['threads'], 1)
            self.assertEqual(manifest['solver_options']['time_limit'], 60)
            self.assertGreaterEqual(manifest['solver_options']['mip_rel_gap'], 0)
            self.assertGreater(manifest['solver_options']['mip_feasibility_tolerance'], 0)
            self.assertEqual(saved['objective_km'], result['objective_km'])
            self.assertEqual(manifest['hashes']['model_sha256'], hashlib.sha256((bundle / 'model.mps').read_bytes()).hexdigest())
            snapshot_path = bundle / 'instance_snapshot.json'
            self.assertEqual(manifest['hashes']['instance_snapshot_sha256'], hashlib.sha256(snapshot_path.read_bytes()).hexdigest())
            snapshot = json.loads(snapshot_path.read_text(encoding='utf-8'))
            self.assertEqual(snapshot['distance_matrix'], self.instance.distance_matrix.tolist())
            self.assertEqual(snapshot['time_matrix'], self.instance.time_matrix.tolist())
            self.assertEqual(len(snapshot['requests']), 16)
            self.assertTrue((bundle / 'solver.log').is_file())
            with self.assertRaises(FileExistsError):
                build_and_check_fixed_routes(self.instance, self.routes, artifact_dir=bundle)

    def test_v9_route_warm_start_under_short_time_limit(self):
        fixed = build_and_check_fixed_routes(self.instance, self.routes)
        with tempfile.TemporaryDirectory(dir=ROOT / 'experiments/ieee_access_readiness_review') as temp:
            folder = Path(temp) / 'warm'
            result = build_and_check_fixed_routes(self.instance, None, time_limit=0.01,
                allow_v9_exploratory=True, artifact_dir=folder,
                warm_start_routes=self.routes, warm_start_profiles=fixed['profiles'])
            self.assertEqual(result['status'], 'Time limit reached')
            self.assertTrue(result['solver_reported_incumbent_available'])
            self.assertEqual(result['independent_incumbent_validation'], 'passed')
            self.assertAlmostEqual(result['solver_reported_incumbent_objective'], 16.0409, places=7)
            self.assertFalse(result['global_optimality_claim'])


if __name__ == '__main__':
    unittest.main()
