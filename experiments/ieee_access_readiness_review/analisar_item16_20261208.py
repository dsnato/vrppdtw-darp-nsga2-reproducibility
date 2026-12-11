"""PRE-DECLARED analysis of the item-16 campaign (NSGA-II 3D and NSGA-III 3D). Written 8/12/2026 BEFORE any campaign
data.

Author decision of 8/12 (PROPOSTA_ITENS15A18_20261208.md §7, item 16: "3D + NSGA-III 3D"); NOT Péricles' approval.

- Grid: 6 Cordeau instances x {factorial_2d_constraint, factorial_3d_constraint, nsga3_3d_constraint} x seeds
  42001-42030; 1000 evaluations per run (formulacoes_item16_20261208.py); each run pinned to one performance-core
  logical CPU (0, 2, 4, 6, 8 or 10), at most 6 simultaneous runs (timing is descriptive only).
- HV rule (as items 9 and 11): fixed boxes of referencias_propostas_2x2_20261202.json, lower [0,0,0]; HV of the
  distinct feasible (distancia, tempo_total, tempo_espera) points of the 1000 recorded candidates that lie strictly
  inside the box; points outside excluded and counted; empty set gives HV 0.
- Pre-declared caveat: the 3D formulations optimize distancia and tempo_espera, two of the three HV axes, while the
  2D formulation optimizes only distancia; the HV therefore favors the 3D formulations by construction.
- Family (confirmatory): 12 contrasts, per instance (a) factorial_3d_constraint - factorial_2d_constraint and
  (b) nsga3_3d_constraint - factorial_3d_constraint, primary HV (50%). Exact two-sided paired Wilcoxon
  (paired_analysis_guard.analyze_pair), Holm within these 12, alpha 0.05. Positive differences favor the right-hand
  method (the 3D formulation in (a), NSGA-III in (b)).
- Evaluability: an instance is evaluable only if its 90 runs are complete and consistent (result.json, status
  evaluation_budget_reached, 1000 evaluations, config method/seed, pinned CPU in {0,2,4,6,8,10}, curve_points
  SHA-256 matching). Otherwise its 2 contrasts enter Holm with p = 1 and m stays 12.
- Descriptive only: paired percentile bootstrap of the median difference (10,000 resamples, seed 42998, 95%);
  per instance, method and arm (50%, 20%): HV quartiles, best feasible distance, feasible candidates, distinct feasible
  points, points outside the box, wall seconds; NSGA-III niching calls; median paired difference
  nsga3_3d_constraint - factorial_2d_constraint (no test).
- Non-significance is not equivalence (item 13); no TOST. Pairing by seed is nominal.

Run once, only after 540/540 runs:
  python -m experiments.ieee_access_readiness_review.analisar_item16_20261208 --analisar
Without --analisar it only reports progress. Output: resultado_item16/analise_<UTC>.json (exclusive creation).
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
RUNS = HERE / 'campanha_item16_20261208'
OUT = HERE / 'resultado_item16'
REFS = json.loads((HERE / 'referencias_propostas_2x2_20261202.json').read_text(encoding='utf-8'))['instances']
ARMS = {'primary': 'proposed_primary_50_percent', 'sensitivity': 'proposed_sensitivity_20_percent'}
INSTANCES = ['a2-16', 'a3-24', 'a4-32', 'b2-16', 'b3-24', 'b4-32']
M2, M3, N3 = 'factorial_2d_constraint', 'factorial_3d_constraint', 'nsga3_3d_constraint'
METHODS = [M2, M3, N3]
CONTRASTS = [(M2, M3), (M3, N3)]  # (left, right); positive favors right
SEEDS = list(range(42001, 42031))
BUDGET = 1000
PINNED = {0, 2, 4, 6, 8, 10}
BOOTSTRAP_SEED, RESAMPLES, ALPHA = 42998, 10000, 0.05


def _nondominated(points):
    front = []
    for p in sorted(points):
        if any(q[0] <= p[0] and q[1] <= p[1] and q[2] <= p[2] for q in front):
            continue
        front = [q for q in front if not (p[0] <= q[0] and p[1] <= q[1] and p[2] <= q[2])] + [p]
    return front


def hv_budget(points, bound):
    pts = {tuple(p[:3]) for p in points if p[3] < BUDGET}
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
                ok = (c['method'] == method and c['seed'] == seed and c['max_evaluations'] == BUDGET
                      and r['evaluations'] == BUDGET and r['status'] == 'evaluation_budget_reached'
                      and c.get('pinned_logical_cpu') in PINNED
                      and hashlib.sha256(cp.read_bytes()).hexdigest() == r['curve_points_sha256'])
                if not ok:
                    problems.append([inst, method, seed, 'inconsistent or incomplete']); continue
                pts = json.loads(cp.read_text(encoding='utf-8'))['points']
                rows.append({'instance': inst, 'method': method, 'seed': seed,
                             'hv': {arm: hv_budget(pts, REFS[inst][key]) for arm, key in ARMS.items()},
                             'feasible_candidates': r['feasible_candidates'], 'wall_seconds': r['wall_seconds'],
                             'cpu_seconds': r['cpu_seconds'], 'niching_calls': r.get('niching_calls')})
    return rows, problems


def analyse(rows):
    tests = []
    for inst in INSTANCES:
        sub = [r for r in rows if r['instance'] == inst]
        evaluable = len(sub) == len(METHODS) * len(SEEDS)
        for left, right in CONTRASTS:
            if not evaluable:
                tests.append({'instance': inst, 'left': left, 'right': right, 'evaluable': False,
                              'test': {'p_value': 1.0, 'note': 'not evaluable; p=1 only for Holm'}})
                continue
            values = [{'instance': inst, 'method': r['method'], 'seed': r['seed'], 'status': 'ok',
                       'value': r['hv']['primary']['hv']} for r in sub if r['method'] in (left, right)]
            t = analyze_pair(values, instance=inst, left=left, right=right, expected_seeds=SEEDS, higher_is_better=True)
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
            cell = {'feasible_candidates': _quart([r['feasible_candidates'] for r in sub]),
                    'wall_seconds': _quart([r['wall_seconds'] for r in sub])}
            for arm in ARMS:
                cell[f'{arm}|hv'] = _quart([r['hv'][arm]['hv'] for r in sub])
                cell[f'{arm}|outside_total'] = sum(r['hv'][arm]['outside'] for r in sub)
            cell['distinct_feasible_points'] = _quart([r['hv']['primary']['points'] for r in sub])
            bd = [r['hv']['primary']['best_distance'] for r in sub if r['hv']['primary']['best_distance'] is not None]
            if bd:
                cell['best_distance'] = _quart(bd)
            if method == N3:
                cell['niching_calls_feasible'] = _quart([r['niching_calls']['feasible'] for r in sub])
                cell['niching_calls_infeasible'] = _quart([r['niching_calls']['infeasible'] for r in sub])
            descriptive[inst][method] = cell
        by = {m: {r['seed']: r['hv']['primary']['hv'] for r in rows if r['instance'] == inst and r['method'] == m} for m in (M2, N3)}
        common = sorted(set(by[M2]) & set(by[N3]))
        if common:
            descriptive[inst]['nsga3_minus_2d_median_paired_hv'] = statistics.median(by[N3][s] - by[M2][s] for s in common)
    return {'status': 'analysed', 'utc': datetime.now(timezone.utc).isoformat(),
            'family': {'size': 12, 'alpha': ALPHA, 'budget_evaluations': BUDGET, 'arm': 'primary',
                       'contrasts': [f'{r} - {l}' for l, r in CONTRASTS],
                       'adjustment': 'Holm within the 12 only', 'direction': 'positive difference favors the right-hand method'},
            'tests': tests, 'descriptive': descriptive,
            'cpu_seconds_total': sum(r['cpu_seconds'] for r in rows),
            'notes': ['Pre-declared before data; one run.', 'Non-significance is not equivalence; no TOST.',
                      'The 3D formulations optimize two of the three HV axes; the HV favors them by construction.',
                      'NSGA-III minus 2D is descriptive only.', 'Pairing by seed is nominal.',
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
        print(t['instance'], t['right'], '-', t['left'], t.get('test', {}).get('p_value'), t['p_holm'], t['reject_at_alpha_holm'])


if __name__ == '__main__':
    main()
