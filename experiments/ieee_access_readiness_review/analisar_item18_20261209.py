"""PRE-DECLARED analysis of the item-18 campaign (9/12/2026). Reads the grid from PROTOCOLO_CONGELADO_ITEM18_20261209.json
and the boxes from referencias_item18_20261209.json (fixed from the pilot before the campaign).

Comparison of item 10, on new instances: heuristic_sampling (left) vs factorial_2d_constraint (right, the article's
2D NSGA-II); primary HV (50% box) of the distinct feasible (distance, total time, waiting) points evaluated within 1000
evaluations; points outside the box are excluded and counted (rule of items 11 and 16; item 10 blocked instead).
Positive differences favor the NSGA-II. Exact two-sided paired Wilcoxon via paired_analysis_guard.analyze_pair.
Families, each with Holm only within itself (alpha 0.05):
  F1 = the 6 new official instances;  F2 = the tight-window variants listed in the protocol.
Evaluability: an instance (or variant) with any of its 60 runs missing or inconsistent enters Holm with p = 1.
A run with no feasible point inside the box has HV 0 (a valid value, counted). Reserve box (author, 10/12): an
instance without a pilot box gets one from the per-axis maxima of all its campaign points, both methods pooled
(method-blind), same margins; if no run of either method has a feasible point, every HV is 0. Descriptive only: paired percentile
bootstrap of the median difference (10,000 resamples, seed 48999), quartiles, sensitivity arm, outside counts,
feasible candidates, best distance, wall time. No TOST; non-significance is not equivalence. Pairing by seed is nominal.

  python -m experiments.ieee_access_readiness_review.analisar_item18_20261209            (progress)
  python -m experiments.ieee_access_readiness_review.analisar_item18_20261209 --analisar (once; exclusive output)
"""
from __future__ import annotations

import argparse
import json
import statistics
from datetime import datetime, timezone
from pathlib import Path

from experiments.ieee_access_readiness_review.fixar_caixas_item18_20261209 import run_points
from experiments.ieee_access_readiness_review.neutral_hypervolume import hypervolume_3d
from experiments.ieee_access_readiness_review.paired_analysis_guard import (
    adjust_family, analyze_pair, percentile_interval_paired_median)

HERE = Path(__file__).resolve().parent
PROTOCOL = HERE / 'PROTOCOLO_CONGELADO_ITEM18_20261209.json'
RUNS = HERE / 'campanha_item18_20261209'
OUT = HERE / 'resultado_item18'
LEFT, RIGHT = 'heuristic_sampling', 'factorial_2d_constraint'
METHODS = (LEFT, RIGHT)
ALPHA, RESAMPLES, BOOTSTRAP_SEED = 0.05, 10000, 48999
ARMS = {'primary': 'proposed_primary_50_percent', 'sensitivity': 'proposed_sensitivity_20_percent'}


def _nondominated(points):
    pts = sorted(points)
    return [p for p in pts if not any(all(q[k] <= p[k] for k in range(3)) and q != p for q in pts)]


def hv(points, bound):
    ref = bound['reference']
    inside = [p for p in points if all(x < r for x, r in zip(p, ref))]
    front = _nondominated(inside)
    return {'hv': hypervolume_3d(front, bound['lower'], ref) if front else 0.0, 'points': len(points),
            'outside': len(points) - len(inside), 'best_distance': min((p[0] for p in points), default=None)}


def _quart(v):
    v = sorted(v)
    q = statistics.quantiles(v, n=4, method='inclusive')
    return {'n': len(v), 'median': statistics.median(v), 'q1': q[0], 'q3': q[2], 'min': v[0], 'max': v[-1]}


def fallback_box(points):
    """Reserve rule (author, 10/12/2026): instance without a pilot box -> box from the per-axis maxima of the distinct
    feasible points of ALL campaign runs of the instance, both methods pooled (method-blind), same margins."""
    if not points:
        return None
    mx = [max(p[k] for p in points) for k in range(3)]
    return {ARMS['primary']: {'lower': [0, 0, 0], 'reference': [1.5 * m for m in mx]},
            ARMS['sensitivity']: {'lower': [0, 0, 0], 'reference': [1.2 * m for m in mx]},
            'calibration_maxima': mx, 'source': 'campaign_pooled_both_methods'}


