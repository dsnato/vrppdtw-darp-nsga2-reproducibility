"""Item 15: one run of the article's 2D NSGA-II (factorial_2d_constraint of the item-16 runner, 1000 evaluations) that
records, for every feasible evaluated candidate, distance, decoder inconvenience and routes, and then reschedules every
distinct feasible route set with the fixed-route model of fronteira_epsilon_item15_20261209 (minimum inconvenience for
those routes). New dated module (9/12/2026); hash-bound files are only imported.

Outputs (new directory, exclusive creation): started.json, solver_stdout.log, candidates.json, result.json.
Identity check: the item-16 curve_points.json is rebuilt from the same candidates and its SHA-256 is recorded, so the
analysis can compare it with the item-16 run of the same instance and seed (a2-16, b2-16).

  python -m experiments.ieee_access_readiness_review.nsga2_rotas_item15_20261209 --instance <path> --seed N \
      --output-dir <new dir> [--pin-cpu N]
"""
from __future__ import annotations

import argparse
import contextlib
import hashlib
import json
import platform
import time
from pathlib import Path

from experiments.ieee_access_readiness_review.curvas_orcamento_item9_20261207 import curve_record
from experiments.ieee_access_readiness_review.formulacoes_item16_20261208 import _save_new, build_solver
from experiments.ieee_access_readiness_review.fronteira_epsilon_item15_20261209 import (
    _sha, read_cordeau_instance, schedule_fixed)
from experiments.ieee_access_readiness_review.kpd_tempo_item11_20261208 import pin_to_logical_cpu
from nsga2_v6_advanced import EvaluationBudgetReached

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
METHOD = 'factorial_2d_constraint'
EVALUATIONS = 1000


def execute(instance_path, seed, output_dir, pin_cpu=None):
    if pin_cpu is not None:
        pin_to_logical_cpu(pin_cpu)
    instance_path = Path(instance_path).resolve()
    out = Path(output_dir)
    out.mkdir(parents=True, exist_ok=False)
    hashes = {name: _sha(HERE / name) for name in (
        'nsga2_rotas_item15_20261209.py', 'fronteira_epsilon_item15_20261209.py', 'formulacoes_item16_20261208.py',
        'curvas_orcamento_item9_20261207.py')}
    hashes.update({'instance': _sha(instance_path), 'nsga2_v6_advanced.py': _sha(ROOT / 'nsga2_v6_advanced.py'),
                   'run_ablation_study.py': _sha(ROOT / 'experiments/article_vrppdtw/run_ablation_study.py'),
                   'route_schedule_optimizer.py': _sha(ROOT / 'src/route_schedule_optimizer.py')})
    config = {'method': METHOD, 'seed': seed, 'max_evaluations': EVALUATIONS, 'pinned_logical_cpu': pin_cpu,
              'instance': str(instance_path)}
    _save_new(out / 'started.json', {'config': config, 'hashes': hashes, 'python': platform.python_version()})
    try:
        inst = read_cordeau_instance(instance_path)
        solver = build_solver(inst, METHOD, seed, EVALUATIONS, str(instance_path))
        w0, c0 = time.perf_counter(), time.process_time()
        with (out / 'solver_stdout.log').open('x', encoding='utf-8') as log, contextlib.redirect_stdout(log):
            try:
                solver.evoluir()
                status = 'generations_exhausted'
            except EvaluationBudgetReached:
                status = 'evaluation_budget_reached'
        search_wall, search_cpu = time.perf_counter() - w0, time.process_time() - c0
        cands = solver.evaluated_candidates
        if solver.avaliacoes != len(cands):
            raise RuntimeError('counter and recorded candidates differ')
        # item-16 identity check: same serialization as formulacoes_item16_20261208
        tmp = out / '_curve_points_item16_format.json'
        _save_new(tmp, curve_record(cands, [EVALUATIONS]))
        curve_sha = _sha(tmp)
        tmp.unlink()
        feasible, seen, distinct = [], {}, []
        for idx, s in enumerate(cands):
            if not s.viavel:
                continue
            routes = [list(map(int, r)) for r in s.rotas if len(r) > 2]
            key = json.dumps(sorted(routes))
            if key not in seen:
                seen[key] = len(distinct)
                distinct.append({'routes': routes, 'first_index': idx, 'distance': float(s.distancia),
                                 'decoder_inconvenience': float(s.inconveniencia_passageiro)})
            feasible.append({'index': idx, 'route_set': seen[key], 'distance': float(s.distancia),
                             'decoder_inconvenience': float(s.inconveniencia_passageiro)})
        w1, c1 = time.perf_counter(), time.process_time()
        problems = []
        for d in distinct:
            _, res = schedule_fixed(inst, d['routes'])
            ok = res['status'] == 'Optimal' and res.get('independent_feasible')
            d['rescheduled_status'] = res['status']
            d['rescheduled_inconvenience'] = res.get('recomputed_inconvenience') if ok else None
            d['rescheduled_distance'] = res.get('audited_distance') if ok else None
            if not ok:
                problems.append([d['first_index'], 'reschedule_failed', res['status']])
            elif abs(res['audited_distance'] - d['distance']) > 1e-6 * max(1.0, d['distance']):
                problems.append([d['first_index'], 'distance_mismatch'])
            elif res['recomputed_inconvenience'] > d['decoder_inconvenience'] + 1e-5:
                problems.append([d['first_index'], 'model_inconvenience_above_decoder'])
        res_wall, res_cpu = time.perf_counter() - w1, time.process_time() - c1
        _save_new(out / 'candidates.json', {'feasible_candidates': feasible, 'distinct_route_sets': distinct})
        result = {'config': config, 'status': status, 'evaluations': solver.avaliacoes,
                  'feasible_candidates': len(feasible), 'distinct_route_sets': len(distinct),
                  'reschedule_problems': problems, 'item16_format_curve_points_sha256': curve_sha,
                  'search_wall_seconds': search_wall, 'search_cpu_seconds': search_cpu,
                  'reschedule_wall_seconds': res_wall, 'reschedule_cpu_seconds': res_cpu,
                  'candidates_sha256': _sha(out / 'candidates.json')}
        _save_new(out / 'result.json', result)
        return result
    except Exception as exc:
        _save_new(out / 'failed.json', {'type': type(exc).__name__, 'message': str(exc)})
        raise


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument('--instance', required=True)
    ap.add_argument('--seed', type=int, required=True)
    ap.add_argument('--output-dir', required=True)
    ap.add_argument('--pin-cpu', type=int)
    a = ap.parse_args(argv)
    r = execute(a.instance, a.seed, a.output_dir, a.pin_cpu)
    print(json.dumps({k: r[k] for k in ('status', 'evaluations', 'feasible_candidates', 'distinct_route_sets',
                                        'search_wall_seconds', 'reschedule_wall_seconds')}), len(r['reschedule_problems']))


if __name__ == '__main__':
    main()
