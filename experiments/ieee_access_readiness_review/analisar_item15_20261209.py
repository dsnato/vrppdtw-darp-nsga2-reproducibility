"""Item 15: pre-declared DESCRIPTIVE analysis (no statistical test) of the 2D NSGA-II against the exact certified front.

For each instance (v9_ufrpe, a2-16, b2-16) and each of the 30 runs, two readings of the run:
  (a) as evaluated: nondominated set of (distance, decoder inconvenience) over all feasible evaluated candidates;
  (b) rescheduled:  nondominated set of (distance, minimum inconvenience for the same routes) over the distinct
      feasible route sets of the run (fixed-route model).
Metrics against the certified exact front R (normalized by R's ideal and nadir, both objectives minimized):
  IGD+(A, R) = mean over r in R of min over a in A of sqrt(sum_i max(a_i - r_i, 0)^2)   (Ishibuchi et al., 2015);
  coverage   = fraction of r in R weakly dominated by some a in A within a relative tolerance of 1e-6 per objective;
  distance gap = (best feasible distance of the run - minimum exact distance), absolute and in percent.
Reported: median and quartiles over seeds, plus the same metrics for the union of the 30 runs. Also the share of a2-16
and b2-16 runs whose item-16-format curve matches the item-16 run of the same seed (identity check).

  python -m experiments.ieee_access_readiness_review.analisar_item15_20261209            (progress only)
  python -m experiments.ieee_access_readiness_review.analisar_item15_20261209 --analisar (once; exclusive output)
"""
from __future__ import annotations

import argparse
import json
import math
import statistics
from datetime import datetime, timezone
from pathlib import Path

HERE = Path(__file__).resolve().parent
RUNS = HERE / 'campanha_item15_20261209'
OUT = HERE / 'resultado_item15'
ITEM16 = HERE / 'campanha_item16_20261208'
INSTANCES = ['v9_ufrpe', 'a2-16', 'b2-16']
SEEDS = list(range(42001, 42031))
TOL = 1e-6


def nondominated(points):
    pts = sorted(set(points))
    front, best_i = [], math.inf
    for d, i in pts:  # sorted by distance then inconvenience
        if i < best_i:
            front.append((d, i))
            best_i = i
    return front


def normalizer(ref):
    ds, is_ = [p[0] for p in ref], [p[1] for p in ref]
    lo, hi = (min(ds), min(is_)), (max(ds), max(is_))
    span = tuple(max(h - l, 1e-12) for l, h in zip(lo, hi))
    return lambda p: tuple((p[k] - lo[k]) / span[k] for k in range(2))


def igd_plus(approx, ref, norm):
    a = [norm(p) for p in approx]
    total = 0.0
    for r in (norm(p) for p in ref):
        total += min(math.sqrt(sum(max(x[k] - r[k], 0.0) ** 2 for k in range(2))) for x in a)
    return total / len(ref)


def coverage(approx, ref):
    def covers(a, r):
        return all(a[k] <= r[k] + TOL * max(1.0, abs(r[k])) for k in range(2))
    return sum(1 for r in ref if any(covers(a, r) for a in approx)) / len(ref)


def quart(v):
    v = sorted(v)
    q = statistics.quantiles(v, n=4, method='inclusive') if len(v) > 1 else [v[0]] * 3
    return {'n': len(v), 'median': statistics.median(v), 'q1': q[0], 'q3': q[2], 'min': v[0], 'max': v[-1]}


def load_front(inst):
    r = json.loads((RUNS / 'frente' / inst / 'result.json').read_text(encoding='utf-8'))
    return r


def load_run(inst, seed):
    d = RUNS / 'nsga2' / inst / str(seed)
    res = json.loads((d / 'result.json').read_text(encoding='utf-8'))
    cand = json.loads((d / 'candidates.json').read_text(encoding='utf-8'))
    return res, cand


def progress():
    fronts = sum(1 for i in INSTANCES if (RUNS / 'frente' / i / 'result.json').exists())
    runs = sum(1 for i in INSTANCES for s in SEEDS if (RUNS / 'nsga2' / i / str(s) / 'result.json').exists())
    return {'fronts_complete': fronts, 'fronts_planned': len(INSTANCES), 'runs_complete': runs,
            'runs_planned': len(INSTANCES) * len(SEEDS)}


