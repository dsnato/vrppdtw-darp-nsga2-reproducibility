"""PRE-DECLARED analysis of the item-17 campaign (DRAFT, 9/12/2026; becomes binding only when frozen with
PROTOCOLO_CONGELADO_ITEM17_<date>.json, whose grid it reads).

Comparison: ALNS inspired by Ropke & Pisinger (left, alns_item17_20261209) vs the article's 2D NSGA-II (right,
factorial_2d_constraint, item-16 campaign data, same seeds). Metric: best feasible distance within 1000 evaluations
(lower is better; positive differences favor the NSGA-II, as in items 9/10/16).
  ALNS:    result.json best_feasible_distance; its routes and time profiles are re-checked by
           src.independent_route_validator (tolerance 1e-6) and the distance recomputed from the instance matrix.
  NSGA-II: min distance over curve_points.json points with first_candidate_index < 1000; the bytes of every file used
           must match resultado_item16/sha256_campanha_item16.txt.
Exact two-sided paired Wilcoxon (paired_analysis_guard.analyze_pair, higher_is_better=False), Holm over the 6
instances, alpha 0.05. Instance with any missing run, any run without a feasible solution, or any failed check enters
Holm with p = 1 (family size kept) and is reported descriptively. Descriptive only: paired percentile bootstrap of the
median difference (10,000, seed 49999), wins/ties/losses (tie |d| <= 1e-9), percent gap to the BKS of the article's
Table tab:cordeau-bks (constant BKS below; the official inventory column is NOT the BKS), CPU and wall time.
Sensitivity arm (pre-declared, descriptive only, never tested): ALNS with the paper's per-iteration cooling
(grid sensitivity_cooling_modes, dirs alns_<mode>); median/quartiles of its best feasible distance, its paired median
difference to the primary ALNS and to the NSGA-II, and runs without a feasible solution. Distance-only comparison favors the single-objective ALNS by construction.

  python -m experiments.ieee_access_readiness_review.analisar_item17_20261209 --protocol <file>            (progress)
  python -m experiments.ieee_access_readiness_review.analisar_item17_20261209 --protocol <file> --analisar (once)
"""
from __future__ import annotations

import argparse
import hashlib
import json
import statistics
from datetime import datetime, timezone
from pathlib import Path

from experiments.ieee_access_readiness_review.paired_analysis_guard import (
    adjust_family, analyze_pair, percentile_interval_paired_median)

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
RUNS = HERE / 'campanha_item17_20261209'
NSGA = HERE / 'campanha_item16_20261208'
HASHES = HERE / 'resultado_item16/sha256_campanha_item16.txt'
OUT = HERE / 'resultado_item17'
LEFT, RIGHT = 'alns', 'factorial_2d_constraint'
ALPHA, RESAMPLES, BOOTSTRAP_SEED, BUDGET, TIE = 0.05, 10000, 49999, 1000, 1e-9
# BKS as reported in the article (Table tab:cordeau-bks); descriptive gap only.
BKS = {'a2-16': 294.25, 'a3-24': 344.83, 'a4-32': 485.50, 'b2-16': 309.41, 'b3-24': 394.51, 'b4-32': 494.82}


def nsga_best(inst, seed, known):
    f = NSGA / inst / RIGHT / str(seed) / 'curve_points.json'
    rel = str(f.relative_to(HERE)).replace('\\', '/')
    if known.get(rel) != hashlib.sha256(f.read_bytes()).hexdigest():
        return None, 'hash mismatch with item-16 list'
    pts = [p for p in json.loads(f.read_text(encoding='utf-8'))['points'] if p[3] < BUDGET]
    return (min(p[0] for p in pts), None) if pts else (None, 'no feasible point')


def alns_check(r, instance):
    from src.independent_route_validator import validate_routes_independently
    bf = r.get('best_feasible')
    if not bf or r.get('best_feasible_distance') is None:
        return 'no feasible solution'
    if bf['unassigned_requests']:
        return 'unassigned requests'
    tol = 1e-6
    v = validate_routes_independently(instance, bf['routes'], bf['time_profiles'], tolerance=tol)
    ok = (v.time_window_violation <= tol and v.precedence_violations == 0 and v.ride_time_violation <= tol
          and v.route_duration_violation <= tol and v.capacity_violations == 0 and v.fleet_violations == 0
          and v.schedule_consistency_violation <= tol and v.duplicate_pickups == 0 and v.duplicate_deliveries == 0
          and v.cross_route_pairs == 0 and v.unserved_requests == 0)
    if not ok:
        return 'independent validator rejected'
    dist = sum(float(instance.distance_matrix[a][b]) for route in bf['routes'] for a, b in zip(route, route[1:]))
    if abs(dist - r['best_feasible_distance']) > 1e-6 * max(1.0, dist):
        return f'distance mismatch {dist} vs {r["best_feasible_distance"]}'
    return None


