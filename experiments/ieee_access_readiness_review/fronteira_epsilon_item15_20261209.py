"""Item 15 (Péricles): exact bi-objective reference front (distance x passenger inconvenience) by the epsilon-constraint
method, on small instances (v9_ufrpe, a2-16, b2-16). New dated module (9/12/2026); the arc/time/load/MTZ model is the one
of v9_exact_model_prototype.py (not edited, not imported for building), extended with the article's inconvenience.

Inconvenience, as in src/passenger_service_metrics.py:
    I = sum over requests r of [ max(0, (S_d - S_p - s_p) - T_pd) + |S_pref - mid_pref| ]
where S_i is the service start at node i, s_p the pickup service time, T_pd the direct travel time, and pref the node of
the narrowest window of the request (pickup on ties; no deviation term if the narrowest window spans the horizon).
Model: vehicle-independent S_i linked to time[k, i] when assign[k, i] = 1; excess e_r >= ..., e_r >= 0; dev_r >= +-(...).
Every epsilon point is solved lexicographically:
    stage 1: min distance  s.t. I <= eps
    stage 2: min I         s.t. I <= eps, distance <= d1 + tol (d1 = stage-1 incumbent)
The returned routes/profiles are audited by src.independent_route_validator and I is recomputed by
calculate_passenger_service_metrics from the profiles. Status, bound and gap are solver-reported (HiGHS, 1 thread);
"optimal" means optimal for this model and the solver tolerances, not an independent proof.

Caveat for comparisons with the NSGA-II: the decoder builds adjacent pickup-delivery blocks and schedules heuristically;
the MIP searches all routes and optimizes the schedule. The exact front is a reference for this model, not for the
decoder's search space.

  python -m experiments.ieee_access_readiness_review.fronteira_epsilon_item15_20261209 --instance <path> \
      --mode endpoints|point --eps <value> --time-limit <s> --output-dir <new dir>
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import platform
import sys
import time as clock
from pathlib import Path
from types import SimpleNamespace

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(HERE / 'solver_deps'))
sys.path.insert(0, str(ROOT))
import highspy  # noqa: E402
from src.independent_route_validator import validate_routes_independently  # noqa: E402
from src.instance_readers.cordeau_reader import read_cordeau_instance  # noqa: E402
from src.passenger_service_metrics import calculate_passenger_service_metrics  # noqa: E402

DIST_TOL = 1e-6
MIP_REL_GAP = 0.0   # HiGHS default 1e-4 would accept 0.01% suboptimality; the front must be exact up to MIP_ABS_GAP
MIP_ABS_GAP = 1e-6


def set_warm(h, solution):
    """Pass only column values (the fixed-route model has the same columns, more rows)."""
    values = list(solution.col_value)
    return h.setSolution(len(values), list(range(len(values))), values)


def preferred_nodes(inst, tolerance=1e-9):
    """(request, preferred node or None, midpoint) with the tie and horizon rules of passenger_service_metrics."""
    out = []
    horizon = float(inst.planning_horizon)
    for r in inst.requests:
        pw, dw = inst.janelas_tempo[r.pickup_id], inst.janelas_tempo[r.delivery_id]
        p_width, d_width = float(pw[1] - pw[0]), float(dw[1] - dw[0])
        if min(p_width, d_width) >= horizon - tolerance:
            out.append((r, None, None))
            continue
        node = r.pickup_id if p_width <= d_width else r.delivery_id
        w = inst.janelas_tempo[node]
        out.append((r, node, (float(w[0]) + float(w[1])) / 2.0))
    return out


def shortest_times(inst):
    ids = tuple(sorted(inst.nodes))
    b = {(i, j): float(inst.time_matrix[i][j]) for i in ids for j in ids}
    for i in ids:
        b[i, i] = 0.0
    for k in ids:
        for i in ids:
            for j in ids:
                if b[i, k] + b[k, j] < b[i, j]:
                    b[i, j] = b[i, k] + b[k, j]
    return b


def order_for_symmetry(inst, routes):
    """Non-empty routes, the one serving the first request first (vehicles are identical)."""
    routes = [list(r) for r in routes if r and len(r) > 2]
    first = inst.requests[0].pickup_id
    routes.sort(key=lambda r: 0 if first in r else 1)
    return routes


class Model:
    def __init__(self, inst, time_limit, *, prune_arcs=True, symmetry=True, ride_lower_bound=True, fixed_routes=None):
        self.inst = inst
        nodes = tuple(inst.customer_node_ids)
        start, end = inst.start_depot_id, inst.end_depot_id
        vehicles = range(inst.num_veiculos)
        if start == end or not nodes:
            raise ValueError('distinct depots and requests required')
        all_nodes = (start, *nodes, end)
        lo = {i: float(inst.nodes[i].earliest) for i in all_nodes}
        hi = {i: float(inst.nodes[i].latest) for i in all_nodes}
        arcs = [(i, j) for i in (start, *nodes) for j in (*nodes, end) if i != j and (i, j) != (start, end)]
        arcs_before = len(arcs)
        if prune_arcs:
            rev = {(r.delivery_id, r.pickup_id) for r in inst.requests}
            arcs = [(i, j) for i, j in arcs if (i, j) not in rev and
                    lo[i] + float(inst.nodes[i].service_time) + float(inst.time_matrix[i][j]) <= hi[j] + 1e-6]
        self.pruning = {'enabled': prune_arcs, 'arcs_before_per_vehicle': arcs_before, 'arcs_after_per_vehicle': len(arcs)}
        self.symmetry = symmetry
        self.ride_lower_bound = ride_lower_bound
        sp_times = shortest_times(inst) if ride_lower_bound else None
        h = highspy.Highs()
        h.setOptionValue('output_flag', False)
        h.setOptionValue('threads', 1)
        h.setOptionValue('time_limit', float(time_limit))
        h.setOptionValue('mip_rel_gap', MIP_REL_GAP)
        h.setOptionValue('mip_abs_gap', MIP_ABS_GAP)
        x = {(k, i, j): h.addBinary() for k in vehicles for i, j in arcs}
        used = {k: h.addBinary() for k in vehicles}
        assign = {(k, i): h.addBinary() for k in vehicles for i in nodes}
        tm = {(k, i): h.addVariable(lb=lo[i], ub=hi[i]) for k in vehicles for i in all_nodes}
        cap = float(inst.capacidade)
        load = {(k, i): h.addVariable(lb=0, ub=0 if i in (start, end) else cap) for k in vehicles for i in all_nodes}
        order = {(k, i): h.addVariable(lb=1, ub=len(nodes)) for k in vehicles for i in nodes}
        n = len(nodes)
        for i in nodes:
            h.addConstr(sum(assign[k, i] for k in vehicles) == 1)
        if symmetry:  # identical vehicles: the vehicle serving the first request is vehicle 0
            h.addConstr(assign[0, inst.requests[0].pickup_id] == 1)
        for k in vehicles:
            h.addConstr(sum(x[k, i, j] for i, j in arcs if i == start) == used[k])
            h.addConstr(sum(x[k, i, j] for i, j in arcs if j == end) == used[k])
            m_dur = max(0.0, hi[end] - lo[start] - float(inst.max_route_duration))
            h.addConstr(tm[k, end] - tm[k, start] <= float(inst.max_route_duration) + m_dur * (1 - used[k]))
            for i in nodes:
                h.addConstr(sum(x[k, a, b] for a, b in arcs if a == i) == assign[k, i])
                h.addConstr(sum(x[k, a, b] for a, b in arcs if b == i) == assign[k, i])
            for r in inst.requests:
                p, d = r.pickup_id, r.delivery_id
                sp = float(inst.nodes[p].service_time)
                h.addConstr(assign[k, p] == assign[k, d])
                h.addConstr(order[k, p] + 1 <= order[k, d] + n * (1 - assign[k, p]))
                m_ride = max(0.0, hi[d] - lo[p] - sp - float(inst.max_ride_time))
                h.addConstr(tm[k, d] - tm[k, p] - sp <= float(inst.max_ride_time) + m_ride * (1 - assign[k, p]))
                if sp_times is not None:  # valid: travel times nonnegative, shortest path p->d
                    mn = sp_times[p, d]
                    m_min = max(0.0, hi[p] + sp + mn - lo[d])
                    h.addConstr(tm[k, d] >= tm[k, p] + sp + mn - m_min * (1 - assign[k, p]))
            for i, j in arcs:
                if i in nodes and j in nodes:
                    h.addConstr(order[k, i] - order[k, j] + n * x[k, i, j] <= n - 1)
                travel, service = float(inst.time_matrix[i][j]), float(inst.nodes[i].service_time)
                m_time = max(0.0, hi[i] + service + travel - lo[j])
                h.addConstr(tm[k, j] >= tm[k, i] + service + travel - m_time * (1 - x[k, i, j]))
                dem = float(inst.nodes[j].demand)
                m_load = cap + abs(dem)
                h.addConstr(load[k, j] >= load[k, i] + dem - m_load * (1 - x[k, i, j]))
                h.addConstr(load[k, j] <= load[k, i] + dem + m_load * (1 - x[k, i, j]))
        # vehicle-independent service starts
        S = {i: h.addVariable(lb=lo[i], ub=hi[i]) for i in nodes}
        for k in vehicles:
            for i in nodes:
                m = hi[i] - lo[i]
                h.addConstr(S[i] - tm[k, i] <= m * (1 - assign[k, i]))
                h.addConstr(tm[k, i] - S[i] <= m * (1 - assign[k, i]))
        inc_terms = []
        for r, pref, mid in preferred_nodes(inst):
            p, d = r.pickup_id, r.delivery_id
            e = h.addVariable(lb=0)
            h.addConstr(e >= S[d] - S[p] - float(inst.nodes[p].service_time) - max(0.0, float(inst.time_matrix[p][d])))
            inc_terms.append(e)
            if pref is not None:
                dev = h.addVariable(lb=0)
                h.addConstr(dev >= S[pref] - mid)
                h.addConstr(dev >= mid - S[pref])
                inc_terms.append(dev)
        self.inc = h.addVariable(lb=0)
        h.addConstr(self.inc == sum(inc_terms))
        self.dist_expr = sum(float(inst.distance_matrix[i][j]) * x[k, i, j] for k in vehicles for i, j in arcs)
        self.h, self.x, self.used, self.tm, self.arcs = h, x, used, tm, arcs
        self.vehicles, self.start, self.end, self.n = vehicles, start, end, n
        if fixed_routes is not None:
            fixed = order_for_symmetry(inst, fixed_routes)
            if len(fixed) > len(vehicles):
                raise ValueError('more routes than vehicles')
            arcset = set(arcs)
            for k in vehicles:
                route = fixed[k] if k < len(fixed) else []
                sel = set(zip(route, route[1:]))
                if route and (route[0] != start or route[-1] != end or not sel <= arcset):
                    raise ValueError('fixed route uses an arc outside the (pruned) arc set')
                for i, j in arcs:
                    h.addConstr(x[k, i, j] == int((i, j) in sel))
        self.eps_row = None

    def set_eps(self, eps):
        if eps is None:
            return
        self.eps_row = self.h.addConstr(self.inc <= float(eps))

    def solve(self, objective):
        h = self.h
        if objective == 'distance':
            h.minimize(self.dist_expr)
        else:
            h.minimize(self.inc)
        w0, c0 = clock.perf_counter(), clock.process_time()
        h.run()
        wall, cpu = clock.perf_counter() - w0, clock.process_time() - c0
        info = h.getInfo()
        sol = h.getSolution()

        def fin(v):
            v = float(v)
            return v if math.isfinite(v) else None
        res = {'objective': objective, 'status': h.modelStatusToString(h.getModelStatus()),
               'wall_seconds': wall, 'cpu_seconds': cpu, 'incumbent_available': bool(sol.value_valid),
               'objective_value': fin(h.getObjectiveValue()) if sol.value_valid else None,
               'lower_bound': fin(info.mip_dual_bound), 'mip_gap': fin(info.mip_gap),
               'mip_node_count': int(info.mip_node_count)}
        if sol.value_valid:
            res.update(self.extract())
        return res

    def extract(self):
        h, inst = self.h, self.inst
        routes, profiles = [], []
        for k in self.vehicles:
            active = {(i, j) for i, j in self.arcs if h.variableValue(self.x[k, i, j]) > 0.5}
            if not active:
                continue
            route = [self.start]
            while route[-1] != self.end and len(route) <= self.n + 1:
                nxt = [j for i, j in active if i == route[-1]]
                if len(nxt) != 1:
                    return {'audit_error': 'invalid route extraction'}
                route.append(nxt[0])
            if route[-1] != self.end or len(active) != len(route) - 1:
                return {'audit_error': 'disconnected or cyclic route'}
            routes.append(route)
            profiles.append([h.variableValue(self.tm[k, i]) for i in route])
        audit = validate_routes_independently(inst, routes, profiles, tolerance=1e-6)
        metrics = calculate_passenger_service_metrics(
            inst, [SimpleNamespace(nos=r, perfil_tempo=p) for r, p in zip(routes, profiles)])
        return {'routes': routes, 'profiles': profiles, 'independent_feasible': bool(audit.is_feasible),
                'audited_distance': float(audit.total_distance),
                'model_inconvenience': float(h.variableValue(self.inc)),
                'recomputed_inconvenience': float(metrics.total_passenger_inconvenience)}


def schedule_fixed(inst, routes, time_limit=60):
    """Fixed routes, schedule minimizing inconvenience (an LP once the arcs are fixed)."""
    m = Model(inst, time_limit, fixed_routes=routes)
    return m, m.solve('inconvenience')


def _routes_of(item):
    r = item.get('rotas')
    if isinstance(r, str):
        r = json.loads(r)
    return [list(map(int, x)) for x in (r or []) if len(x) > 2]


def build_pool(inst, files):
    """Distinct feasible route sets recorded in historical result files, each rescheduled by the fixed-route model;
    keeps the (distance, inconvenience)-nondominated ones. Used only as warm starts (never as front points)."""
    seen, rows, checked = set(), [], 0
    for f in files:
        data = json.loads(Path(f).read_text(encoding='utf-8'))
        items = list(data.get('pareto_front') or []) + list(data.get('external_archive') or [])
        for item in items:
            if not isinstance(item, dict) or not item.get('viavel'):
                continue
            routes = _routes_of(item)
            key = tuple(sorted(tuple(r) for r in routes))
            if not routes or key in seen:
                continue
            seen.add(key)
            checked += 1
            try:
                _, s = schedule_fixed(inst, routes)
            except ValueError:
                continue
            if s['status'] == 'Optimal' and s.get('independent_feasible'):
                rows.append({'routes': routes, 'distance': s['audited_distance'],
                             'inconvenience': s['recomputed_inconvenience']})
    front = [r for r in rows if not any(o['distance'] <= r['distance'] and o['inconvenience'] <= r['inconvenience']
                                        and (o['distance'] < r['distance'] or o['inconvenience'] < r['inconvenience'])
                                        for o in rows)]
    front.sort(key=lambda r: r['distance'])
    return {'files': len(files), 'distinct_route_sets': checked, 'feasible_rescheduled': len(rows),
            'nondominated': front}


def generate_pool(inst, instance_path, seeds, methods=('factorial_2d_constraint', 'factorial_3d_constraint'),
                  evaluations=1000):
    """Warm-start pool from the CURRENT pipeline (item-16 runner settings, route_schedule_optimizer decoder).
    Each distinct feasible route set is rescheduled by the fixed-route model. Cross-check recorded per candidate:
    model distance == decoder distance and model min inconvenience <= decoder inconvenience (+tol)."""
    import contextlib
    import io
    from experiments.ieee_access_readiness_review.formulacoes_item16_20261208 import build_solver
    from nsga2_v6_advanced import EvaluationBudgetReached
    seen, rows, checks = set(), [], {'candidates': 0, 'distance_mismatch': 0, 'model_infeasible': 0,
                                      'model_inconvenience_above_decoder': 0, 'max_decoder_minus_model_inconvenience': 0.0}
    for method in methods:
        for seed in seeds:
            solver = build_solver(inst, method, seed, evaluations, str(instance_path))
            with contextlib.redirect_stdout(io.StringIO()):
                try:
                    solver.evoluir()
                except EvaluationBudgetReached:
                    pass
            for s in solver.evaluated_candidates:
                if not s.viavel:
                    continue
                routes = [list(map(int, r)) for r in s.rotas if len(r) > 2]
                key = tuple(sorted(tuple(r) for r in routes))
                if key in seen:
                    continue
                seen.add(key)
                checks['candidates'] += 1
                try:
                    _, res = schedule_fixed(inst, routes)
                except ValueError:
                    checks['model_infeasible'] += 1
                    continue
                if res['status'] != 'Optimal' or not res.get('independent_feasible'):
                    checks['model_infeasible'] += 1
                    continue
                if abs(res['audited_distance'] - float(s.distancia)) > 1e-6 * max(1.0, float(s.distancia)):
                    checks['distance_mismatch'] += 1
                gap = float(s.inconveniencia_passageiro) - res['recomputed_inconvenience']
                if gap < -1e-5:
                    checks['model_inconvenience_above_decoder'] += 1
                checks['max_decoder_minus_model_inconvenience'] = max(checks['max_decoder_minus_model_inconvenience'], gap)
                rows.append({'routes': routes, 'distance': res['audited_distance'],
                             'inconvenience': res['recomputed_inconvenience'],
                             'decoder_inconvenience': float(s.inconveniencia_passageiro), 'method': method, 'seed': seed})
    front = [r for r in rows if not any(o['distance'] <= r['distance'] and o['inconvenience'] <= r['inconvenience']
                                        and (o['distance'] < r['distance'] or o['inconvenience'] < r['inconvenience'])
                                        for o in rows)]
    front.sort(key=lambda r: r['distance'])
    return {'source': 'current pipeline', 'methods': list(methods), 'seeds': list(seeds), 'evaluations': evaluations,
            'cross_check': checks, 'feasible_rescheduled': len(rows), 'nondominated': front}


def pick_warm(pool, eps, first):
    if not pool:
        return None
    cands = pool['nondominated']
    if first == 'distance':
        ok = [c for c in cands if eps is None or c['inconvenience'] <= eps - 1e-6]
        return min(ok, key=lambda c: c['distance']) if ok else None
    return min(cands, key=lambda c: c['inconvenience'])


def lexicographic(inst, eps, time_limit, first, pool=None):
    """first='distance': min D s.t. I<=eps, then min I s.t. D<=D1. first='inconvenience': min I, then min D s.t. I<=I1."""
    m = Model(inst, time_limit)
    m.set_eps(eps)
    warm = pick_warm(pool, eps, first)
    out = {'eps': eps, 'first': first, 'pruning': m.pruning, 'symmetry_breaking': m.symmetry,
           'ride_lower_bound': m.ride_lower_bound, 'warm_start': None}
    if warm is not None:
        wm, ws = schedule_fixed(inst, warm['routes'])
        if ws['status'] == 'Optimal':
            status = set_warm(m.h, wm.h.getSolution())
            out['warm_start'] = {'distance': ws['audited_distance'], 'inconvenience': ws['recomputed_inconvenience'],
                                 'set_solution_status': str(status)}
    s1 = m.solve(first)
    out['stage1'] = s1
    if not s1.get('incumbent_available') or 'audit_error' in s1:
        return out
    stage1_solution = m.h.getSolution()
    if first == 'distance':
        cap = s1['audited_distance'] + DIST_TOL * max(1.0, s1['audited_distance'])
        m.h.addConstr(m.dist_expr <= cap)
        out['stage2_distance_cap'] = cap
        out['stage2_warm_status'] = str(set_warm(m.h, stage1_solution))
        s2 = m.solve('inconvenience')
    else:
        cap = s1['recomputed_inconvenience'] + 1e-6 * max(1.0, s1['recomputed_inconvenience'])
        m.h.addConstr(m.inc <= cap)
        out['stage2_inconvenience_cap'] = cap
        out['stage2_warm_status'] = str(set_warm(m.h, stage1_solution))
        s2 = m.solve('distance')
    out['stage2'] = s2
    best = s2 if s2.get('incumbent_available') and 'audit_error' not in s2 else s1
    out['point'] = {'distance': best['audited_distance'], 'inconvenience': best['recomputed_inconvenience'],
                    'feasible': best['independent_feasible'],
                    'both_stages_optimal': s1['status'] == 'Optimal' and s2['status'] == 'Optimal'}
    return out


def _sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument('--instance', required=True)
    ap.add_argument('--mode', choices=['pool', 'endpoints', 'point'], required=True)
    ap.add_argument('--eps', type=float)
    ap.add_argument('--time-limit', type=float, default=60.0, help='seconds per solver stage')
    ap.add_argument('--pool', help='warm-start pool JSON written by --mode pool')
    ap.add_argument('--history-glob', help='glob (relative to repo root) of historical result files, for --mode pool')
    ap.add_argument('--output', help='pool JSON path (exclusive creation), for --mode pool')
    ap.add_argument('--pool-seeds', type=int, nargs='+', default=[45001, 45002, 45003],
                    help='seeds of the current-pipeline runs used to build the pool (when no --history-glob)')
    ap.add_argument('--output-dir')
    a = ap.parse_args(argv)
    inst = read_cordeau_instance(a.instance)
    if a.mode == 'pool':
        w0 = clock.perf_counter()
        if a.history_glob:
            files = sorted(str(p) for p in ROOT.glob(a.history_glob))
            pool = build_pool(inst, files)
            pool['files_sha256'] = {str(Path(f).relative_to(ROOT)): _sha(f) for f in files}
        else:
            pool = generate_pool(inst, a.instance, a.pool_seeds)
        pool.update({'instance': str(a.instance), 'instance_sha256': _sha(a.instance), 'history_glob': a.history_glob,
                     'wall_seconds': clock.perf_counter() - w0, 'module_sha256': _sha(__file__),
                     'use': 'warm starts only; routes rescheduled by the fixed-route model; never front points'})
        with open(a.output, 'x', encoding='utf-8') as f:
            json.dump(pool, f, indent=1)
        print({k: pool.get(k) for k in ('cross_check', 'feasible_rescheduled')}, len(pool['nondominated']),
              round(pool['wall_seconds'], 1))
        return
    if a.mode == 'point' and a.eps is None:
        ap.error('--eps required for point mode')
    pool = json.loads(Path(a.pool).read_text(encoding='utf-8')) if a.pool else None
    out_dir = Path(a.output_dir)
    out_dir.mkdir(parents=True, exist_ok=False)
    started = {'instance': str(a.instance), 'mode': a.mode, 'eps': a.eps, 'time_limit_per_stage': a.time_limit,
               'solver': 'HiGHS ' + highspy.Highs().version(), 'threads': 1, 'python': sys.version,
               'platform': platform.platform(),
               'hashes': {'module': _sha(__file__), 'instance': _sha(a.instance),
                          'validator': _sha(ROOT / 'src/independent_route_validator.py'),
                          'metrics': _sha(ROOT / 'src/passenger_service_metrics.py'),
                          'reader': _sha(ROOT / 'src/instance_readers/cordeau_reader.py')}}
    if inst.metadata.get('instance_family') == 'ufrpe':
        started['hashes']['matrix'] = _sha(ROOT / 'instances/v9_ufrpe_matrix.json')
    if a.pool:
        started['hashes']['pool'] = _sha(a.pool)
    (out_dir / 'started.json').write_text(json.dumps(started, indent=1), encoding='utf-8')
    if a.mode == 'endpoints':
        result = {'min_distance': lexicographic(inst, None, a.time_limit, 'distance', pool),
                  'min_inconvenience': lexicographic(inst, None, a.time_limit, 'inconvenience', pool)}
    else:
        result = {'point': lexicographic(inst, a.eps, a.time_limit, 'distance', pool)}
    (out_dir / 'result.json').write_text(json.dumps(result, indent=1, allow_nan=False), encoding='utf-8')
    for k, v in result.items():
        s1, s2 = v['stage1'], v.get('stage2', {})
        print(k, v.get('point'), s1['status'], round(s1['wall_seconds'], 1), s1.get('mip_gap'),
              s2.get('status'), round(s2.get('wall_seconds', 0), 1), s2.get('mip_gap'))


if __name__ == '__main__':
    main()
