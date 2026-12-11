"""Exploratory second-solver run on the same MPS, not an independent formulation."""
from __future__ import annotations
import hashlib
import json
import math
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
BASE = Path(__file__).parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(BASE / 'scip_deps'))
from pyscipopt import Model
import pyscipopt
from src.independent_route_validator import validate_routes_independently
from src.instance_readers.cordeau_reader import read_cordeau_instance

SOURCE = BASE / 'v9_exact_ridebound_symmetry_warm_60s_20261126'
WARM = BASE / 'v9_cbc_warm_relative_audit_20261126/mip_start.sol'
OUT = BASE / 'v9_scip_warm_audit_20261126'


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    original = json.loads((SOURCE / 'manifest.json').read_text(encoding='utf-8'))
    mps = SOURCE / 'model.mps'
    matrix = ROOT / 'instances/v9_ufrpe_matrix.json'
    if digest(mps) != original['hashes']['model_sha256'] or digest(matrix) != original['hashes']['matrix_file_sha256']:
        raise ValueError('Input hash mismatch')
    warm_values = {}
    for line in WARM.read_text(encoding='utf-8').splitlines()[1:]:
        parts = line.split()
        warm_values[parts[1]] = float(parts[2])
    OUT.mkdir(parents=False, exist_ok=False)
    model = Model('v9_crosscheck')
    model.setLogfile(str(OUT / 'scip.log'))
    model.hideOutput()
    model.readProblem(str(mps))
    model.setRealParam('limits/time', 60.0)
    model.setIntParam('parallel/maxnthreads', 1)
    variables = {v.name: v for v in model.getVars(transformed=False)}
    if len(variables) != 2378 or set(warm_values) != set(variables):
        raise ValueError('Warm-start variable names do not match MPS')
    solution = model.createSol()
    for name, value in warm_values.items():
        model.setSolVal(solution, variables[name], value)
    start_feasible = bool(model.checkSol(solution, printreason=True))
    if not start_feasible:
        raise ValueError('SCIP rejected the warm-start solution')
    start_accepted = bool(model.addSol(solution))
    if not start_accepted:
        raise ValueError('SCIP did not store the warm-start solution')
    wall, cpu = time.perf_counter(), time.process_time()
    model.optimize()
    wall, cpu = time.perf_counter()-wall, time.process_time()-cpu
    status = str(model.getStatus())
    best = model.getBestSol()
    def usable(value):
        value = float(value)
        return value if math.isfinite(value) and abs(value) < model.infinity() else None
    summary = {'status': status, 'warm_start_feasible_in_model': start_feasible,
               'warm_start_stored': start_accepted, 'solver_wall_seconds': wall, 'process_cpu_seconds': cpu,
               'scip_version': f'{model.getMajorVersion()}.{model.getMinorVersion()}.{model.getTechVersion()}',
               'pyscipopt_version': pyscipopt.__version__, 'time_limit_seconds': 60,
               'solution_count': model.getNSols(), 'reported_objective': usable(model.getSolObjVal(best)) if best else None,
               'reported_lower_bound': usable(model.getDualbound()), 'reported_gap': usable(model.getGap()) if best else None,
               'mps_sha256': digest(mps), 'matrix_sha256': digest(matrix), 'warm_start_sha256': digest(WARM),
               'solver_options': {name: model.getParam(name) for name in ('limits/time', 'limits/gap', 'limits/absgap', 'numerics/feastol', 'parallel/maxnthreads')},
               'pyscipopt_extension_sha256': digest(Path(pyscipopt.scip.__file__)),
               'note': 'SCIP evaluates the same MPS, not an independently derived model; bounds are solver-reported.'}
    if best:
        inst = read_cordeau_instance(ROOT / 'instances/v9_ufrpe.txt')
        nodes = tuple(inst.customer_node_ids)
        start, end = inst.start_depot_id, inst.end_depot_id
        arcs = [(i, j) for i in (start, *nodes) for j in (*nodes, end) if i != j and (i, j) != (start, end)]
        time_offset = inst.num_vehicles * len(arcs) + inst.num_vehicles + inst.num_vehicles * len(nodes)
        order = (start, *nodes, end)
        routes, profiles = [], []
        for k in range(inst.num_vehicles):
            active = {(i, j) for n, (i, j) in enumerate(arcs)
                      if model.getSolVal(best, variables[f'c{k*len(arcs)+n}']) > 0.5}
            if not active:
                continue
            route = [start]
            while route[-1] != end and len(route) <= len(nodes) + 1:
                nxt = [j for i, j in active if i == route[-1]]
                if len(nxt) != 1:
                    raise ValueError('Invalid SCIP route reconstruction')
                route.append(nxt[0])
            if route[-1] != end or len(active) != len(route)-1:
                raise ValueError('Disconnected SCIP route')
            routes.append(route)
            profiles.append([model.getSolVal(best, variables[f'c{time_offset+k*len(order)+order.index(i)}']) for i in route])
        audit = validate_routes_independently(inst, routes, profiles, tolerance=1e-6)
        summary['independent_incumbent_feasible'] = audit.is_feasible
        summary['independent_distance'] = audit.total_distance
        summary['objective_matches_audit'] = math.isclose(audit.total_distance, summary['reported_objective'], abs_tol=1e-6)
        (OUT / 'candidate.json').write_text(json.dumps({'routes': routes, 'profiles': profiles, 'audit': audit.to_dict()}, indent=2), encoding='utf-8')
    (OUT / 'summary.json').write_text(json.dumps(summary, indent=2, allow_nan=False), encoding='utf-8')
    print(json.dumps(summary, indent=2), flush=True)


if __name__ == '__main__':
    main()
