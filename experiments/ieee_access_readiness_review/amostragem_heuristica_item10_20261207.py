"""Item 10 (Péricles): heuristic-initialization sampling baseline. EXPERIMENTAL, not a campaign runner.

Created 7/12/2026 as a new dated module; does not edit hash-bound files (simple_baseline_controls.py,
run_simple_controls.py, run_ablation_study.py, nsga2_v6_advanced.py are only imported).

What it does: draws chromosomes from the SAME rule NSGA2Advanced.inicializar_populacao uses for the
initial population of every factorial cell (strategies cycled in the same order: random, earliest_deadline,
nearest, spatial_cluster, temporal_cluster, incremental_cost; a heuristic chromosome receives
_mutacao_simples with probability 0.35), and evaluates them with the same solver class, decoder
(route_schedule_optimizer), cache and evaluation cap as the v4 campaign, until the cap is reached or an
attempt limit stops it. No selection, crossover, evolution or local search.

So it answers: "with the same decoder and the same 1000 evaluations, does NSGA-II do better than repeatedly
sampling its own heuristic initialization?" (random search, the other simple baseline, was already in v4).

Limitations (also written into every result):
- unmutated heuristic chromosomes are deterministic, so repeats hit the cache and consume no evaluation;
- the sampling distribution mirrors the initialization rule; it is not claimed to be a tuned heuristic;
- the same seed does not give the same random stream as the factorial runs.

Usage (one run per NEW directory; refuses to overwrite):
  python -m experiments.ieee_access_readiness_review.amostragem_heuristica_item10_20261207 \
      --instance benchmarks/cordeau_darp/official/a2-16 --output-dir <new dir> --seed 39001
"""
from __future__ import annotations

import argparse
import hashlib
import json
import platform
import random
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from experiments.article_vrppdtw.run_ablation_study import FactorialNSGA2  # noqa: E402
from experiments.ieee_access_readiness_review.neutral_evaluation_archive import write_evaluation_record  # noqa: E402
from src.instance_readers.cordeau_reader import read_cordeau_instance  # noqa: E402

STRATEGIES = ('random', 'earliest_deadline', 'nearest', 'spatial_cluster', 'temporal_cluster', 'incremental_cost')
MUTATION_PROBABILITY = 0.35  # same constant as NSGA2Advanced.inicializar_populacao
LIMITATIONS = [
    'Experimental baseline: mirrors the NSGA-II initialization rule; not a tuned constructive heuristic.',
    'Unmutated heuristic chromosomes are deterministic; repeats hit the cache and consume no evaluation.',
    'Same seed does not give the same random stream as the factorial or random-search runs.',
    'Route representatives require independent validation before any claim.',
]


def heuristic_sampling(solver, *, target_evaluations, max_attempts):
    """Sample from the initialization rule until the evaluation cap or the attempt limit."""
    if target_evaluations <= 0 or max_attempts <= 0:
        raise ValueError('Limits must be positive')
    if solver.avaliacoes != 0 or solver.evaluated_candidates:
        raise ValueError('Expected a fresh solver')
    if solver.max_evaluations != target_evaluations:
        raise ValueError('Solver evaluation limit must match target')
    attempts = cache_hits = 0
    by_strategy = {s: {'draws': 0, 'new_evaluations': 0, 'mutated': 0} for s in STRATEGIES}
    while solver.avaliacoes < target_evaluations and attempts < max_attempts:
        strategy = STRATEGIES[attempts % len(STRATEGIES)]
        if strategy == 'random':
            chromosome = solver.novo_cromossomo()
        else:
            chromosome = solver.novo_cromossomo_heuristico(strategy)
            if random.random() < MUTATION_PROBABILITY:
                chromosome = solver._mutacao_simples(chromosome, solver.inst)
                by_strategy[strategy]['mutated'] += 1
        before = solver.avaliacoes
        solver.avaliar_solucao(chromosome)
        by_strategy[strategy]['draws'] += 1
        if solver.avaliacoes == before:
            cache_hits += 1
        elif solver.avaliacoes == before + 1:
            by_strategy[strategy]['new_evaluations'] += 1
        else:
            raise RuntimeError('Unexpected evaluation-counter change')
        attempts += 1
    return {'status': 'evaluation_budget_reached' if solver.avaliacoes == target_evaluations else 'attempt_limit_reached',
            'attempts': attempts, 'cache_hits': cache_hits, 'evaluations': solver.avaliacoes,
            'recorded_candidates': len(solver.evaluated_candidates), 'by_strategy': by_strategy,
            'sampling': 'NSGA2Advanced.inicializar_populacao rule, strategies cycled, mutation p=0.35 on heuristics'}


