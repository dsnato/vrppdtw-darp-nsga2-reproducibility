"""Experimental directed DARP MIP; only fixed-route validation is enabled."""
from __future__ import annotations
import json
import hashlib
import math
import os
import platform
import sys
import time as clock
import uuid
from dataclasses import asdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(Path(__file__).parent / 'solver_deps'))
sys.path.insert(0, str(ROOT))
import highspy
from src.independent_route_validator import validate_routes_independently
from src.instance_readers.cordeau_reader import read_cordeau_instance
from experiments.ieee_access_readiness_review.inspect_supervised_status import process_identity


def write_manifest(path, data):
    temporary = path.with_name(f'.{path.name}.{uuid.uuid4().hex}.tmp')
    with temporary.open('x', encoding='utf-8') as handle:
        json.dump(data, handle, indent=2, allow_nan=False)
    os.replace(temporary, path)


def time_relaxation(latest_i, service_i, travel_ij, earliest_j):
    return max(0.0, latest_i + service_i + travel_ij - earliest_j)


def ride_relaxation(latest_delivery, earliest_pickup, pickup_service, max_ride):
    return max(0.0, latest_delivery - earliest_pickup - pickup_service - max_ride)


def duration_relaxation(latest_end, earliest_start, max_duration):
    return max(0.0, latest_end - earliest_start - max_duration)


def shortest_travel_lower_bounds(inst):
    """All-node shortest travel paths ignore service; valid lower bounds for nonnegative inputs."""
    ids = tuple(sorted(inst.nodes))
    bounds = {(i, j): float(inst.time_matrix[i][j]) for i in ids for j in ids}
    if any(not math.isfinite(value) or value < 0 for value in bounds.values()):
        raise ValueError('Nonnegative finite travel times required for shortest-path bounds')
    if any(not math.isfinite(float(inst.nodes[i].service_time)) or float(inst.nodes[i].service_time) < 0 for i in ids):
        raise ValueError('Nonnegative service times required for shortest-path bounds')
    for i in ids:
        bounds[i, i] = 0.0
    for k in ids:
        for i in ids:
            for j in ids:
                bounds[i, j] = min(bounds[i, j], bounds[i, k] + bounds[k, j])
    return bounds


def assess_bound_consistency(lower_bound, incumbent, independently_validated, *, tolerance=1e-7):
    """Sanity check only; does not certify the solver's lower bound."""
    if lower_bound is None or not math.isfinite(lower_bound):
        return 'bound_unavailable'
    if not independently_validated or incumbent is None or not math.isfinite(incumbent):
        return 'no_validated_incumbent'
    allowance = tolerance * max(1.0, abs(lower_bound), abs(incumbent))
    return 'consistent' if lower_bound <= incumbent + allowance else 'inconsistent'


