"""PRE-DECLARED analysis of the item-11 campaign (k-PD under comparable CPU time). Written 8/12/2026 BEFORE any
campaign data.

Decisions accepted by the author on 8/12 ("Aceito as recomendações" of PROTOCOLO_PROPOSTO_ITEM11_20261208.md);
this is NOT Péricles' approval.

- Grid: 6 Cordeau instances x {pure, ppdd, kpd3} x seeds 41001-41030; 120 CPU seconds per run, each run pinned to one
  performance-core logical CPU (0, 2, 4, 6, 8 or 10), at most 6 simultaneous runs (kpd_tempo_item11_20261208.py).
- HV rule (as item 9): fixed boxes of referencias_propostas_2x2_20261202.json, lower [0,0,0]; HV of the distinct
  feasible 3D points recorded at CPU offset <= cut that lie strictly inside the box; points outside excluded and
  counted; empty set gives HV 0.
- Family (confirmatory): 12 contrasts, per instance ppdd - pure and kpd3 - pure, primary HV (50%) at 120 s.
  Exact two-sided paired Wilcoxon (paired_analysis_guard.analyze_pair), Holm within these 12, alpha 0.05.
  Positive differences favor the k-PD variant.
- Evaluability: an instance is evaluable only if its 90 runs are complete and consistent (result.json, status
  cpu_budget_reached, config method/seed/120 s, pinned CPU in {0,2,4,6,8,10}, curve_points SHA-256 matching).
  Otherwise its 2 contrasts enter Holm with p = 1 and m stays 12.
- Descriptive only: paired percentile bootstrap of the median difference (10,000 resamples, seed 42999, 95%);
  per instance, method and cut (30, 60, 120 s) and arm (50%, 20%): HV quartiles; best feasible distance; recorded
  candidates; total evaluations (counter, including unrecorded infeasible k-PD routes); k-PD route evaluations;
  wall seconds; points outside the box; median paired difference kpd3 - ppdd (no test).
- Non-significance is not equivalence (item 13); no TOST. Pairing by seed is nominal.

Run once, only after 540/540 runs:
  python -m experiments.ieee_access_readiness_review.analisar_item11_20261208 --analisar
Without --analisar it only reports progress. Output: resultado_item11/analise_<UTC>.json (exclusive creation).
"""
from __future__ import annotations

import argparse
import hashlib
import json
import statistics
from datetime import datetime, timezone
from pathlib import Path

from experiments.ieee_access_readiness_review.neutral_hypervolume import hypervolume_3d
from experiments.ieee_access_readiness_review.paired_analysis_guard import (
    adjust_family, analyze_pair, percentile_interval_paired_median,
)

HERE = Path(__file__).resolve().parent
RUNS = HERE / 'campanha_item11_20261208'
OUT = HERE / 'resultado_item11'
REFS = json.loads((HERE / 'referencias_propostas_2x2_20261202.json').read_text(encoding='utf-8'))['instances']
ARMS = {'primary': 'proposed_primary_50_percent', 'sensitivity': 'proposed_sensitivity_20_percent'}
INSTANCES = ['a2-16', 'a3-24', 'a4-32', 'b2-16', 'b3-24', 'b4-32']
METHODS = ['pure', 'ppdd', 'kpd3']
VARIANTS = ['ppdd', 'kpd3']
SEEDS = list(range(41001, 41031))
CPU_SECONDS = 120.0
CUTS = [30.0, 60.0, 120.0]
PINNED = {0, 2, 4, 6, 8, 10}
BOOTSTRAP_SEED, RESAMPLES, ALPHA = 42999, 10000, 0.05


def _nondominated(points):
    front = []
    for p in sorted(points):
        if any(q[0] <= p[0] and q[1] <= p[1] and q[2] <= p[2] for q in front):
            continue
        front = [q for q in front if not (p[0] <= q[0] and p[1] <= q[1] and p[2] <= q[2])] + [p]
    return front


def hv_cut(points, t_cut, bound):
    pts = {tuple(p[:3]) for p in points if p[4] <= t_cut}
    ref = bound['reference']
    inside = [p for p in pts if all(x < r for x, r in zip(p, ref))]
    front = _nondominated(inside)
    return {'hv': hypervolume_3d(front, bound['lower'], ref) if front else 0.0, 'points': len(pts),
            'outside': len(pts) - len(inside), 'best_distance': min((p[0] for p in pts), default=None)}


def _quart(values):
    v = sorted(values)
    q = statistics.quantiles(v, n=4, method='inclusive')
    return {'n': len(v), 'median': statistics.median(v), 'q1': q[0], 'q3': q[2], 'min': v[0], 'max': v[-1]}


def collect():
    rows, problems = [], []
    for inst in INSTANCES:
        for method in METHODS:
            for seed in SEEDS:
                d = RUNS / inst / method / str(seed)
                res, cp = d / 'result.json', d / 'curve_points.json'
                if not res.exists() or not cp.exists():
                    problems.append([inst, method, seed, 'missing']); continue
                r = json.loads(res.read_text(encoding='utf-8'))
                c = r['config']
                ok = (c['method'] == method and c['seed'] == seed and float(c['cpu_seconds']) == CPU_SECONDS
                      and c.get('pinned_logical_cpu') in PINNED and r['status'] == 'cpu_budget_reached'
                      and hashlib.sha256(cp.read_bytes()).hexdigest() == r['curve_points_sha256'])
                if not ok:
                    problems.append([inst, method, seed, 'inconsistent or incomplete']); continue
                pts = json.loads(cp.read_text(encoding='utf-8'))['points']
                curve = {t: {arm: hv_cut(pts, t, REFS[inst][key]) for arm, key in ARMS.items()} for t in CUTS}
                rows.append({'instance': inst, 'method': method, 'seed': seed, 'curve': curve,
                             'recorded_within_cap': r['recorded_candidates_within_cap'],
                             'evaluations_total': r['evaluations_total'],
                             'kpd_route_evaluations': r['ppdd_evaluated_candidates'],
                             'wall_seconds': r['wall_seconds'], 'cpu_seconds_used': r['cpu_seconds_used']})
    return rows, problems


