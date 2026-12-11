"""Item 11 (Péricles): k-PD under comparable CPU time. EXPERIMENTAL runner, new dated module (8/12/2026); no hash-bound
file edited.

Methods (all on the article configuration of the v4 campaign: 2D objectives distance + passenger inconvenience,
constraint-dominance, pop 20, decoder route_schedule_optimizer, no local search/ALNS, archive 100):
- pure:  prob_ppdd 0 (the article configuration itself);
- ppdd:  prob_ppdd 0.25, pd_pattern_max_k 2 (PPDD), ppdd_attempts 8;
- kpd3:  prob_ppdd 0.25, pd_pattern_max_k 3, ppdd_attempts 8.
The 0.25 probability and 8 attempts are the values of constraint_ppdd_search / constraint_kpd3_search in
run_ablation_study.METHODS (the historical k-PD battery), applied here without local search/ALNS so that k-PD is the
only difference from the article configuration.

Budget: CPU time of the process (time.process_time) measured from the start of the search, not evaluations. Every
recorded candidate gets the CPU offset at which it was recorded. The search stops at the first full-chromosome
evaluation or k-PD call after the cap; candidates recorded after the cap are kept in the file but excluded from the
metric (the metric uses only candidates with offset <= cap), so the small overshoot does not count. Evaluations are
recorded (Péricles asked for "avaliações registradas"): the solver counter includes every k-PD route evaluation,
but nsga2_v6_advanced records (appends) only the k-PD routes without violations; the difference is reported as
unrecorded infeasible k-PD route evaluations (they could not contribute feasible points). CPU time is less sensitive to machine load than wall time but
not immune to it (shared caches, frequency scaling); runs of the three methods are interleaved by the launcher.

  python -m experiments.ieee_access_readiness_review.kpd_tempo_item11_20261208 --instance <path> --method kpd3 \
      --seed 49101 --cpu-seconds 180 --output-dir <new dir>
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
from nsga2_v6_advanced import EvaluationBudgetReached  # noqa: E402
from src.instance_readers.cordeau_reader import read_cordeau_instance  # noqa: E402

V4_PARAMETERS = {'pop_size': 20, 'ppdd_attempts': 8, 'local_search_attempts': 3, 'max_archive_size': 100}
METHODS = {'pure': {'prob_ppdd': 0.0, 'pd_pattern_max_k': 2},
           'ppdd': {'prob_ppdd': 0.25, 'pd_pattern_max_k': 2},
           'kpd3': {'prob_ppdd': 0.25, 'pd_pattern_max_k': 3}}
GENERATIONS_UNBOUNDED = 10 ** 7
CHECKPOINT_FRACTIONS = (0.25, 0.5, 1.0)


class TimedList(list):
    """List that stores, for each appended candidate, the CPU offset (s) since `start`."""

    def __init__(self, start):
        super().__init__()
        self.start = start
        self.offsets = []

    def append(self, item):
        self.offsets.append(time.process_time() - self.start)
        super().append(item)


class TimeCappedNSGA2(FactorialNSGA2):
    def arm(self, cpu_seconds):
        self._cap = float(cpu_seconds)
        self._t0 = time.process_time()
        self.evaluated_candidates = TimedList(self._t0)

    def _check_time(self):
        if time.process_time() - self._t0 >= self._cap:
            raise EvaluationBudgetReached(f'CPU budget of {self._cap} s reached')

    def avaliar_solucao(self, cromossomo):
        self._check_time()
        return super().avaliar_solucao(cromossomo)

    def aplicar_operador_ppdd(self, sol):
        self._check_time()
        return super().aplicar_operador_ppdd(sol)


def nondominated(points):
    front = []
    for p in sorted(points):
        if any(q[0] <= p[0] and q[1] <= p[1] and q[2] <= p[2] for q in front):
            continue
        front = [q for q in front if not (p[0] <= q[0] and p[1] <= q[1] and p[2] <= q[2])] + [p]
    return front


def _digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def _save_new(path, data):
    with Path(path).open('x', encoding='utf-8') as f:
        json.dump(data, f, indent=1, ensure_ascii=False, allow_nan=False)
        f.write('\n')


def record(solver, cap):
    cands, offs = solver.evaluated_candidates, solver.evaluated_candidates.offsets
    first, routes = {}, {}
    for i, (sol, t) in enumerate(zip(cands, offs)):
        if sol.viavel:
            p = (float(sol.distancia), float(sol.tempo_total), float(sol.tempo_espera))
            if p not in first:
                first[p] = (i, t)
                routes[p] = sol.rotas
    keep, per = set(), {}
    for frac in CHECKPOINT_FRACTIONS:
        t_cut = frac * cap
        pts = [p for p, (i, t) in first.items() if t <= t_cut]
        front = nondominated(pts)
        keep.update(front)
        per[str(frac)] = {'cpu_seconds': t_cut, 'candidates': sum(1 for t in offs if t <= t_cut),
                          'distinct_feasible_points': len(pts), 'nondominated_points': len(front),
                          'best_distance': min((p[0] for p in pts), default=None)}
    points = [[*p, i, t] for p, (i, t) in sorted(first.items(), key=lambda kv: kv[1][0])]
    return {'definition': ['distancia', 'tempo_total', 'tempo_espera', 'first_candidate_index', 'cpu_offset_seconds'],
            'recorded_candidates': len(cands), 'candidates_within_cap': sum(1 for t in offs if t <= cap),
            'points': points, 'per_checkpoint': per,
            'example_routes_by_first_index': {str(first[p][0]): routes[p] for p in keep}}


def pin_to_logical_cpu(cpu_index):
    """Windows only: restrict this process to one logical CPU before timing starts (SetProcessAffinityMask)."""
    import ctypes
    k = ctypes.windll.kernel32
    k.GetCurrentProcess.restype = ctypes.c_void_p
    if not k.SetProcessAffinityMask(ctypes.c_void_p(k.GetCurrentProcess()), ctypes.c_size_t(1 << cpu_index)):
        raise OSError('SetProcessAffinityMask failed')


def execute(instance_path, output_dir, *, method, seed, cpu_seconds, pin_cpu=None):
    if method not in METHODS:
        raise ValueError(method)
    instance_path = Path(instance_path).resolve()
    sources = [instance_path, Path(__file__), ROOT / 'experiments/article_vrppdtw/run_ablation_study.py',
               ROOT / 'nsga2_v6_advanced.py', ROOT / 'decodificador_v3.py', ROOT / 'src/route_schedule_optimizer.py',
               ROOT / 'src/instance_readers/cordeau_reader.py']
    hashes = {(str(p.relative_to(ROOT)).replace('\\', '/') if p.is_relative_to(ROOT) else p.name): _digest(p) for p in sources}
    config = {'method': method, 'seed': seed, 'cpu_seconds': cpu_seconds, 'parameters': V4_PARAMETERS, **METHODS[method],
              'decoder': 'route_schedule_optimizer', 'local_search': 0., 'alns': 0.,
              'objectives': ['distancia', 'inconveniencia_passageiro'], 'constraint_dominance': True,
              'checkpoint_fractions': list(CHECKPOINT_FRACTIONS), 'pinned_logical_cpu': pin_cpu}
    fingerprint = hashlib.sha256(json.dumps({'config': config, 'hashes': hashes}, sort_keys=True).encode()).hexdigest()
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=False)
    _save_new(output_dir / 'started.json', {'config': config, 'input_sha256': hashes, 'fingerprint': fingerprint,
                                             'python': platform.python_version(), 'status': 'started'})
    try:
        if pin_cpu is not None:
            pin_to_logical_cpu(pin_cpu)
        instance = read_cordeau_instance(instance_path)
        solver = TimeCappedNSGA2(instance, generations=GENERATIONS_UNBOUNDED, instance_path=str(instance_path), seed=seed,
                                 decoder_mode='route_schedule_optimizer', max_evaluations=None, prob_local_search=0.0,
                                 prob_alns=0.0, objective_names=['distancia', 'inconveniencia_passageiro'],
                                 constraint_dominance=True, **V4_PARAMETERS, **METHODS[method])
        wall = time.perf_counter()
        with (output_dir / 'solver_stdout.log').open('x', encoding='utf-8') as log, contextlib.redirect_stdout(log):
            solver.arm(cpu_seconds)
            try:
                solver.evoluir()
                status = 'generations_exhausted'
            except EvaluationBudgetReached:
                status = 'cpu_budget_reached'
        cpu_used = time.process_time() - solver._t0
        wall = time.perf_counter() - wall
        unrecorded = solver.avaliacoes - len(solver.evaluated_candidates)
        if not 0 <= unrecorded <= solver.ppdd_evaluated_candidates:
            raise RuntimeError('counter and recorded candidates differ beyond unrecorded infeasible k-PD routes')
        rec = record(solver, cpu_seconds)
        _save_new(output_dir / 'curve_points.json', rec)
        result = {'config': config, 'fingerprint': fingerprint, 'status': status, 'evaluations_total': solver.avaliacoes,
                  'recorded_candidates_within_cap': rec['candidates_within_cap'],
                  'unrecorded_infeasible_kpd_route_evaluations': unrecorded,
                  'ppdd_evaluated_candidates': solver.ppdd_evaluated_candidates,
                  'ppdd_feasible_candidates': solver.ppdd_feasible_candidates,
                  'ppdd_improvements': solver.ppdd_improvements,
                  'kpd_evaluated_by_pattern': solver.kpd_evaluated_by_pattern,
                  'per_checkpoint': rec['per_checkpoint'], 'cpu_seconds_used': cpu_used, 'wall_seconds': wall,
                  'curve_points_sha256': _digest(output_dir / 'curve_points.json')}
        _save_new(output_dir / 'result.json', result)
        return result
    except Exception as exc:
        _save_new(output_dir / 'failed.json', {'type': type(exc).__name__, 'message': str(exc)})
        raise


def main(argv=None):
    p = argparse.ArgumentParser()
    p.add_argument('--instance', required=True)
    p.add_argument('--method', required=True, choices=list(METHODS))
    p.add_argument('--seed', type=int, required=True)
    p.add_argument('--cpu-seconds', type=float, required=True)
    p.add_argument('--output-dir', required=True)
    p.add_argument('--pin-cpu', type=int, default=None, help='logical CPU index to pin this process to (Windows)')
    a = p.parse_args(argv)
    r = execute(a.instance, a.output_dir, method=a.method, seed=a.seed, cpu_seconds=a.cpu_seconds, pin_cpu=a.pin_cpu)
    print(json.dumps({'status': r['status'], 'recorded_within_cap': r['recorded_candidates_within_cap'],
                      'ppdd_evaluated': r['ppdd_evaluated_candidates'], 'cpu': round(r['cpu_seconds_used'], 1),
                      'wall': round(r['wall_seconds'], 1)}))


if __name__ == '__main__':
    main()