def build_and_check_fixed_routes(inst, routes, time_limit=60, *, allow_toy_free=False, artifact_dir=None, toy_warm_start=None, allow_v9_exploratory=False, warm_start_routes=None, warm_start_profiles=None, prune_arcs=False, break_vehicle_symmetry=False, strengthen_ride_lower_bound=False):
    """Fixed routes, small synthetic free cases, or explicitly bounded v9 pilot."""
    nodes = tuple(inst.customer_node_ids)
    start, end = inst.start_depot_id, inst.end_depot_id
    vehicles = range(inst.num_veiculos)
    free = routes is None
    toy_free = free and allow_toy_free and inst.metadata.get('test_only_synthetic') is True and len(nodes) <= 6
    v9_free = (free and allow_v9_exploratory and inst.metadata.get('instance_family') == 'ufrpe'
               and inst.source_path is not None and Path(inst.source_path).resolve() == (ROOT / 'instances/v9_ufrpe.txt').resolve()
               and len(nodes) == 32 and artifact_dir is not None and 0 < time_limit <= 60)
    if free and not (toy_free or v9_free):
        raise ValueError('Free search is restricted to small synthetic tests or an explicitly bounded, recorded v9 exploratory run')
    if toy_warm_start is not None and not toy_free:
        raise ValueError('Warm-start test is limited to synthetic free-search cases')
    if (warm_start_routes is None) != (warm_start_profiles is None):
        raise ValueError('Warm-start routes and profiles must be provided together')
    if warm_start_routes is not None and (not free or toy_warm_start is not None):
        raise ValueError('Route warm start requires free search and cannot be combined with another start')
    if break_vehicle_symmetry and not free:
        raise ValueError('Vehicle symmetry breaking is restricted to free-search models')
    if start == end or (routes is not None and len(routes) > inst.num_veiculos) or not nodes:
        raise ValueError('Prototype requires distinct depots, requests and valid fleet size')
    arcs = [(i, j) for i in (start, *nodes) for j in (*nodes, end) if i != j and (i, j) != (start, end)]
    arcs_before = len(arcs)
    lo = {i: float(inst.nodes[i].earliest) for i in (start, *nodes, end)}
    hi = {i: float(inst.nodes[i].latest) for i in (start, *nodes, end)}
    if any(not math.isfinite(lo[i]) or not math.isfinite(hi[i]) or lo[i] > hi[i] for i in lo):
        raise ValueError('Finite, ordered time windows required')
    if prune_arcs:
        reversed_pairs = {(request.delivery_id, request.pickup_id) for request in inst.requests}
        # Necessary conditions only: allow numerical slack and do not prune
        # merely because a travel time is zero.
        arcs = [(i, j) for i, j in arcs if (i, j) not in reversed_pairs and
                lo[i] + float(inst.nodes[i].service_time) + float(inst.time_matrix[i][j]) <= hi[j] + 1e-6]
    pruning = {'enabled': bool(prune_arcs), 'arcs_before_per_vehicle': arcs_before,
               'arcs_after_per_vehicle': len(arcs), 'temporal_slack': 1e-6 if prune_arcs else None}
    shortest_times = shortest_travel_lower_bounds(inst) if strengthen_ride_lower_bound else None
    h = highspy.Highs()
    h.setOptionValue('output_flag', False)
    h.setOptionValue('time_limit', float(time_limit))
    h.setOptionValue('threads', 1)
    option_names = ('time_limit', 'threads', 'random_seed', 'mip_rel_gap', 'mip_abs_gap',
                    'mip_feasibility_tolerance', 'primal_feasibility_tolerance')
    solver_options = {}
    for name in option_names:
        option_status, option_value = h.getOptionValue(name)
        if option_status != highspy.HighsStatus.kOk:
            raise ValueError(f'Unable to read solver option: {name}')
        solver_options[name] = option_value
    x = {(k, i, j): h.addBinary(obj=float(inst.distance_matrix[i][j])) for k in vehicles for i, j in arcs}
    used = {k: h.addBinary() for k in vehicles}
    assign = {(k, i): h.addBinary() for k in vehicles for i in nodes}
    time = {(k, i): h.addVariable(lb=lo[i], ub=hi[i]) for k in vehicles for i in (start, *nodes, end)}
    cap = float(inst.capacidade)
    load = {(k, i): h.addVariable(lb=0, ub=0 if i in (start, end) else cap) for k in vehicles for i in (start, *nodes, end)}
    order = {(k, i): h.addVariable(lb=1, ub=len(nodes)) for k in vehicles for i in nodes}
    for i in nodes:
        h.addConstr(sum(assign[k, i] for k in vehicles) == 1)
    if break_vehicle_symmetry:
        # All vehicles in ProblemInstance share fleet, capacity and time limits;
        # relabel the vehicle serving the first request as vehicle zero.
        h.addConstr(assign[0, inst.requests[0].pickup_id] == 1)
    for k in vehicles:
        h.addConstr(sum(x[k, i, j] for i, j in arcs if i == start) == used[k])
        h.addConstr(sum(x[k, i, j] for i, j in arcs if j == end) == used[k])
        m_duration = duration_relaxation(hi[end], lo[start], float(inst.max_route_duration))
        h.addConstr(time[k, end] - time[k, start] <= float(inst.max_route_duration) + m_duration * (1-used[k]))
        for i in nodes:
            h.addConstr(sum(x[k, a, b] for a, b in arcs if a == i) == assign[k, i])
            h.addConstr(sum(x[k, a, b] for a, b in arcs if b == i) == assign[k, i])
        for request in inst.requests:
            p, d = request.pickup_id, request.delivery_id
            h.addConstr(assign[k, p] == assign[k, d])
            h.addConstr(order[k, p] + 1 <= order[k, d] + len(nodes)*(1-assign[k, p]))
            m_ride = ride_relaxation(hi[d], lo[p], float(inst.nodes[p].service_time), float(inst.max_ride_time))
            h.addConstr(time[k, d] - time[k, p] - float(inst.nodes[p].service_time) <= float(inst.max_ride_time) + m_ride*(1-assign[k, p]))
            if shortest_times is not None:
                minimum = shortest_times[p, d]
                m_minimum = max(0.0, hi[p] + float(inst.nodes[p].service_time) + minimum - lo[d])
                h.addConstr(time[k, d] >= time[k, p] + float(inst.nodes[p].service_time) + minimum - m_minimum*(1-assign[k, p]))
        for i, j in arcs:
            if i in nodes and j in nodes:
                h.addConstr(order[k, i] - order[k, j] + len(nodes)*x[k, i, j] <= len(nodes)-1)
            travel = float(inst.time_matrix[i][j])
            service = float(inst.nodes[i].service_time)
            m_time = time_relaxation(hi[i], service, travel, lo[j])
            h.addConstr(time[k, j] >= time[k, i] + service + travel - m_time*(1-x[k, i, j]))
            demand = float(inst.nodes[j].demand)
            m_load = cap + abs(demand)
            h.addConstr(load[k, j] >= load[k, i] + demand - m_load*(1-x[k, i, j]))
            h.addConstr(load[k, j] <= load[k, i] + demand + m_load*(1-x[k, i, j]))
    if not free:
        for k in vehicles:
            route = routes[k] if k < len(routes) else []
            selected = set(zip(route, route[1:]))
            if route and (route[0] != start or route[-1] != end or any(a not in arcs for a in selected)):
                raise ValueError('Invalid fixed route arcs')
            for i, j in arcs:
                h.addConstr(x[k, i, j] == int((i, j) in selected))
    bundle = None
    if artifact_dir is not None:
        bundle = Path(artifact_dir)
        bundle.mkdir(parents=False, exist_ok=False)
        mode = 'v9_exploratory' if v9_free else 'synthetic_free' if free else 'fixed_routes'
        manifest = {'status': 'preparing', 'mode': mode,
                    'owner': {'pid': os.getpid(), 'creation_filetime': process_identity(os.getpid())},
                    'time_limit_seconds': time_limit, 'threads': 1, 'solver_version': h.version(),
                    'note': 'Partial bundle may remain after interruption. No automatic restart.'}
        write_manifest(bundle / 'manifest.json', manifest)
        h.setOptionValue('output_flag', True)
        h.setOptionValue('log_to_console', False)
        h.setOptionValue('log_file', str(bundle / 'solver.log'))
        model_path = bundle / 'model.mps'
        export_status = h.writeModel(str(model_path))
        if export_status == highspy.HighsStatus.kError or not model_path.is_file():
            h.setOptionValue('log_file', '')
            manifest.update({'status': 'failed', 'error': 'Model export failed'})
            write_manifest(bundle / 'manifest.json', manifest)
            raise RuntimeError('Model export failed; inspect preserved bundle')
        def digest(path):
            return hashlib.sha256(path.read_bytes()).hexdigest()
        snapshot = {'name': inst.name, 'start_depot_id': start, 'end_depot_id': end,
                    'vehicle_capacity': int(inst.vehicle_capacity), 'num_vehicles': int(inst.num_vehicles),
                    'planning_horizon': float(inst.planning_horizon), 'max_route_duration': float(inst.max_route_duration),
                    'max_ride_time': float(inst.max_ride_time),
                    'nodes': [asdict(inst.nodes[i]) for i in sorted(inst.nodes)],
                    'requests': [asdict(request) for request in inst.requests],
                    'distance_matrix': inst.distance_matrix.tolist(), 'time_matrix': inst.time_matrix.tolist(),
                    'metadata': inst.metadata}
        snapshot_path = bundle / 'instance_snapshot.json'
        snapshot_path.write_text(json.dumps(snapshot, indent=2, ensure_ascii=False, allow_nan=False), encoding='utf-8')
        sources = {'model_sha256': digest(model_path), 'prototype_sha256': digest(Path(__file__)),
                   'instance_snapshot_sha256': digest(snapshot_path),
                   'validator_sha256': digest(ROOT / 'src/independent_route_validator.py'),
                   'reader_sha256': digest(ROOT / 'src/instance_readers/cordeau_reader.py'),
                   'instance_class_sha256': digest(ROOT / 'src/problem_instance.py')}
        core_path = Path(highspy._core.__file__)
        if core_path.is_file():
            sources['highspy_binary_sha256'] = digest(core_path)
        source_path = Path(inst.source_path) if inst.source_path else None
        if source_path and source_path.is_file():
            sources['instance_sha256'] = digest(source_path)
        matrix = ROOT / 'instances/v9_ufrpe_matrix.json'
        if inst.metadata.get('instance_family') == 'ufrpe' and matrix.is_file():
            sources['matrix_file_sha256'] = digest(matrix)
        manifest.update({'status': 'running', 'python_version': sys.version, 'platform': platform.platform(), 'arc_pruning': pruning, 'vehicle_symmetry_breaking': bool(break_vehicle_symmetry), 'ride_time_lower_bound': bool(strengthen_ride_lower_bound),
                         'hashes': sources, 'model_export_status': str(export_status), 'solver_options': solver_options,
                         'note': 'Snapshot records data passed to this model. Hashes cover named files, not all dependencies. No global v9 optimality claim.'})
        write_manifest(bundle / 'manifest.json', manifest)
    wall_start, cpu_start = clock.perf_counter(), clock.process_time()
    try:
        if toy_warm_start is not None and h.setSolution(toy_warm_start) == highspy.HighsStatus.kError:
            raise ValueError('Synthetic warm start rejected by solver')
        if warm_start_routes is not None:
            warm_audit = validate_routes_independently(inst, warm_start_routes, warm_start_profiles, tolerance=1e-6)
            if not warm_audit.is_feasible or len(warm_start_routes) > inst.num_veiculos:
                raise ValueError('Route warm start failed independent feasibility audit')
            if break_vehicle_symmetry and inst.requests[0].pickup_id not in warm_start_routes[0]:
                raise ValueError('Symmetry-breaking warm start must assign the first request to vehicle zero')
            indices, values = [], []
            def put(var, value):
                indices.append(var.index)
                values.append(float(value))
            for k in vehicles:
                route = warm_start_routes[k] if k < len(warm_start_routes) else []
                profile = warm_start_profiles[k] if k < len(warm_start_profiles) else []
                chosen = set(zip(route, route[1:]))
                route_nodes = set(route[1:-1]) if route else set()
                if route and (route[0] != start or route[-1] != end or any(a not in arcs for a in chosen)):
                    raise ValueError('Invalid warm-start route arcs')
                positions = {node: pos for pos, node in enumerate(route[1:-1], start=1)}
                times = dict(zip(route, profile))
                loads, current = {}, 0.0
                for node in route[1:-1]:
                    current += float(inst.nodes[node].demand)
                    loads[node] = current
                for i, j in arcs:
                    put(x[k, i, j], int((i, j) in chosen))
                put(used[k], bool(route))
                for i in nodes:
                    put(assign[k, i], int(i in route_nodes))
                    put(order[k, i], positions.get(i, 1))
                for i in (start, *nodes, end):
                    put(time[k, i], times.get(i, lo[i]))
                    put(load[k, i], loads.get(i, 0))
            warm_status = h.setSolution(len(indices), indices, values)
            if warm_status == highspy.HighsStatus.kError:
                raise ValueError('Route warm start rejected by solver')
            if bundle:
                warm_data = {'routes': warm_start_routes, 'profiles': warm_start_profiles,
                             'independent_audit': warm_audit.to_dict(), 'set_solution_status': str(warm_status)}
                warm_file = bundle / 'warm_start.json'
                warm_file.write_text(json.dumps(warm_data, indent=2, allow_nan=False), encoding='utf-8')
                manifest['hashes']['warm_start_sha256'] = hashlib.sha256(warm_file.read_bytes()).hexdigest()
                write_manifest(bundle / 'manifest.json', manifest)
        if h.run() == highspy.HighsStatus.kError:
            raise RuntimeError('Solver returned an execution error')
    except (Exception, KeyboardInterrupt) as exc:
        if bundle:
            h.setOptionValue('log_file', '')
            manifest.update({'status': 'failed', 'error': f'{type(exc).__name__}: {exc}'})
            write_manifest(bundle / 'manifest.json', manifest)
        raise
    wall_elapsed, cpu_elapsed = clock.perf_counter()-wall_start, clock.process_time()-cpu_start
    if bundle:
        h.setOptionValue('log_file', '')
        manifest['status'] = 'auditing'
        write_manifest(bundle / 'manifest.json', manifest)
    status = h.getModelStatus()
    info = h.getInfo()
    solution = h.getSolution()
    def finite_or_none(value):
        value = float(value)
        return value if math.isfinite(value) else None
    result = {'status': h.modelStatusToString(status), 'fixed_routes': routes,
              'arc_pruning': pruning,
              'vehicle_symmetry_breaking': bool(break_vehicle_symmetry),
              'ride_time_lower_bound': bool(strengthen_ride_lower_bound),
              'solver_version': h.version(), 'time_limit_seconds': time_limit,
              'solver_wall_seconds': wall_elapsed, 'solver_cpu_seconds': cpu_elapsed,
              'global_optimality_claim': False,
              'solver_reported_incumbent_available': bool(solution.value_valid),
              'solver_reported_incumbent_objective': finite_or_none(h.getObjectiveValue()) if solution.value_valid else None,
              'solver_reported_lower_bound': finite_or_none(info.mip_dual_bound),
              'solver_reported_mip_gap': finite_or_none(info.mip_gap),
              'independent_incumbent_validation': 'not_checked'}
    if status != highspy.HighsModelStatus.kOptimal:
        if solution.value_valid:
            try:
                candidate_routes, candidate_profiles = [], []
                for k in vehicles:
                    active = {(i, j) for i, j in arcs if h.variableValue(x[k, i, j]) > 0.5}
                    if not active:
                        continue
                    route = [start]
                    while route[-1] != end and len(route) <= len(nodes) + 1:
                        next_nodes = [j for i, j in active if i == route[-1]]
                        if len(next_nodes) != 1:
                            raise ValueError('Invalid incumbent route')
                        route.append(next_nodes[0])
                    if route[-1] != end or len(active) != len(route)-1:
                        raise ValueError('Disconnected or cyclic incumbent')
                    candidate_routes.append(route)
                    candidate_profiles.append([h.variableValue(time[k, i]) for i in route])
                audit = validate_routes_independently(inst, candidate_routes, candidate_profiles, tolerance=1e-6)
                if not audit.is_feasible or not math.isclose(audit.total_distance, h.getObjectiveValue(), rel_tol=1e-9, abs_tol=1e-7):
                    raise ValueError('Incumbent failed independent feasibility or distance audit')
                result.update({'independent_incumbent_validation': 'passed', 'incumbent_routes': candidate_routes,
                               'incumbent_profiles': candidate_profiles, 'independent_audit': audit.to_dict()})
            except (ValueError, IndexError, KeyError, TypeError) as exc:
                result.update({'independent_incumbent_validation': 'failed', 'incumbent_audit_error': str(exc)})
        result['bound_consistency'] = assess_bound_consistency(
            result['solver_reported_lower_bound'], result['solver_reported_incumbent_objective'],
            result['independent_incumbent_validation'] == 'passed')
        if bundle:
            manifest.update({'status': 'solver_finished', 'solver_status': result['status'],
                             'note': manifest['note'] + ' Bound and reported gap are solver-reported, not independently verified.'})
            (bundle / 'result.json').write_text(json.dumps(result, indent=2, allow_nan=False), encoding='utf-8')
            write_manifest(bundle / 'manifest.json', manifest)
        return result
    if free:
        routes = []
        for k in vehicles:
            if h.variableValue(used[k]) < 0.5:
                routes.append([])
                continue
            active = {(i, j) for i, j in arcs if h.variableValue(x[k, i, j]) > 0.5}
            route = [start]
            while route[-1] != end and len(route) <= len(nodes) + 1:
                next_nodes = [j for i, j in active if i == route[-1]]
                if len(next_nodes) != 1:
                    raise ValueError('Invalid extracted route')
                route.append(next_nodes[0])
            if route[-1] != end or len(active) != len(route)-1:
                raise ValueError('Disconnected or cyclic route')
            routes.append(route)
        result['candidate_routes'] = routes
    profiles = [[h.variableValue(time[k, i]) for i in route] for k, route in enumerate(routes) if route]
    nonempty = [route for route in routes if route]
    audit = validate_routes_independently(inst, nonempty, profiles, tolerance=1e-6)
    result.update({'objective_km': h.getObjectiveValue(), 'profiles': profiles,
                   'independent_audit': audit.to_dict()})
    if not audit.is_feasible or not math.isclose(audit.total_distance, result['objective_km'], rel_tol=1e-9, abs_tol=1e-7):
        raise ValueError('Independent audit disagrees with fixed-route MIP')
    result['independent_incumbent_validation'] = 'passed'
    result['bound_consistency'] = assess_bound_consistency(
        result['solver_reported_lower_bound'], result['solver_reported_incumbent_objective'], True)
    if bundle:
        manifest.update({'status': 'validated', 'solver_status': result['status'],
                         'objective': result['objective_km'], 'mip_node_count': info.mip_node_count,
                         'scope': 'fixed_routes_only' if not free else 'v9_exploratory_only' if v9_free else 'synthetic_case_only'})
        (bundle / 'result.json').write_text(json.dumps(result, indent=2), encoding='utf-8')
        write_manifest(bundle / 'manifest.json', manifest)
    return result


def main():
    inst = read_cordeau_instance(ROOT / 'instances/v9_ufrpe.txt')
    saved = json.loads((ROOT / 'experiments/article_vrppdtw/kpd_confirmatory_v9_30seeds/runs/v9_ufrpe/small/constraint_kpd3_search/seed_7_results.json').read_text(encoding='utf-8'))
    candidate = next(p for p in saved['pareto_front'] if p['distancia'] == 16.0 and p['tempo_total'] == 789.65)
    result = build_and_check_fixed_routes(inst, candidate['rotas'])
    print(json.dumps({'status': result['status'], 'objective_km': result.get('objective_km'),
                      'independent_feasible': result.get('independent_audit', {}).get('is_feasible'),
                      'global_optimality_claim': False}, indent=2))
    if result['status'] != 'Optimal':
        raise SystemExit(1)


if __name__ == '__main__':
    main()