def analyse(rows):
    tests = []
    for inst in INSTANCES:
        sub = [r for r in rows if r['instance'] == inst]
        evaluable = len(sub) == len(METHODS) * len(SEEDS)
        for variant in VARIANTS:
            if not evaluable:
                tests.append({'instance': inst, 'right': variant, 'left': 'pure', 'evaluable': False,
                              'test': {'p_value': 1.0, 'note': 'not evaluable; p=1 only for Holm'}})
                continue
            values = [{'instance': inst, 'method': r['method'], 'seed': r['seed'], 'status': 'ok',
                       'value': r['curve'][CPU_SECONDS]['primary']['hv']} for r in sub if r['method'] in ('pure', variant)]
            t = analyze_pair(values, instance=inst, left='pure', right=variant, expected_seeds=SEEDS, higher_is_better=True)
            t['evaluable'] = True
            t['bootstrap_descriptive'] = percentile_interval_paired_median(
                t['differences_right_favorable_positive'], bootstrap_seed=BOOTSTRAP_SEED, resamples=RESAMPLES)
            tests.append(t)
    for t, p in zip(tests, adjust_family(tests)):
        t['p_holm'] = p
        t['reject_at_alpha_holm'] = bool(t['evaluable'] and p <= ALPHA)
    descriptive = {}
    for inst in INSTANCES:
        descriptive[inst] = {}
        for method in METHODS:
            sub = [r for r in rows if r['instance'] == inst and r['method'] == method]
            if not sub:
                continue
            cell = {'recorded_within_cap': _quart([r['recorded_within_cap'] for r in sub]),
                    'evaluations_total': _quart([r['evaluations_total'] for r in sub]),
                    'kpd_route_evaluations': _quart([r['kpd_route_evaluations'] for r in sub]),
                    'wall_seconds': _quart([r['wall_seconds'] for r in sub])}
            for t in CUTS:
                for arm in ARMS:
                    cell[f'{int(t)}s|{arm}|hv'] = _quart([r['curve'][t][arm]['hv'] for r in sub])
                    cell[f'{int(t)}s|{arm}|outside_total'] = sum(r['curve'][t][arm]['outside'] for r in sub)
                bd = [r['curve'][t]['primary']['best_distance'] for r in sub if r['curve'][t]['primary']['best_distance'] is not None]
                if bd:
                    cell[f'{int(t)}s|best_distance'] = _quart(bd)
            descriptive[inst][method] = cell
        by = {m: {r['seed']: r['curve'][CPU_SECONDS]['primary']['hv'] for r in rows if r['instance'] == inst and r['method'] == m}
              for m in ('ppdd', 'kpd3')}
        common = sorted(set(by['ppdd']) & set(by['kpd3']))
        if common:
            descriptive[inst]['kpd3_minus_ppdd_median_paired_hv_120s'] = statistics.median(by['kpd3'][s] - by['ppdd'][s] for s in common)
    return {'status': 'analysed', 'utc': datetime.now(timezone.utc).isoformat(),
            'family': {'size': 12, 'alpha': ALPHA, 'budget_cpu_seconds': CPU_SECONDS, 'arm': 'primary',
                       'adjustment': 'Holm within the 12 only', 'direction': 'positive difference favors the k-PD variant'},
            'tests': tests, 'descriptive': descriptive,
            'cpu_seconds_total': sum(r['cpu_seconds_used'] for r in rows),
            'notes': ['Pre-declared before data; one run.', 'Non-significance is not equivalence; no TOST.',
                      'Cuts at 30 and 60 s and kpd3 vs ppdd are descriptive only.', 'Pairing by seed is nominal.',
                      'HV rule: points outside the box excluded and counted.']}


def main(argv=None):
    p = argparse.ArgumentParser()
    p.add_argument('--analisar', action='store_true')
    a = p.parse_args(argv)
    if not a.analisar:
        done = sum(1 for i in INSTANCES for m in METHODS for s in SEEDS if (RUNS / i / m / str(s) / 'result.json').exists())
        print(json.dumps({'complete_runs': done, 'planned': len(INSTANCES) * len(METHODS) * len(SEEDS)}))
        return
    rows, problems = collect()
    print(json.dumps({'complete_runs': len(rows), 'problems': problems[:10]}))
    if len(rows) != len(INSTANCES) * len(METHODS) * len(SEEDS) or problems:
        print('refused: campaign not complete or with problems'); return
    out = analyse(rows)
    OUT.mkdir(exist_ok=True)
    stamp = out['utc'].replace(':', '').replace('-', '')[:15]
    with (OUT / f'analise_{stamp}.json').open('x', encoding='utf-8') as f:
        json.dump(out, f, indent=1, ensure_ascii=False)
    for t in out['tests']:
        print(t['instance'], t['right'], t.get('test', {}).get('p_value'), t['p_holm'], t['reject_at_alpha_holm'])


if __name__ == '__main__':
    main()
