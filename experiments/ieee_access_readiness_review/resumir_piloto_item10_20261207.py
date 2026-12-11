"""Summarize the item-10 EXPLORATORY pilot (heuristic sampling). Read-only on inputs; no tests, no p-values.

HV exactly as in v4: all distinct feasible points of the sidecar, fixed references from
referencias_propostas_2x2_20261202.json (primary 50%, sensitivity 20%), no clipping (a run with any point
outside the box is 'blocked_outside'). For orientation only, prints the v4 medians of random search and of
the factorial methods from the already-run analysis; the pilot uses other seeds (39001-39002), so this is
NOT a comparison and must not be reported as one.
Writes piloto_item10_20261207/resumo_piloto.json (exclusive creation).
"""
import json
import statistics
from pathlib import Path

from experiments.ieee_access_readiness_review.dual_reference_diagnostic import inspect_dual_reference

HERE = Path(__file__).resolve().parent
PILOT = HERE / 'piloto_item10_20261207'
REFS = json.loads((HERE / 'referencias_propostas_2x2_20261202.json').read_text(encoding='utf-8'))['instances']
V4 = json.loads((HERE / 'resultado_campanha_v4' / 'analise_20261206T210103.json').read_text(encoding='utf-8'))['result']


def main():
    runs = []
    for res in sorted(PILOT.glob('*/*/result.json')):
        inst, seed = res.parent.parent.name, int(res.parent.name)
        r = json.loads(res.read_text(encoding='utf-8'))
        side = json.loads((res.parent / 'neutral_evaluated.json').read_text(encoding='utf-8'))
        ref = REFS[inst]
        dual = inspect_dual_reference([p['objectives'] for p in side['points']],
                                      primary=ref['proposed_primary_50_percent'],
                                      sensitivity=ref['proposed_sensitivity_20_percent'])
        m = r['metrics']
        runs.append({'instance': inst, 'seed': seed, 'status': m['status'], 'attempts': m['attempts'],
                     'cache_hits': m['cache_hits'], 'evaluations': m['evaluations'],
                     'feasible_candidates': side['feasible_candidates'], 'unique_feasible_points': side['unique_feasible_points'],
                     'wall_seconds': round(r['wall_seconds'], 2),
                     'hv_primary': dual['arms']['primary'].get('hv'), 'hv_primary_status': dual['arms']['primary']['status'],
                     'hv_sensitivity': dual['arms']['sensitivity'].get('hv'),
                     'hv_sensitivity_status': dual['arms']['sensitivity']['status'],
                     'new_evaluations_by_strategy': {k: v['new_evaluations'] for k, v in m['by_strategy'].items()}})
    v4 = V4['random_descriptive']
    out = {'status': 'exploratory_pilot_not_confirmatory', 'seeds': [39001, 39002], 'runs': runs,
           'orientation_only_v4_medians_other_seeds': {i: {meth: v4[i][meth]['median'] for meth in v4[i]} for i in v4},
           'total_wall_seconds': round(sum(x['wall_seconds'] for x in runs), 1),
           'note': 'Pilot checks mechanics (budget reached, cache hits, HV evaluable, time). Not evidence about methods.'}
    with (PILOT / 'resumo_piloto.json').open('x', encoding='utf-8') as f:
        json.dump(out, f, indent=1, ensure_ascii=False)
    for x in runs:
        print(x['instance'], x['seed'], x['status'], x['attempts'], x['cache_hits'], x['feasible_candidates'],
              x['wall_seconds'], x['hv_primary_status'], None if x['hv_primary'] is None else round(x['hv_primary'], 5))
    print('v4 medians (other seeds, orientation only):', json.dumps(out['orientation_only_v4_medians_other_seeds']))
    print('total wall s', out['total_wall_seconds'])


if __name__ == '__main__':
    main()
