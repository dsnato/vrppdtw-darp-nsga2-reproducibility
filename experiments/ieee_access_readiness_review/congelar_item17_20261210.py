"""Writes PROTOCOLO_CONGELADO_ITEM17_20261210.json once (exclusive creation): grid, analysis decision and SHA-256 of
every file the campaign and the analysis depend on. Local hashes, not an independent preregistration.

Run ONLY after (1) the author accepted the design of PROTOCOLO_PROPOSTO_ITEM17_20261209.md (section 5, with the
cooling decided in section 7) and that acceptance is written in its status line, and (2) the pilot
(piloto_item17_20261209, seed 43001, 6 instances x 2 cooling arms) is complete. Both are checked below.
  python -m experiments.ieee_access_readiness_review.congelar_item17_20261210 [--check]
--check verifies the preconditions and prints what would be frozen, writing nothing.
"""
import argparse
import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
R = 'experiments/ieee_access_readiness_review/'
INSTANCES = ['a2-16', 'a3-24', 'a4-32', 'b2-16', 'b3-24', 'b4-32']
SEEDS = list(range(42001, 42031))  # same seeds as item 16 (nominal pairing)
PRIMARY_COOLING, SENSITIVITY = 'scaled', ['paper']
PILOT = HERE / 'piloto_item17_20261209'
PROPOSAL = HERE / 'PROTOCOLO_PROPOSTO_ITEM17_20261209.md'
OUT = HERE / 'PROTOCOLO_CONGELADO_ITEM17_20261210.json'
FILES = [R + f for f in (
    'alns_item17_20261209.py', 'lancar_item17_20261209.py', 'analisar_item17_20261209.py',
    'test_alns_item17_20261209.py', 'congelar_item17_20261210.py', 'PROTOCOLO_PROPOSTO_ITEM17_20261209.md',
    'kpd_tempo_item11_20261208.py', 'paired_analysis_guard.py', 'resultado_item16/sha256_campanha_item16.txt',
    'PROTOCOLO_CONGELADO_ITEM16_20261208.json')] + [
    'src/route_schedule_optimizer.py', 'src/independent_route_validator.py', 'src/instance_readers/cordeau_reader.py',
    'src/problem_instance.py'] + ['benchmarks/cordeau_darp/official/' + i for i in INSTANCES]


def preconditions():
    problems = []
    status = PROPOSAL.read_text(encoding='utf-8').splitlines()[2]
    if 'ACEITA' not in status.upper():
        problems.append('proposal status line does not record the author acceptance (ACEITA)')
    missing = [f'{i}/{arm}' for i in INSTANCES for arm in ('alns', 'alns_paper')
               if not (PILOT / i / arm / '43001' / 'result.json').exists()]
    if missing:
        problems.append(f'pilot incomplete: {missing}')
    absent = [f for f in FILES if not (ROOT / f).exists()]
    if absent:
        problems.append(f'missing files: {absent}')
    return problems


def build():
    return {
        'utc': datetime.now(timezone.utc).isoformat(),
        'status': 'frozen_before_data_local_hashes_not_independent_preregistration',
        'item': 'Péricles item 17: comparison with an ALNS inspired by Ropke and Pisinger (2006)',
        'decisions': 'Option (a) chosen by the author on 8/12 (PROPOSTA_ITENS15A18_20261208.md §7); cooling decided by '
                     'delegation of the author on 9/12 (proposal §7); design accepted by the author (proposal status '
                     'line); not an approval by Péricles',
        'grid': {'instances': INSTANCES, 'seeds': SEEDS, 'max_evaluations': 1000, 'cooling_mode': PRIMARY_COOLING,
                 'sensitivity_cooling_modes': SENSITIVITY, 'pinned_logical_cpus': [0, 2, 4, 6, 8, 10],
                 'jobs': len(INSTANCES) * len(SEEDS) * (1 + len(SENSITIVITY)),
                 'machine': '12th Gen Intel Core i7-12700H (6 performance cores with 2 threads each, 8 efficiency cores)'},
        'analysis': {'comparison': 'ALNS (scaled cooling, left) vs article 2D NSGA-II factorial_2d_constraint (right, '
                                   'item-16 campaign data, same seeds, bytes checked against the item-16 hash list)',
                     'metric': 'best feasible distance within 1000 evaluations (lower is better)',
                     'test': 'exact two-sided paired Wilcoxon, Holm over the 6 instances, alpha 0.05',
                     'not_evaluable': 'any missing run, run without feasible solution or failed check -> p = 1, '
                                      'family size kept',
                     'descriptive': 'paired percentile bootstrap of the median difference (10000, seed 49999), '
                                    'wins/ties/losses, gap to the BKS of the article table, CPU and wall time',
                     'sensitivity': 'paper cooling arm: descriptive only, never tested, not in Holm',
                     'caveats': ['distance-only comparison favors the single-objective ALNS by construction',
                                 'implementation inspired by R&P, not the original code',
                                 'non-significance is not equivalence; pairing by seed is nominal'],
                     'script': R + 'analisar_item17_20261209.py', 'run_once': True},
        'pilot': 'piloto_item17_20261209 (seed 43001) is exploratory, used only to measure time',
        'artifacts_sha256': {f: hashlib.sha256((ROOT / f).read_bytes()).hexdigest() for f in FILES},
    }


def main(argv=None):
    p = argparse.ArgumentParser()
    p.add_argument('--check', action='store_true')
    a = p.parse_args(argv)
    problems = preconditions()
    if a.check:
        print(json.dumps({'preconditions_ok': not problems, 'problems': problems, 'files': len(FILES),
                          'jobs': len(INSTANCES) * len(SEEDS) * (1 + len(SENSITIVITY))}, ensure_ascii=False, indent=1))
        return
    if problems:
        raise SystemExit('refused: ' + '; '.join(problems))
    with OUT.open('x', encoding='utf-8') as f:
        json.dump(build(), f, indent=1, ensure_ascii=False)
    print(hashlib.sha256(OUT.read_bytes()).hexdigest(), len(FILES))


if __name__ == '__main__':
    main()
