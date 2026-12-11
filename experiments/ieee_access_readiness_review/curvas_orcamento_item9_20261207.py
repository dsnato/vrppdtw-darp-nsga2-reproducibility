"""Item 9 (Péricles): budget curves. EXPERIMENTAL runner, new dated module (7/12/2026); no hash-bound file edited.

One run per (instance, method, seed) with a large evaluation cap B_max. Every factorial evaluation increments the
counter exactly once and appends exactly one candidate (nsga2_v6_advanced.py: avaliacoes += 1 next to
evaluated_candidates.append; PPDD, the only other increment, is disabled here), and the cap check consumes no
randomness. Hence the first B recorded candidates of a B_max run are the candidates a run capped at B would record
with the same seed. One long run therefore gives the whole anytime curve. This equivalence is checked empirically
against v4 and item 10 (see verificar_equivalencia_item9_20261207.py) before it is relied on.

Methods:
- factorial_2d_constraint: the article configuration, built exactly as run_ablation_study.run_method builds it for
  the v4 campaign (pop 20, decoder route_schedule_optimizer, no local search/ALNS/PPDD, archive 100), except that
  `generations` is set to a value the cap always reaches first (v4 used 100 with cap 1000; the loop count is the only
  use of `generations`).
- heuristic_sampling: the item-10 baseline (imported, unchanged), with max_attempts = 10 x B_max.
- factorial_5d_pareto and random are NOT implemented here; adding them is an author decision.

Output per run (new directory, exclusive creation): started.json, curve_points.json (every distinct feasible 3D
point with the index of its first appearance, so any prefix B can be reconstructed; routes kept only for points
that are non-dominated at some checkpoint), result.json, solver_stdout.log; failed.json on error.

  python -m experiments.ieee_access_readiness_review.curvas_orcamento_item9_20261207 \
      --instance benchmarks/cordeau_darp/official/a2-16 --method factorial_2d_constraint --seed 49001 \
      --max-evaluations 10000 --output-dir <new dir>
"""
from __future__ import annotations

import argparse
import contextlib
import hashlib
import json
import platform
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from experiments.article_vrppdtw.run_ablation_study import FactorialNSGA2  # noqa: E402
from experiments.ieee_access_readiness_review.amostragem_heuristica_item10_20261207 import heuristic_sampling  # noqa: E402
from nsga2_v6_advanced import EvaluationBudgetReached  # noqa: E402
from src.instance_readers.cordeau_reader import read_cordeau_instance  # noqa: E402

CHECKPOINTS = (1000, 2000, 5000, 10000, 20000, 50000)
GENERATIONS_UNBOUNDED = 10 ** 7
V4_PARAMETERS = {'pop_size': 20, 'ppdd_attempts': 8, 'pd_pattern_max_k': 2, 'local_search_attempts': 3,
                 'max_archive_size': 100}
METHODS = ('factorial_2d_constraint', 'heuristic_sampling')
LIMITATIONS = [
    'Anytime truncation equivalence is argued from the code and checked empirically on a few runs, not proven.',
    'Wall time is for the whole B_max run; times at intermediate checkpoints are not equal-effort runtimes.',
    'Same seed does not give the same random stream in different methods.',
]


def _digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def _save_new(path, data):
    with Path(path).open('x', encoding='utf-8') as f:
        json.dump(data, f, indent=1, ensure_ascii=False, allow_nan=False)
        f.write('\n')


def nondominated(points):
    """3D minimization; exact duplicates already removed by the caller."""
    front = []
    for p in sorted(points):
        if any(q[0] <= p[0] and q[1] <= p[1] and q[2] <= p[2] for q in front):
            continue
        front = [q for q in front if not (p[0] <= q[0] and p[1] <= q[1] and p[2] <= q[2])] + [p]
    return front


def build_solver(instance, method, seed, max_evaluations, instance_path=None):
    common = dict(seed=seed, decoder_mode='route_schedule_optimizer', max_evaluations=max_evaluations,
                  prob_local_search=0.0, prob_alns=0.0, prob_ppdd=0.0, objective_names=['distancia', 'inconveniencia_passageiro'],
                  constraint_dominance=True)
    if method == 'factorial_2d_constraint':
        return FactorialNSGA2(instance, generations=GENERATIONS_UNBOUNDED, instance_path=instance_path, **V4_PARAMETERS, **common)
    if method == 'heuristic_sampling':
        return FactorialNSGA2(instance, pop_size=V4_PARAMETERS['pop_size'], generations=1, **common)
    raise ValueError(method)


def run_search(solver, method, max_evaluations):
    if method == 'factorial_2d_constraint':
        try:
            solver.evoluir()
            return {'status': 'generations_exhausted'}
        except EvaluationBudgetReached:
            return {'status': 'evaluation_budget_reached'}
    m = heuristic_sampling(solver, target_evaluations=max_evaluations, max_attempts=10 * max_evaluations)
    return {'status': m['status'], 'attempts': m['attempts'], 'cache_hits': m['cache_hits'], 'by_strategy': m['by_strategy']}


