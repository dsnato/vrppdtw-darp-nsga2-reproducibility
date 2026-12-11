"""Item 18: fixes the hypervolume reference boxes of the new instances and tight-window variants from the PILOT, with
the rule of referencias_propostas_2x2_20261202.json / limites_neutros_exploratorios_20411_20412_20261128.json:
lower bound (0, 0, 0); reference = (1 + margin) x the maximum, per axis (distance, total time, waiting), over the
distinct feasible points of every pilot run of the instance (both methods, all pilot seeds); margins 0.5 (primary) and
0.2 (sensitivity). Must be run BEFORE any campaign run exists. Writes referencias_item18_20261209.json (exclusive).

  python -m experiments.ieee_access_readiness_review.fixar_caixas_item18_20261209 --pilot-dir piloto_item18_20261209
"""
from __future__ import annotations

import argparse
import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path

HERE = Path(__file__).resolve().parent
BUDGET = 1000


def run_points(run_dir):
    """Distinct feasible (D, total, waiting) triples of one run within the budget, from either output format."""
    cp, side = run_dir / 'curve_points.json', run_dir / 'neutral_evaluated.json'
    if cp.exists():
        return {tuple(p[:3]) for p in json.loads(cp.read_text(encoding='utf-8'))['points'] if p[3] < BUDGET}
    if side.exists():
        return {tuple(p['objectives']) for p in json.loads(side.read_text(encoding='utf-8'))['points']}
    raise FileNotFoundError(f'no points file in {run_dir}')


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument('--pilot-dir', required=True)
    a = ap.parse_args(argv)
    pilot = HERE / a.pilot_dir
    out = {'status': 'fixed_from_pilot_before_campaign', 'utc': datetime.now(timezone.utc).isoformat(),
           'objectives': ['distance', 'total_time', 'waiting_time'],
           'rule': 'lower 0; reference = (1+margin) x per-axis max over distinct feasible points of all pilot runs',
           'instances': {}, 'sources_sha256': {}}
    for inst_dir in sorted(p for p in pilot.iterdir() if p.is_dir()):
        pts, runs = set(), 0
        for res in sorted(inst_dir.glob('*/*/result.json')):
            pts |= run_points(res.parent)
            runs += 1
            for f in res.parent.iterdir():
                if f.suffix == '.json':
                    out['sources_sha256'][str(f.relative_to(HERE)).replace('\\', '/')] = \
                        hashlib.sha256(f.read_bytes()).hexdigest()
        if not pts:
            out['instances'][inst_dir.name] = {'status': 'no_feasible_point_in_pilot', 'runs': runs}
            continue
        mx = [max(p[k] for p in pts) for k in range(3)]
        out['instances'][inst_dir.name] = {
            'pilot_runs': runs, 'pilot_points': len(pts), 'calibration_maxima': mx,
            'proposed_primary_50_percent': {'lower': [0, 0, 0], 'reference': [1.5 * m for m in mx]},
            'proposed_sensitivity_20_percent': {'lower': [0, 0, 0], 'reference': [1.2 * m for m in mx]}}
    with (HERE / 'referencias_item18_20261209.json').open('x', encoding='utf-8') as f:
        json.dump(out, f, indent=1)
    for k, v in out['instances'].items():
        print(k, v.get('pilot_points'), [round(x, 1) for x in v.get('calibration_maxima', [])] or v['status'])


if __name__ == '__main__':
    main()
