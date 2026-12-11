"""Checks the anytime-truncation equivalence used by curvas_orcamento_item9_20261207.py (7/12/2026).

For each verification run (B_max = 2000, a seed already run at 1000 evaluations), the distinct feasible 3D points
of the first 1000 recorded candidates must equal, as a set, the points of the earlier 1000-evaluation run:
- factorial_2d_constraint against the v4 sidecar (campanha_confirmatoria_proposta_20261202);
- heuristic_sampling against the item-10 sidecar (campanha_item10_20261207).
Writes nothing; prints the comparison.

  python -m experiments.ieee_access_readiness_review.verificar_equivalencia_item9_20261207 <instance> <seed>
"""
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
VER = HERE / 'piloto_item9_20261207' / 'verificacao'


def _set_from_sidecar(path):
    return {tuple(p['objectives']) for p in json.loads(Path(path).read_text(encoding='utf-8'))['points']}


def _prefix(path, b):
    d = json.loads(Path(path).read_text(encoding='utf-8'))
    return {tuple(p[:3]) for p in d['points'] if p[3] < b}


def main(inst, seed):
    earlier = {
        'factorial_2d_constraint': HERE / 'campanha_confirmatoria_proposta_20261202' / inst / str(seed) / 'factorial_2d_constraint'
        / inst / 'factorial_2d_constraint' / f'seed_{seed}_neutral_evaluated.json',
        'heuristic_sampling': HERE / 'campanha_item10_20261207' / inst / str(seed) / 'neutral_evaluated.json',
    }
    out = {}
    for method, old in earlier.items():
        new = VER / inst / method / str(seed) / 'curve_points.json'
        a, b = _set_from_sidecar(old), _prefix(new, 1000)
        out[method] = {'earlier_points': len(a), 'prefix_points': len(b), 'identical': a == b,
                       'only_earlier': len(a - b), 'only_prefix': len(b - a)}
    print(json.dumps(out, indent=1))
    return out


if __name__ == '__main__':
    main(sys.argv[1], int(sys.argv[2]))