def curve_record(candidates, checkpoints):
    first = {}
    examples = {}
    feasible_until = []
    feasible = 0
    for i, sol in enumerate(candidates):
        if sol.viavel:
            feasible += 1
            p = (float(sol.distancia), float(sol.tempo_total), float(sol.tempo_espera))
            if p not in first:
                first[p] = i
                examples[p] = sol.rotas
        feasible_until.append(feasible)
    keep = set()
    per_checkpoint = {}
    for b in checkpoints:
        pts = [p for p, i in first.items() if i < b]
        front = nondominated(pts)
        keep.update(front)
        per_checkpoint[str(b)] = {'feasible_candidates': feasible_until[b - 1] if b <= len(feasible_until) else None,
                                  'distinct_feasible_points': len(pts), 'nondominated_points': len(front)}
    points = [[*p, i] for p, i in sorted(first.items(), key=lambda kv: kv[1])]
    routes = {str(first[p]): examples[p] for p in keep}
    return {'definition': ['distancia', 'tempo_total', 'tempo_espera', 'first_candidate_index'],
            'recorded_candidates': len(candidates), 'points': points, 'per_checkpoint': per_checkpoint,
            'example_routes_by_first_index': routes,
            'note': 'Distinct feasible points with the 0-based index of the first recorded candidate that produced them. '
                    'The prefix for budget B is every point with index < B. Routes kept only for points non-dominated at '
                    'some checkpoint.'}


def execute(instance_path, output_dir, *, method, seed, max_evaluations):
    if method not in METHODS:
        raise ValueError(method)
    instance_path = Path(instance_path).resolve()
    checkpoints = [b for b in CHECKPOINTS if b <= max_evaluations]
    if max_evaluations not in checkpoints:
        checkpoints.append(max_evaluations)
    sources = [instance_path, Path(__file__), ROOT / 'experiments/ieee_access_readiness_review/amostragem_heuristica_item10_20261207.py',
               ROOT / 'experiments/article_vrppdtw/run_ablation_study.py', ROOT / 'nsga2_v6_advanced.py',
               ROOT / 'decodificador_v3.py', ROOT / 'src/route_schedule_optimizer.py', ROOT / 'src/instance_readers/cordeau_reader.py']
    hashes = {(str(p.relative_to(ROOT)).replace('\\', '/') if p.is_relative_to(ROOT) else p.name): _digest(p) for p in sources}
    config = {'method': method, 'seed': seed, 'max_evaluations': max_evaluations, 'checkpoints': checkpoints,
              'parameters': V4_PARAMETERS, 'generations': GENERATIONS_UNBOUNDED if method != 'heuristic_sampling' else None,
              'decoder': 'route_schedule_optimizer', 'local_search': 0., 'alns': 0., 'ppdd': 0.}
    fingerprint = hashlib.sha256(json.dumps({'config': config, 'hashes': hashes}, sort_keys=True).encode()).hexdigest()
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=False)
    _save_new(output_dir / 'started.json', {'config': config, 'input_sha256': hashes, 'fingerprint': fingerprint,
                                             'python': platform.python_version(), 'status': 'started'})
    try:
        instance = read_cordeau_instance(instance_path)
        solver = build_solver(instance, method, seed, max_evaluations, str(instance_path))
        wall, cpu = time.perf_counter(), time.process_time()
        with (output_dir / 'solver_stdout.log').open('x', encoding='utf-8') as log, contextlib.redirect_stdout(log):
            search = run_search(solver, method, max_evaluations)
        wall, cpu = time.perf_counter() - wall, time.process_time() - cpu
        if solver.avaliacoes != len(solver.evaluated_candidates):
            raise RuntimeError('counter and recorded candidates differ; truncation equivalence does not hold')
        record = curve_record(solver.evaluated_candidates, checkpoints)
        _save_new(output_dir / 'curve_points.json', record)
        result = {'config': config, 'fingerprint': fingerprint, 'search': search, 'evaluations': solver.avaliacoes,
                  'per_checkpoint': record['per_checkpoint'], 'wall_seconds': wall, 'cpu_seconds': cpu,
                  'curve_points_sha256': _digest(output_dir / 'curve_points.json'),
                  'timing_scope': 'Search loop only, whole B_max run.', 'limitations': LIMITATIONS}
        _save_new(output_dir / 'result.json', result)
        return result
    except Exception as exc:
        _save_new(output_dir / 'failed.json', {'type': type(exc).__name__, 'message': str(exc)})
        raise


def main(argv=None):
    p = argparse.ArgumentParser()
    p.add_argument('--instance', required=True)
    p.add_argument('--method', required=True, choices=METHODS)
    p.add_argument('--seed', type=int, required=True)
    p.add_argument('--max-evaluations', type=int, required=True)
    p.add_argument('--output-dir', required=True)
    a = p.parse_args(argv)
    r = execute(a.instance, a.output_dir, method=a.method, seed=a.seed, max_evaluations=a.max_evaluations)
    print(json.dumps({'status': r['search']['status'], 'evaluations': r['evaluations'], 'wall': round(r['wall_seconds'], 1)}))


if __name__ == '__main__':
    main()
