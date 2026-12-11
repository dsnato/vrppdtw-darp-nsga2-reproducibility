"""Item 16 pilot summary (exploratory, one seed, no test). Writes piloto_item16_20261208/resumo_piloto.json.

    python -m experiments.ieee_access_readiness_review.resumir_piloto_item16_20261208
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from experiments.ieee_access_readiness_review.analisar_item9_20261207 import ARMS, REFS, hv_prefix  # noqa: E402

HERE = Path(__file__).resolve().parent
PILOT = HERE / 'piloto_item16_20261208'
INSTANCES = ['a2-16', 'a3-24', 'a4-32', 'b2-16', 'b3-24', 'b4-32']
METHODS = ['factorial_2d_constraint', 'factorial_3d_constraint', 'nsga3_3d_constraint']


def main():
    rows = []
    for inst in INSTANCES:
        for m in METHODS:
            for run in sorted((PILOT / inst / m).iterdir()):
                res = json.loads((run / 'result.json').read_text(encoding='utf-8'))
                pts = json.loads((run / 'curve_points.json').read_text(encoding='utf-8'))['points']
                b = res['config']['max_evaluations']
                row = {'instance': inst, 'method': m, 'seed': int(run.name), 'evaluations': res['evaluations'],
                       'feasible_candidates': res['feasible_candidates'], 'wall_seconds': round(res['wall_seconds'], 1),
                       'niching_calls': res['niching_calls']}
                for arm, key in ARMS.items():
                    hv = hv_prefix(pts, b, REFS[inst][key])
                    row[f'hv_{arm}'] = hv
                rows.append(row)
                print(inst, m, row['seed'], row['wall_seconds'], json.dumps({k: v for k, v in row.items() if k.startswith('hv_')}))
    out = PILOT / 'resumo_piloto.json'
    out.write_text(json.dumps({'note': 'Exploratory pilot, one seed; no inference.', 'rows': rows}, indent=1), encoding='utf-8')


if __name__ == '__main__':
    main()
