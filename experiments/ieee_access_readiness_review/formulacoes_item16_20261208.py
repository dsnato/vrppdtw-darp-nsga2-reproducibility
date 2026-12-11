"""Item 16 (Péricles): NSGA-II 3D and NSGA-III 3D against the article's 2D NSGA-II. New dated module (8/12/2026).

No hash-bound file is edited; run_ablation_study, nsga2_v6_advanced and the item-9 runner are only imported.

Methods (all: article loop, pop 20, decoder route_schedule_optimizer, no local search/ALNS/PPDD, archive 100,
constraint dominance, evaluation cap; `generations` set high so that the cap always ends the run):
- factorial_2d_constraint: the article configuration, objectives (distancia, inconveniencia_passageiro);
- factorial_3d_constraint: same, objectives (distancia, inconveniencia_passageiro, tempo_espera);
- nsga3_3d_constraint: NSGA3Factorial (nsga3_item16_20261208) with the 3D objectives and Das-Dennis directions
  with p = REFERENCE_DIVISIONS.

Output per run (new directory, exclusive creation): started.json, curve_points.json (item-9 format: every distinct
feasible (distancia, tempo_total, tempo_espera) point with the index of its first recorded candidate),
result.json, solver_stdout.log; failed.json on error.

  python -m experiments.ieee_access_readiness_review.formulacoes_item16_20261208 \
      --instance benchmarks/cordeau_darp/official/a2-16 --method nsga3_3d_constraint --seed 42001 \
      --max-evaluations 1000 --output-dir <new dir>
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
from experiments.ieee_access_readiness_review.curvas_orcamento_item9_20261207 import (  # noqa: E402
    GENERATIONS_UNBOUNDED, V4_PARAMETERS, curve_record)
from experiments.ieee_access_readiness_review.kpd_tempo_item11_20261208 import pin_to_logical_cpu  # noqa: E402
from experiments.ieee_access_readiness_review.nsga3_item16_20261208 import NSGA3Factorial  # noqa: E402
from nsga2_v6_advanced import EvaluationBudgetReached  # noqa: E402
from src.instance_readers.cordeau_reader import read_cordeau_instance  # noqa: E402

OBJECTIVES = {
    'factorial_2d_constraint': ['distancia', 'inconveniencia_passageiro'],
    'factorial_3d_constraint': ['distancia', 'inconveniencia_passageiro', 'tempo_espera'],
    'nsga3_3d_constraint': ['distancia', 'inconveniencia_passageiro', 'tempo_espera'],
}
METHODS = tuple(OBJECTIVES)
REFERENCE_DIVISIONS = 4  # 15 directions in 3D; Deb and Jain (2014) use a population slightly larger than H
LIMITATIONS = [
    'NSGA-III changes only environmental selection of the splitting front and the mating tournament; the loop '
    '(offspring count, immigrants every 3 generations, archive) is the article loop, not the original NSGA-III loop.',
    'Archive truncation uses crowding distance in NSGA-II and a zero score in NSGA-III; the archive is output only '
    'and does not enter the metric, which uses all recorded candidates.',
    'Same seed does not give the same random stream in different methods.',
]


def _digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def _save_new(path, data):
    with Path(path).open('x', encoding='utf-8') as f:
        json.dump(data, f, indent=1, ensure_ascii=False, allow_nan=False)
        f.write('\n')


def build_solver(instance, method, seed, max_evaluations, instance_path=None):
    kwargs = dict(seed=seed, decoder_mode='route_schedule_optimizer', max_evaluations=max_evaluations,
                  prob_local_search=0.0, prob_alns=0.0, prob_ppdd=0.0, objective_names=OBJECTIVES[method],
                  constraint_dominance=True, generations=GENERATIONS_UNBOUNDED, instance_path=instance_path,
                  **V4_PARAMETERS)
    if method == 'nsga3_3d_constraint':
        return NSGA3Factorial(instance, reference_divisions=REFERENCE_DIVISIONS, **kwargs)
    return FactorialNSGA2(instance, **kwargs)


def execute(instance_path, output_dir, *, method, seed, max_evaluations, pin_cpu=None):
    if method not in METHODS:
        raise ValueError(method)
    instance_path = Path(instance_path).resolve()
    sources = [instance_path, Path(__file__), ROOT / 'experiments/ieee_access_readiness_review/nsga3_item16_20261208.py',
               ROOT / 'experiments/ieee_access_readiness_review/kpd_tempo_item11_20261208.py',
               ROOT / 'experiments/ieee_access_readiness_review/curvas_orcamento_item9_20261207.py',
               ROOT / 'experiments/article_vrppdtw/run_ablation_study.py', ROOT / 'nsga2_v6_advanced.py',
               ROOT / 'decodificador_v3.py', ROOT / 'src/route_schedule_optimizer.py', ROOT / 'src/instance_readers/cordeau_reader.py']
    hashes = {(str(p.relative_to(ROOT)).replace('\\', '/') if p.is_relative_to(ROOT) else p.name): _digest(p) for p in sources}
    config = {'method': method, 'seed': seed, 'max_evaluations': max_evaluations, 'objectives': OBJECTIVES[method],
              'reference_divisions': REFERENCE_DIVISIONS if method == 'nsga3_3d_constraint' else None,
              'parameters': V4_PARAMETERS, 'generations': GENERATIONS_UNBOUNDED, 'constraint_dominance': True,
              'decoder': 'route_schedule_optimizer', 'local_search': 0., 'alns': 0., 'ppdd': 0.,
              'pinned_logical_cpu': pin_cpu}
    if pin_cpu is not None:
        pin_to_logical_cpu(pin_cpu)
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
            try:
                solver.evoluir()
                status = 'generations_exhausted'
            except EvaluationBudgetReached:
                status = 'evaluation_budget_reached'
        wall, cpu = time.perf_counter() - wall, time.process_time() - cpu
        if solver.avaliacoes != len(solver.evaluated_candidates):
            raise RuntimeError('counter and recorded candidates differ')
        record = curve_record(solver.evaluated_candidates, [max_evaluations])
        _save_new(output_dir / 'curve_points.json', record)
        result = {'config': config, 'fingerprint': fingerprint, 'status': status, 'evaluations': solver.avaliacoes,
                  'feasible_candidates': sum(1 for s in solver.evaluated_candidates if s.viavel),
                  'per_checkpoint': record['per_checkpoint'], 'wall_seconds': wall, 'cpu_seconds': cpu,
                  'niching_calls': getattr(solver, 'niching_calls', None),
                  'reference_directions': len(getattr(solver, 'reference_directions', [])) or None,
                  'curve_points_sha256': _digest(output_dir / 'curve_points.json'),
                  'timing_scope': 'Search loop only.', 'limitations': LIMITATIONS}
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
    p.add_argument('--pin-cpu', type=int, default=None)
    a = p.parse_args(argv)
    r = execute(a.instance, a.output_dir, method=a.method, seed=a.seed, max_evaluations=a.max_evaluations,
                pin_cpu=a.pin_cpu)
    print(json.dumps({'status': r['status'], 'evaluations': r['evaluations'], 'wall': round(r['wall_seconds'], 1),
                      'niching': r['niching_calls']}))


if __name__ == '__main__':
    main()
