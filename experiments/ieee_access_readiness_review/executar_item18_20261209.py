"""Item 18: one run of either method of the item-10 comparison on any Cordeau-format instance (9/12/2026).
  factorial_2d_constraint -> formulacoes_item16_20261208.execute (article's 2D NSGA-II, V4 parameters; identical to the
                             item-9/item-16 runs; writes curve_points.json with distinct feasible (D, total, waiting))
  heuristic_sampling      -> amostragem_heuristica_item10_20261207.execute (writes neutral_evaluated.json sidecar)
Both use the route_schedule_optimizer decoder and 1000 complete evaluations. Existing runners are only imported.

  python -m experiments.ieee_access_readiness_review.executar_item18_20261209 --method M --instance P --seed N \
      --output-dir D [--pin-cpu C]
"""
from __future__ import annotations

import argparse
import json

from experiments.ieee_access_readiness_review import amostragem_heuristica_item10_20261207 as sampling
from experiments.ieee_access_readiness_review import formulacoes_item16_20261208 as formulations
from experiments.ieee_access_readiness_review.kpd_tempo_item11_20261208 import pin_to_logical_cpu

METHODS = ('factorial_2d_constraint', 'heuristic_sampling')
EVALUATIONS = 1000


def execute(method, instance, seed, output_dir, pin_cpu=None):
    if method == 'factorial_2d_constraint':
        return formulations.execute(instance, output_dir, method=method, seed=seed, max_evaluations=EVALUATIONS,
                                    pin_cpu=pin_cpu)
    if method == 'heuristic_sampling':
        if pin_cpu is not None:
            pin_to_logical_cpu(pin_cpu)
        return sampling.execute(instance, output_dir, seed=seed, evaluations=EVALUATIONS)
    raise ValueError(method)


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument('--method', choices=METHODS, required=True)
    ap.add_argument('--instance', required=True)
    ap.add_argument('--seed', type=int, required=True)
    ap.add_argument('--output-dir', required=True)
    ap.add_argument('--pin-cpu', type=int)
    a = ap.parse_args(argv)
    r = execute(a.method, a.instance, a.seed, a.output_dir, a.pin_cpu)
    print(json.dumps({'method': a.method, 'evaluations': r.get('evaluations') or r.get('metrics', {}).get('evaluations'),
                      'wall_seconds': r.get('wall_seconds')}))


if __name__ == '__main__':
    main()