def analyse():
    out = {'status': 'analysed', 'utc': datetime.now(timezone.utc).isoformat(), 'instances': {},
           'definitions': {'igd_plus': 'Ishibuchi et al. 2015, normalized by the certified front ideal/nadir',
                           'coverage_tolerance_relative': TOL, 'readings': ['a: decoder', 'b: rescheduled']},
           'notes': ['Descriptive; no statistical test.', 'Exact means optimal for this MIP and solver tolerances.',
                     'The decoder builds adjacent pickup-delivery blocks; part of the exact front may be unreachable.',
                     'Reading (a) mixes route quality and heuristic scheduling; reading (b) isolates routes.',
                     'v9 matrix provenance not established.']}
    for inst in INSTANCES:
        fr = load_front(inst)
        ref = [tuple(p) for p in fr['certified_front']]
        if not ref:
            out['instances'][inst] = {'front': 'no certified point'}
            continue
        norm = normalizer(ref)
        dmin = min(p[0] for p in ref)
        per = {'a': {'igd_plus': [], 'coverage': [], 'points': []}, 'b': {'igd_plus': [], 'coverage': [], 'points': []}}
        gaps, gaps_pct, union = [], [], {'a': [], 'b': []}
        identity, problems, search_wall, resched_wall = [], 0, [], []
        for seed in SEEDS:
            res, cand = load_run(inst, seed)
            pa = nondominated([(c['distance'], c['decoder_inconvenience']) for c in cand['feasible_candidates']])
            pb = nondominated([(d['rescheduled_distance'], d['rescheduled_inconvenience'])
                               for d in cand['distinct_route_sets'] if d['rescheduled_inconvenience'] is not None])
            for key, front in (('a', pa), ('b', pb)):
                per[key]['igd_plus'].append(igd_plus(front, ref, norm))
                per[key]['coverage'].append(coverage(front, ref))
                per[key]['points'].append(len(front))
                union[key].extend(front)
            best = min(c['distance'] for c in cand['feasible_candidates'])
            gaps.append(best - dmin)
            gaps_pct.append(100 * (best - dmin) / dmin)
            problems += len(res['reschedule_problems'])
            search_wall.append(res['search_wall_seconds'])
            resched_wall.append(res['reschedule_wall_seconds'])
            i16 = ITEM16 / inst / 'factorial_2d_constraint' / str(seed) / 'result.json'
            if i16.exists():
                identity.append(json.loads(i16.read_text(encoding='utf-8'))['curve_points_sha256']
                                == res['item16_format_curve_points_sha256'])
        cell = {'front': {'n_points': fr['n_points'], 'n_certified': fr['n_certified'], 'stop_reason': fr['stop_reason'],
                          'min_inconvenience_check': fr['min_inconvenience_check'], 'wall_seconds': fr['wall_seconds'],
                          'ideal': [min(p[0] for p in ref), min(p[1] for p in ref)],
                          'nadir': [max(p[0] for p in ref), max(p[1] for p in ref)], 'certified_front': ref},
                'distance_gap': quart(gaps), 'distance_gap_percent': quart(gaps_pct),
                'reschedule_problems_total': problems, 'search_wall_seconds': quart(search_wall),
                'reschedule_wall_seconds': quart(resched_wall),
                'item16_identity': {'checked': len(identity), 'matching': sum(identity)}}
        for key in ('a', 'b'):
            u = nondominated(union[key])
            cell[f'reading_{key}'] = {'igd_plus': quart(per[key]['igd_plus']), 'coverage': quart(per[key]['coverage']),
                                      'nondominated_points': quart(per[key]['points']),
                                      'union_igd_plus': igd_plus(u, ref, norm), 'union_coverage': coverage(u, ref),
                                      'union_front': u}
        out['instances'][inst] = cell
    return out


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument('--analisar', action='store_true')
    a = ap.parse_args(argv)
    prog = progress()
    print(json.dumps(prog))
    if not a.analisar:
        return
    if prog['fronts_complete'] != prog['fronts_planned'] or prog['runs_complete'] != prog['runs_planned']:
        print('refused: campaign not complete')
        return
    out = analyse()
    OUT.mkdir(exist_ok=True)
    stamp = out['utc'].replace(':', '').replace('-', '')[:15]
    with (OUT / f'analise_{stamp}.json').open('x', encoding='utf-8') as f:
        json.dump(out, f, indent=1, ensure_ascii=False)
    for inst, c in out['instances'].items():
        if 'reading_a' in c:
            print(inst, c['front']['n_certified'], round(c['reading_a']['igd_plus']['median'], 4),
                  round(c['reading_b']['igd_plus']['median'], 4), round(c['reading_b']['union_coverage'], 3))


if __name__ == '__main__':
    main()
