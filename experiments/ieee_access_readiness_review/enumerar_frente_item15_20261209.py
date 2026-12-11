"""Item 15: enumerates the exact (distance, passenger inconvenience) front of one instance by the lexicographic
epsilon-constraint method of fronteira_epsilon_item15_20261209 (9/12/2026, protocol PROTOCOLO_PROPOSTO_ITEM15_20261209.md).

Start at the minimum-distance point (no epsilon); each next point uses eps = I(previous) - DELTA. Stops when the model is
infeasible (the minimum inconvenience was passed), when a stage ends without an incumbent, or at MAX_POINTS. A point is
CERTIFIED when both stages end 'Optimal' (mip_rel_gap 0, mip_abs_gap 1e-6) and the routes pass the independent validator;
uncertified points are kept in the record but are not part of the reference front. The minimum-inconvenience endpoint is
also solved on its own and compared with the last certified point. Every point is appended to points.jsonl as it ends.
Warm starts come only from the frozen pool file. One directory per run; refuses to overwrite.

  python -m experiments.ieee_access_readiness_review.enumerar_frente_item15_20261209 --instance <path> --pool <json> \
      --output-dir <new dir> [--pin-cpu N]
"""
from __future__ import annotations

import argparse
import json
import platform
import sys
import time
from pathlib import Path

from experiments.ieee_access_readiness_review.fronteira_epsilon_item15_20261209 import (
    MIP_ABS_GAP, MIP_REL_GAP, _sha, highspy, lexicographic, read_cordeau_instance)
from experiments.ieee_access_readiness_review.kpd_tempo_item11_20261208 import pin_to_logical_cpu

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
DELTA = 0.01
TIME_LIMIT = 600.0
MAX_POINTS = 1000


def certified(rec):
    s1, s2 = rec.get('stage1', {}), rec.get('stage2', {})
    return bool(s1.get('status') == 'Optimal' and s2.get('status') == 'Optimal'
                and s2.get('independent_feasible') and 'audit_error' not in s2)


def execute(instance_path, pool_path, output_dir, pin_cpu=None):
    if pin_cpu is not None:
        pin_to_logical_cpu(pin_cpu)
    out = Path(output_dir)
    out.mkdir(parents=True, exist_ok=False)
    inst = read_cordeau_instance(instance_path)
    pool = json.loads(Path(pool_path).read_text(encoding='utf-8'))
    started = {'instance': str(instance_path), 'pool': str(pool_path), 'delta': DELTA, 'time_limit_per_stage': TIME_LIMIT,
               'mip_rel_gap': MIP_REL_GAP, 'mip_abs_gap': MIP_ABS_GAP, 'max_points': MAX_POINTS,
               'solver': 'HiGHS ' + highspy.Highs().version(), 'threads': 1, 'pinned_logical_cpu': pin_cpu,
               'python': sys.version, 'platform': platform.platform(),
               'hashes': {'instance': _sha(instance_path), 'pool': _sha(pool_path), 'runner': _sha(__file__),
                          'module': _sha(HERE / 'fronteira_epsilon_item15_20261209.py')}}
    with (out / 'started.json').open('x', encoding='utf-8') as f:
        f.write(json.dumps(started, indent=1))
    w0 = time.perf_counter()
    eps, k, stop, summary = None, 0, None, []
    with (out / 'points.jsonl').open('x', encoding='utf-8') as log:
        while True:
            rec = lexicographic(inst, eps, TIME_LIMIT, 'distance', pool)
            rec['index'] = k
            rec['certified'] = certified(rec)
            log.write(json.dumps(rec, allow_nan=False) + '\n')
            log.flush()
            s1 = rec['stage1']
            if s1['status'] == 'Infeasible':
                stop = 'infeasible_below_minimum_inconvenience'
                break
            if 'point' not in rec:
                stop = f'no_incumbent_stage1_status_{s1["status"]}'
                break
            pt = rec['point']
            summary.append({'index': k, 'eps': eps, 'distance': pt['distance'], 'inconvenience': pt['inconvenience'],
                            'certified': rec['certified'], 'wall': s1['wall_seconds'] + rec.get('stage2', {}).get('wall_seconds', 0)})
            eps = pt['inconvenience'] - DELTA
            k += 1
            if eps < 0:
                stop = 'inconvenience_zero_reached'
                break
            if k >= MAX_POINTS:
                stop = 'max_points'
                break
        min_i = lexicographic(inst, None, TIME_LIMIT, 'inconvenience', pool)
    cert = [s for s in summary if s['certified']]
    last = cert[-1] if cert else None
    mp = min_i.get('point')
    check = None
    if last and mp:
        check = {'last_certified': [last['distance'], last['inconvenience']], 'min_inconvenience_endpoint': [mp['distance'], mp['inconvenience']],
                 'endpoint_certified': certified(min_i),
                 'agree': abs(last['distance'] - mp['distance']) <= 1e-4 * max(1, mp['distance'])
                          and abs(last['inconvenience'] - mp['inconvenience']) <= 1e-4 * max(1, mp['inconvenience'])}
    result = {'status': 'complete', 'stop_reason': stop, 'points': summary, 'n_points': len(summary),
              'n_certified': len(cert), 'min_inconvenience_check': check, 'min_inconvenience_record': min_i,
              'wall_seconds': time.perf_counter() - w0,
              'certified_front': [[s['distance'], s['inconvenience']] for s in cert]}
    with (out / 'result.json').open('x', encoding='utf-8') as f:
        f.write(json.dumps(result, indent=1, allow_nan=False))
    return result


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument('--instance', required=True)
    ap.add_argument('--pool', required=True)
    ap.add_argument('--output-dir', required=True)
    ap.add_argument('--pin-cpu', type=int)
    a = ap.parse_args(argv)
    r = execute(a.instance, a.pool, a.output_dir, a.pin_cpu)
    print(json.dumps({k: r[k] for k in ('stop_reason', 'n_points', 'n_certified', 'min_inconvenience_check', 'wall_seconds')}))


if __name__ == '__main__':
    main()
