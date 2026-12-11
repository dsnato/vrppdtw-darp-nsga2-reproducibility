"""PRE-DECLARED analysis of the item-9 campaign (budget curves). Written 7/12/2026 BEFORE any campaign data.

Decisions accepted by the author on 7/12 ("Sim, prossiga" to the recommendations of
PROTOCOLO_PROPOSTO_ITEM9_20261207.md); this is NOT Péricles' approval.

- Grid: 6 Cordeau instances x {factorial_2d_constraint, heuristic_sampling} x seeds 40001-40030, B_max = 10000,
  one run each (curvas_orcamento_item9_20261207.py). Checkpoints 1000, 2000, 5000, 10000 read as prefixes.
- HV rule (new, declared here): fixed boxes of referencias_propostas_2x2_20261202.json, lower [0,0,0]; HV of the
  distinct feasible 3D points with first index < B that lie strictly inside the box; points beyond the reference in
  any coordinate contribute zero and are excluded and COUNTED. An empty set inside the box gives HV 0.
- Family (confirmatory): 6 contrasts, one per instance, primary HV (50%) at B = 10000,
  factorial_2d_constraint minus heuristic_sampling (positive favors NSGA-II). Exact two-sided paired Wilcoxon
  (paired_analysis_guard.analyze_pair), Holm within these 6 only, alpha 0.05.
- Evaluability: an instance is evaluable only if all 60 runs are complete (result.json, status
  evaluation_budget_reached, 10000 evaluations, config and curve_points SHA-256 matching). Otherwise p = 1 for Holm
  and m stays 6.
- Descriptive only (never used to decide): paired percentile bootstrap of the median difference (10,000 resamples,
  seed 41999, 95%); per checkpoint and arm (50% and 20%), median and quartiles of each method, median paired
  difference, and counts of points outside the box. No test at checkpoints other than 10000.
- Non-significance is not equivalence (item 13); no TOST. Pairing by seed is nominal.

Run once, only after 360/360 runs: python -m experiments.ieee_access_readiness_review.analisar_item9_20261207 --analisar
Without --analisar it only reports progress. Output: resultado_item9/analise_<UTC>.json (exclusive creation).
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
RUNS = HERE / 'campanha_item9_20261207'
OUT = HERE / 'resultado_item9'
REFS = json.loads((HERE / 'referencias_propostas_2x2_20261202.json').read_text(encoding='utf-8'))['instances']
ARMS = {'primary': 'proposed_primary_50_percent', 'sensitivity': 'proposed_sensitivity_20_percent'}
INSTANCES = ['a2-16', 'a3-24', 'a4-32', 'b2-16', 'b3-24', 'b4-32']
METHODS = ['factorial_2d_constraint', 'heuristic_sampling']
CANDIDATE, BASELINE = 'factorial_2d_constraint', 'heuristic_sampling'
SEEDS = list(range(40001, 40031))
B_MAX = 10000
CHECKPOINTS = [1000, 2000, 5000, 10000]
BOOTSTRAP_SEED, RESAMPLES, ALPHA = 41999, 10000, 0.05


def _nondominated(points):
    front = []
    for p in sorted(points):
        if any(q[0] <= p[0] and q[1] <= p[1] and q[2] <= p[2] for q in front):
            continue
        front = [q for q in front if not (p[0] <= q[0] and p[1] <= q[1] and p[2] <= q[2])] + [p]
    return front


def hv_prefix(points, b, bound):
    pts = {tuple(p[:3]) for p in points if p[3] < b}
    ref = bound['reference']
    inside = [p for p in pts if all(x < r for x, r in zip(p, ref))]
    front = _nondominated(inside)
    return {'hv': hypervolume_3d(front, bound['lower'], ref) if front else 0.0,
            'points': len(pts), 'outside': len(pts) - len(inside), 'front': len(front)}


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
                ok = (c['method'] == method and c['seed'] == seed and c['max_evaluations'] == B_MAX
                      and r['search']['status'] == 'evaluation_budget_reached' and r['evaluations'] == B_MAX
                      and hashlib.sha256(cp.read_bytes()).hexdigest() == r['curve_points_sha256'])
                if not ok:
                    problems.append([inst, method, seed, 'inconsistent or incomplete']); continue
                pts = json.loads(cp.read_text(encoding='utf-8'))['points']
                curve = {b: {arm: hv_prefix(pts, b, REFS[inst][key]) for arm, key in ARMS.items()} for b in CHECKPOINTS}
                rows.append({'instance': inst, 'method': method, 'seed': seed, 'curve': curve,
                             'wall_seconds': r['wall_seconds']})
    return rows, problems


def analyse(rows):
    tests = []
    for inst in INSTANCES:
        sub = [r for r in rows if r['instance'] == inst]
        if len(sub) != len(METHODS) * len(SEEDS):
            tests.append({'instance': inst, 'evaluable': False,
                          'test': {'p_value': 1.0, 'note': 'not evaluable; p=1 only for Holm'}})
            continue
        values = [{'instance': inst, 'method': r['method'], 'seed': r['seed'], 'status': 'ok',
                   'value': r['curve'][B_MAX]['primary']['hv']} for r in sub]
        t = analyze_pair(values, instance=inst, left=BASELINE, right=CANDIDATE, expected_seeds=SEEDS,
                         higher_is_better=True)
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
        for b in CHECKPOINTS:
            for arm in ARMS:
                cell = {}
                by = {m: {r['seed']: r['curve'][b][arm] for r in rows if r['instance'] == inst and r['method'] == m}
                      for m in METHODS}
                for m in METHODS:
                    if by[m]:
                        cell[m] = _quart([x['hv'] for x in by[m].values()])
                        cell[m]['outside_points_total'] = sum(x['outside'] for x in by[m].values())
                common = sorted(set(by[CANDIDATE]) & set(by[BASELINE]))
                if common:
                    cell['median_paired_difference_candidate_minus_baseline'] = statistics.median(
                        by[CANDIDATE][s]['hv'] - by[BASELINE][s]['hv'] for s in common)
                    cell['pairs'] = len(common)
                descriptive[inst][f'{b}|{arm}'] = cell
    return {'status': 'analysed', 'utc': datetime.now(timezone.utc).isoformat(),
            'family': {'size': 6, 'alpha': ALPHA, 'budget': B_MAX, 'arm': 'primary',
                       'adjustment': 'Holm within the 6 only',
                       'direction': 'positive difference favors factorial_2d_constraint'},
            'tests': tests, 'descriptive': descriptive,
            'runtime_seconds_total': sum(r['wall_seconds'] for r in rows),
            'notes': ['Pre-declared before data; one run.', 'Non-significance is not equivalence; no TOST.',
                      'Checkpoints other than 10000 are descriptive only.', 'Pairing by seed is nominal.',
                      'HV rule: points outside the box excluded and counted.']}


def main(argv=None):
    p = argparse.ArgumentParser()
    p.add_argument('--analisar', action='store_true')
    a = p.parse_args(argv)
    rows, problems = collect() if a.analisar else (None, None)
    if not a.analisar:
        done = sum(1 for i in INSTANCES for m in METHODS for s in SEEDS if (RUNS / i / m / str(s) / 'result.json').exists())
        print(json.dumps({'complete_runs': done, 'planned': len(INSTANCES) * len(METHODS) * len(SEEDS)}))
        return
    print(json.dumps({'complete_runs': len(rows), 'problems': problems[:10]}))
    if len(rows) != len(INSTANCES) * len(METHODS) * len(SEEDS) or problems:
        print('refused: campaign not complete or with problems'); return
    out = analyse(rows)
    OUT.mkdir(exist_ok=True)
    stamp = out['utc'].replace(':', '').replace('-', '')[:15]
    with (OUT / f'analise_{stamp}.json').open('x', encoding='utf-8') as f:
        json.dump(out, f, indent=1, ensure_ascii=False)
    for t in out['tests']:
        print(t['instance'], t.get('test', {}).get('p_value'), t['p_holm'], t['reject_at_alpha_holm'])


if __name__ == '__main__':
    main()