def _quart(v):
    v = sorted(v)
    q = statistics.quantiles(v, n=4, method='inclusive') if len(v) > 1 else [v[0]] * 3
    return {'n': len(v), 'median': statistics.median(v), 'q1': q[0], 'q3': q[2], 'min': v[0], 'max': v[-1]}


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument('--protocol', required=True)
    ap.add_argument('--analisar', action='store_true')
    a = ap.parse_args(argv)
    grid = json.loads((HERE / a.protocol).read_text(encoding='utf-8'))['grid']
    insts, seeds = grid['instances'], grid['seeds']
    done = sum((RUNS / i / LEFT / str(s) / 'result.json').exists() for i in insts for s in seeds)
    print(json.dumps({'complete_runs': done, 'planned': len(insts) * len(seeds)}))
    if not a.analisar:
        return
    if done != len(insts) * len(seeds):
        print('refused: campaign not complete')
        return
    from src.instance_readers.cordeau_reader import read_cordeau_instance
    known = {ln.split(' *', 1)[1].strip(): ln.split(' *', 1)[0] for ln in HASHES.read_text(encoding='utf-8').splitlines()
             if ' *' in ln}
    tests, desc, problems, sens = [], {}, [], {}
    for inst in insts:
        instance = read_cordeau_instance(str(ROOT / 'benchmarks/cordeau_darp/official' / inst))
        rows, bad, cells = [], [], {'alns_cpu': [], 'alns_wall': [], 'alns': [], 'nsga2': []}
        for s in seeds:
            r = json.loads((RUNS / inst / LEFT / str(s) / 'result.json').read_text(encoding='utf-8'))
            err = alns_check(r, instance)
            nb, nerr = nsga_best(inst, s, known)
            if err or nerr:
                bad.append([s, err, nerr])
                continue
            rows += [{'instance': inst, 'method': LEFT, 'seed': s, 'status': 'ok', 'value': r['best_feasible_distance']},
                     {'instance': inst, 'method': RIGHT, 'seed': s, 'status': 'ok', 'value': nb}]
            cells['alns'].append(r['best_feasible_distance'])
            cells['nsga2'].append(nb)
            cells['alns_cpu'].append(r['cpu_seconds'])
            cells['alns_wall'].append(r['wall_seconds'])
        problems += [[inst] + b for b in bad]
        if bad:
            tests.append({'instance': inst, 'evaluable': False, 'test': {'p_value': 1.0}, 'problems': bad})
        else:
            t = analyze_pair(rows, instance=inst, left=LEFT, right=RIGHT, expected_seeds=seeds, higher_is_better=False)
            d = t['differences_right_favorable_positive']
            t.update(evaluable=True, wins_nsga2=sum(x > TIE for x in d), wins_alns=sum(x < -TIE for x in d),
                     ties=sum(abs(x) <= TIE for x in d),
                     bootstrap_descriptive=percentile_interval_paired_median(d, bootstrap_seed=BOOTSTRAP_SEED,
                                                                             resamples=RESAMPLES))
            tests.append(t)
        desc[inst] = {k: _quart(v) for k, v in cells.items() if v}
        if inst in BKS:
            for k in ('alns', 'nsga2'):
                if cells[k]:
                    desc[inst][f'{k}_gap_to_bks_percent'] = _quart([100 * (x - BKS[inst]) / BKS[inst] for x in cells[k]])
        for mode in grid.get('sensitivity_cooling_modes', []):
            vals, infeasible = {}, 0
            for s in seeds:
                f = RUNS / inst / f'alns_{mode}' / str(s) / 'result.json'
                r = json.loads(f.read_text(encoding='utf-8')) if f.exists() else None
                if r is None or alns_check(r, instance):
                    infeasible += 1
                else:
                    vals[s] = r['best_feasible_distance']
            prim = {row['seed']: row['value'] for row in rows if row['method'] == LEFT}
            nsg = {row['seed']: row['value'] for row in rows if row['method'] == RIGHT}
            common = [s for s in vals if s in prim]
            sens.setdefault(inst, {})[mode] = {
                'runs_missing_or_without_valid_feasible': infeasible,
                'best_feasible_distance': _quart(list(vals.values())) if vals else None,
                'median_paired_diff_vs_primary_alns': statistics.median(vals[s] - prim[s] for s in common) if common else None,
                'median_paired_diff_vs_nsga2': (statistics.median([vals[s] - nsg[s] for s in common if s in nsg])
                                                if any(s in nsg for s in common) else None)}
    for t, p in zip(tests, adjust_family(tests)):
        t['p_holm'] = p
        t['reject_at_alpha_holm'] = bool(t['evaluable'] and p <= ALPHA)
    out = {'status': 'analysed', 'utc': datetime.now(timezone.utc).isoformat(), 'tests': tests, 'descriptive': desc,
           'sensitivity_descriptive': sens, 'problems': problems,
           'notes': ['Pre-declared; one run.', 'Lower distance is better; positive differences favor the NSGA-II.',
                     'Distance-only comparison favors the single-objective ALNS by construction.',
                     'ALNS inspired by Ropke & Pisinger (2006), not the original code.',
                     'Non-significance is not equivalence.', 'Pairing by seed is nominal.']}
    OUT.mkdir(exist_ok=True)
    stamp = out['utc'].replace(':', '').replace('-', '')[:15]
    with (OUT / f'analise_{stamp}.json').open('x', encoding='utf-8') as f:
        json.dump(out, f, indent=1, ensure_ascii=False)
    for t in tests:
        print(t['instance'], t['test'].get('p_value'), t['p_holm'], t['reject_at_alpha_holm'])


if __name__ == '__main__':
    main()