def collect(grid, refs):
    raw, problems, boxes = [], [], {}
    for inst in grid['f1_instances'] + grid['f2_variants']:
        for method in METHODS:
            for seed in grid['seeds']:
                d = RUNS / inst / method / str(seed)
                if not (d / 'result.json').exists():
                    problems.append([inst, method, seed, 'missing'])
                    continue
                r = json.loads((d / 'result.json').read_text(encoding='utf-8'))
                ev = r.get('evaluations') if method == RIGHT else r['metrics']['evaluations']
                if ev != grid['max_evaluations']:
                    problems.append([inst, method, seed, f'evaluations {ev}'])
                    continue
                feas = r['feasible_candidates'] if method == RIGHT else r['feasible_recorded_candidates']
                raw.append({'instance': inst, 'method': method, 'seed': seed, 'feasible_candidates': feas,
                            'wall_seconds': r['wall_seconds'], 'points': run_points(d)})
    for inst in grid['f1_instances'] + grid['f2_variants']:
        if ARMS['primary'] in refs.get(inst, {}):
            boxes[inst] = {**refs[inst], 'source': 'pilot'}
        else:
            boxes[inst] = fallback_box(set().union(*[r['points'] for r in raw if r['instance'] == inst]))
    rows = []
    for r in raw:
        box = boxes[r['instance']]
        empty = {'hv': 0.0, 'points': 0, 'outside': 0, 'best_distance': None}
        rows.append({k: v for k, v in r.items() if k != 'points'} | {
            'hv': {arm: (hv(r['points'], box[key]) if box else empty) for arm, key in ARMS.items()}})
    return rows, problems, boxes


def family(names, rows, seeds):
    tests = []
    for inst in names:
        sub = [r for r in rows if r['instance'] == inst]
        if len(sub) != 2 * len(seeds):
            tests.append({'instance': inst, 'evaluable': False, 'test': {'p_value': 1.0}})
            continue
        values = [{'instance': inst, 'method': r['method'], 'seed': r['seed'], 'status': 'ok',
                   'value': r['hv']['primary']['hv']} for r in sub]
        t = analyze_pair(values, instance=inst, left=LEFT, right=RIGHT, expected_seeds=seeds, higher_is_better=True)
        t['evaluable'] = True
        t['bootstrap_descriptive'] = percentile_interval_paired_median(
            t['differences_right_favorable_positive'], bootstrap_seed=BOOTSTRAP_SEED, resamples=RESAMPLES)
        tests.append(t)
    for t, p in zip(tests, adjust_family(tests)):
        t['p_holm'] = p
        t['reject_at_alpha_holm'] = bool(t['evaluable'] and p <= ALPHA)
    return tests


def describe(rows, names):
    out = {}
    for inst in names:
        out[inst] = {}
        for m in METHODS:
            sub = [r for r in rows if r['instance'] == inst and r['method'] == m]
            if not sub:
                continue
            cell = {'feasible_candidates': _quart([r['feasible_candidates'] for r in sub]),
                    'wall_seconds': _quart([r['wall_seconds'] for r in sub])}
            for arm in ARMS:
                cell[f'{arm}|hv'] = _quart([r['hv'][arm]['hv'] for r in sub])
                cell[f'{arm}|outside_total'] = sum(r['hv'][arm]['outside'] for r in sub)
            bd = [r['hv']['primary']['best_distance'] for r in sub if r['hv']['primary']['best_distance'] is not None]
            cell['runs_without_feasible_point'] = sum(1 for r in sub if r['hv']['primary']['best_distance'] is None)
            if bd:
                cell['best_distance'] = _quart(bd)
            out[inst][m] = cell
    return out


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument('--analisar', action='store_true')
    a = ap.parse_args(argv)
    proto = json.loads(PROTOCOL.read_text(encoding='utf-8'))
    grid = proto['grid']
    refs = json.loads((HERE / 'referencias_item18_20261209.json').read_text(encoding='utf-8'))['instances']
    names = grid['f1_instances'] + grid['f2_variants']
    done = sum(1 for i in names for m in METHODS for s in grid['seeds'] if (RUNS / i / m / str(s) / 'result.json').exists())
    print(json.dumps({'complete_runs': done, 'planned': len(names) * 2 * len(grid['seeds'])}))
    if not a.analisar:
        return
    rows, problems, boxes = collect(grid, refs)
    if problems:
        print('refused: campaign not complete or with problems', problems[:10])
        return
    out = {'status': 'analysed', 'utc': datetime.now(timezone.utc).isoformat(),
           'f1': family(grid['f1_instances'], rows, grid['seeds']),
           'f2': family(grid['f2_variants'], rows, grid['seeds']),
           'descriptive': describe(rows, names), 'boxes_used': boxes,
           'notes': ['Pre-declared before data; one run.', 'Non-significance is not equivalence; no TOST.',
                     'Pairing by seed is nominal.', 'HV rule: points outside the box excluded and counted.',
                     'Tight-window variants are synthetic instances derived from Cordeau; not benchmarks.']}
    OUT.mkdir(exist_ok=True)
    stamp = out['utc'].replace(':', '').replace('-', '')[:15]
    with (OUT / f'analise_{stamp}.json').open('x', encoding='utf-8') as f:
        json.dump(out, f, indent=1, ensure_ascii=False)
    for fam in ('f1', 'f2'):
        for t in out[fam]:
            print(fam, t['instance'], t.get('test', {}).get('p_value'), t['p_holm'], t['reject_at_alpha_holm'])


if __name__ == '__main__':
    main()
