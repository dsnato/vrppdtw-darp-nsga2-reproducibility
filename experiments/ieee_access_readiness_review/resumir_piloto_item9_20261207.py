"""Summary of the item-9 exploratory pilot (seed 49001, B_max 10000). Exploratory only: no test, no claim.

HV rule used here (proposed for item 9, differs from v4/item 10): same fixed boxes (referencias_propostas_2x2_20261202),
HV over the points inside the box; points beyond the reference in any coordinate contribute zero hypervolume by
definition, so they are excluded and COUNTED (v4 blocked the run instead; with 10-50x more evaluations, a single
far feasible point would otherwise make a whole run non-evaluable). Writes piloto_item9_20261207/resumo_piloto.json.
"""
import json
from pathlib import Path

from experiments.ieee_access_readiness_review.curvas_orcamento_item9_20261207 import nondominated
from experiments.ieee_access_readiness_review.neutral_hypervolume import hypervolume_3d

HERE = Path(__file__).resolve().parent
PILOT = HERE / 'piloto_item9_20261207' / 'exploratorio'
REFS = json.loads((HERE / 'referencias_propostas_2x2_20261202.json').read_text(encoding='utf-8'))['instances']
ARMS = {'primary': 'proposed_primary_50_percent', 'sensitivity': 'proposed_sensitivity_20_percent'}


def hv_prefix(points, b, bound):
    pts = {tuple(p[:3]) for p in points if p[3] < b}
    ref = bound['reference']
    inside = [p for p in pts if all(x < r for x, r in zip(p, ref))]
    front = nondominated(inside)
    return {'hv': hypervolume_3d(front, bound['lower'], ref) if front else 0.0,
            'points': len(pts), 'outside': len(pts) - len(inside), 'front': len(front)}


def main():
    out = {}
    for d in sorted(PILOT.glob('*/*/*')):
        inst, method, seed = d.parts[-3:]
        if not (d / 'result.json').exists():
            out[f'{inst}|{method}|{seed}'] = {'status': 'missing'}
            continue
        r = json.loads((d / 'result.json').read_text(encoding='utf-8'))
        pts = json.loads((d / 'curve_points.json').read_text(encoding='utf-8'))['points']
        curve = {}
        for b in r['config']['checkpoints']:
            curve[str(b)] = {arm: hv_prefix(pts, b, REFS[inst][key]) for arm, key in ARMS.items()}
        out[f'{inst}|{method}|{seed}'] = {'status': r['search']['status'], 'evaluations': r['evaluations'],
                                         'wall_seconds': r['wall_seconds'], 'seconds_per_evaluation': r['wall_seconds'] / r['evaluations'],
                                         'curve': curve}
    target = HERE / 'piloto_item9_20261207' / 'resumo_piloto.json'
    target.write_text(json.dumps(out, indent=1, ensure_ascii=False), encoding='utf-8')
    for k, v in out.items():
        if v['status'] == 'missing':
            print(k, 'missing'); continue
        line = ' '.join(f"{b}:{c['primary']['hv']:.4f}({c['primary']['outside']})" for b, c in v['curve'].items())
        print(f"{k:45s} {v['wall_seconds']:7.0f}s {line}")


if __name__ == '__main__':
    main()