def _digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def _save_new(path, data):
    with Path(path).open('x', encoding='utf-8') as f:
        json.dump(data, f, indent=2, ensure_ascii=False, allow_nan=False)
        f.write('\n')


def execute(instance_path, output_dir, *, seed, population=20, evaluations=1000, max_attempts=10000):
    instance_path = Path(instance_path).resolve()
    if not instance_path.is_file():
        raise FileNotFoundError(instance_path)
    sources = [instance_path, Path(__file__), ROOT / 'experiments/ieee_access_readiness_review/neutral_evaluation_archive.py',
               ROOT / 'experiments/article_vrppdtw/run_ablation_study.py', ROOT / 'nsga2_v6_advanced.py',
               ROOT / 'decodificador_v3.py', ROOT / 'src/instance_readers/cordeau_reader.py']
    hashes = {(str(p.relative_to(ROOT)) if p.is_relative_to(ROOT) else p.name): _digest(p) for p in sources}
    config = {'mode': 'heuristic_sampling', 'seed': seed, 'population_for_solver': population,
              'max_evaluations': evaluations, 'max_attempts': max_attempts, 'decoder': 'route_schedule_optimizer',
              'mutation_probability': MUTATION_PROBABILITY, 'strategies': list(STRATEGIES),
              'local_search': 0., 'alns': 0., 'ppdd': 0., 'cache': True}
    fingerprint = hashlib.sha256(json.dumps({'config': config, 'hashes': hashes}, sort_keys=True).encode()).hexdigest()
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=False)
    _save_new(output_dir / 'started.json', {'config': config, 'input_sha256': hashes, 'fingerprint': fingerprint,
                                             'python': platform.python_version(), 'status': 'started'})
    try:
        instance = read_cordeau_instance(instance_path)
        solver = FactorialNSGA2(instance, pop_size=population, generations=1, seed=seed,
                                decoder_mode='route_schedule_optimizer', max_evaluations=evaluations,
                                prob_local_search=0., prob_alns=0., prob_ppdd=0.,
                                objective_names=['distancia', 'inconveniencia_passageiro'], constraint_dominance=True)
        wall, cpu = time.perf_counter(), time.process_time()
        metrics = heuristic_sampling(solver, target_evaluations=evaluations, max_attempts=max_attempts)
        wall, cpu = time.perf_counter() - wall, time.process_time() - cpu
        sidepath = output_dir / 'neutral_evaluated.json'
        sidecar = write_evaluation_record(solver.evaluated_candidates, sidepath, run_fingerprint=fingerprint)
        feasible_recorded = sum(1 for s in solver.evaluated_candidates if s.viavel)
        result = {'config': config, 'metrics': metrics, 'fingerprint': fingerprint,
                  'feasible_recorded_candidates': feasible_recorded,
                  'sidecar_recorded_complete_candidates': sidecar.get('recorded_complete_candidates'),
                  'wall_seconds': wall, 'cpu_seconds': cpu, 'sidecar_sha256': _digest(sidepath),
                  'timing_scope': 'Sampling loop only; excludes reading, construction, serialization.',
                  'limitations': LIMITATIONS}
        _save_new(output_dir / 'result.json', result)
        return result
    except Exception as exc:
        _save_new(output_dir / 'failed.json', {'type': type(exc).__name__, 'message': str(exc)})
        raise


def main(argv=None):
    p = argparse.ArgumentParser()
    p.add_argument('--instance', required=True)
    p.add_argument('--output-dir', required=True)
    p.add_argument('--seed', type=int, required=True)
    p.add_argument('--population', type=int, default=20)
    p.add_argument('--evaluations', type=int, default=1000)
    p.add_argument('--max-attempts', type=int, default=10000)
    a = p.parse_args(argv)
    r = execute(a.instance, a.output_dir, seed=a.seed, population=a.population, evaluations=a.evaluations,
                max_attempts=a.max_attempts)
    print(json.dumps({k: r['metrics'][k] for k in ('status', 'attempts', 'cache_hits', 'evaluations')}
                     | {'wall_seconds': round(r['wall_seconds'], 2)}))


if __name__ == '__main__':
    main()
