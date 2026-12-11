"""Item 18: feasibility check of the tight-window variants (9/12/2026). Two independent routes per variant:
  (a) exact: the distance MIP of fronteira_epsilon_item15_20261209 (min distance, no inconvenience bound), time limit
      per variant; a returned incumbent is audited by the independent validator; 'Infeasible' is a solver proof for
      this model and tolerances;
  (b) decoder: one run of the article's 2D NSGA-II (item-16 runner, 1000 evaluations, seed 46001), counting feasible
      candidates; zero feasible candidates does not prove infeasibility.
Runs sequentially, pinned to one efficiency core (default CPU 13) so the running item-15 campaign keeps its cores.
Output: verificacao_janelas_item18_20261209/<variant>.json (exclusive creation) and resumo.json.

  python -m experiments.ieee_access_readiness_review.verificar_janelas_item18_20261209 [--cpu 13] [--time-limit 300]
"""
from __future__ import annotations

import argparse
import contextlib
import io
import json
import time
from pathlib import Path

from experiments.ieee_access_readiness_review.formulacoes_item16_20261208 import build_solver
from experiments.ieee_access_readiness_review.fronteira_epsilon_item15_20261209 import Model, _sha, read_cordeau_instance
from experiments.ieee_access_readiness_review.kpd_tempo_item11_20261208 import pin_to_logical_cpu
from nsga2_v6_advanced import EvaluationBudgetReached

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
VARIANTS = ROOT / 'benchmarks/cordeau_darp/janelas_apertadas_20261209'
OUT = HERE / 'verificacao_janelas_item18_20261209'
SEED = 46001


def check(path, time_limit):
    inst = read_cordeau_instance(path)
    m = Model(inst, time_limit)
    exact = m.solve('distance')
    exact = {k: exact.get(k) for k in ('status', 'wall_seconds', 'objective_value', 'lower_bound', 'mip_gap',
                                        'independent_feasible', 'audited_distance', 'routes')}
    solver = build_solver(inst, 'factorial_2d_constraint', SEED, 1000, str(path))
    w0 = time.perf_counter()
    with contextlib.redirect_stdout(io.StringIO()):
        try:
            solver.evoluir()
        except EvaluationBudgetReached:
            pass
    feas = [s for s in solver.evaluated_candidates if s.viavel]
    decoder = {'evaluations': solver.avaliacoes, 'feasible_candidates': len(feas),
               'best_distance': min((float(s.distancia) for s in feas), default=None),
               'wall_seconds': time.perf_counter() - w0, 'seed': SEED}
    return {'variant': path.name, 'sha256': _sha(path), 'exact_mip': exact, 'decoder_nsga2': decoder}


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument('--cpu', type=int, default=13)
    ap.add_argument('--time-limit', type=float, default=300.0)
    a = ap.parse_args(argv)
    pin_to_logical_cpu(a.cpu)
    OUT.mkdir(exist_ok=True)
    summary = {}
    for path in sorted(p for p in VARIANTS.iterdir() if '-tw' in p.name):
        target = OUT / f'{path.name}.json'
        if target.exists():
            summary[path.name] = json.loads(target.read_text(encoding='utf-8'))
            continue
        res = check(path, a.time_limit)
        with target.open('x', encoding='utf-8') as f:
            json.dump(res, f, indent=1)
        summary[path.name] = res
        e, d = res['exact_mip'], res['decoder_nsga2']
        print(path.name, e['status'], e['audited_distance'], e['independent_feasible'], round(e['wall_seconds'], 1),
              '| decoder feasible', d['feasible_candidates'], d['best_distance'], flush=True)
    with (OUT / 'resumo.json').open('w', encoding='utf-8') as f:
        json.dump({k: {'exact_status': v['exact_mip']['status'], 'exact_distance': v['exact_mip']['audited_distance'],
                       'exact_valid': v['exact_mip']['independent_feasible'], 'exact_gap': v['exact_mip']['mip_gap'],
                       'decoder_feasible': v['decoder_nsga2']['feasible_candidates'],
                       'decoder_best': v['decoder_nsga2']['best_distance']} for k, v in summary.items()}, f, indent=1)


if __name__ == '__main__':
    main()
