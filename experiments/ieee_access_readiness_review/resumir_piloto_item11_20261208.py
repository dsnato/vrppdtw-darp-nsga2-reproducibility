"""Summary of the item-11 exploratory pilot (seed 49101, 180 CPU s). Exploratory only: no test, no claim.
HV rule as declared for item 9: fixed boxes (referencias_propostas_2x2_20261202), points outside excluded and counted;
only candidates recorded within the CPU cut are used.
Usage: python -m ...resumir_piloto_item11_20261208 [subdir]  (default: unpinned runs directly under the pilot dir;
'fixado_p_120s' for the pinned runs). Writes resumo_piloto[_<subdir>].json in the pilot dir."""
import json
import sys
from pathlib import Path

from experiments.ieee_access_readiness_review.kpd_tempo_item11_20261208 import nondominated
from experiments.ieee_access_readiness_review.neutral_hypervolume import hypervolume_3d

HERE = Path(__file__).resolve().parent
PILOT = HERE / 'piloto_item11_20261208'
REFS = json.loads((HERE / 'referencias_propostas_2x2_20261202.json').read_text(encoding='utf-8'))['instances']


def hv_cut(points, t_cut, bound):
    pts = {tuple(p[:3]) for p in points if p[4] <= t_cut}
    ref = bound['reference']
    inside = [p for p in pts if all(x < r for x, r in zip(p, ref))]
    front = nondominated(inside)
    return {'hv': hypervolume_3d(front, bound['lower'], ref) if front else 0.0, 'points': len(pts),
            'outside': len(pts) - len(inside), 'best_distance': min((p[0] for p in pts), default=None)}


def main(sub=None):
    out = {}
    base = PILOT / sub if sub else PILOT
    for d in sorted(base.glob('*/*/*')):
        if d.parts[-3] not in REFS:
            continue
        if not (d / 'result.json').exists():
            continue
        inst, method, seed = d.parts[-3:]
        r = json.loads((d / 'result.json').read_text(encoding='utf-8'))
        pts = json.loads((d / 'curve_points.json').read_text(encoding='utf-8'))['points']
        cap = r['config']['cpu_seconds']
        curve = {str(f): hv_cut(pts, f * cap, REFS[inst]['proposed_primary_50_percent']) for f in r['config']['checkpoint_fractions']}
        out[f'{inst}|{method}|{seed}'] = {'recorded_within_cap': r['recorded_candidates_within_cap'],
                                         'evaluations_total': r['evaluations_total'], 'wall_seconds': r['wall_seconds'],
                                         'curve': curve}
    (PILOT / (f'resumo_piloto_{sub}.json' if sub else 'resumo_piloto.json')).write_text(json.dumps(out, indent=1), encoding='utf-8')
    for k, v in out.items():
        c = v['curve']
        print(f"{k:28s} rec {v['recorded_within_cap']:5d} wall {v['wall_seconds']:5.0f} " +
              ' '.join(f"{f}:{c[f]['hv']:.4f}/{c[f]['best_distance']:.1f}({c[f]['outside']})" for f in c))


if __name__ == '__main__':
    main(sys.argv[1] if len(sys.argv) > 1 else None)
