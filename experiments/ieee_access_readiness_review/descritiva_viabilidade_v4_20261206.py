"""POST-HOC DESCRIPTIVE extraction from the v4 campaign outputs (6/12/2026). Read-only on inputs.

Not part of the pre-declared analysis; no tests, no p-values. Serves Péricles items 6 and 14:
- feasibility over the run: fraction of feasible individuals per generation, mapped onto a common grid of
  evaluation counts (last observation carried forward), averaged over the 30 seeds per instance x method;
- constraint-dominance decisions: share of pairwise comparisons decided by feasibility or by violation
  (factorial constraint cells only; counters recorded by the runner);
- adaptive penalty weights: whether they changed during each run, and their range at the last generation.

Inputs: campanha_confirmatoria_proposta_20261202/<inst>/<seed>/<method>/<inst>/<method>/seed_<seed>_{execution_log,results}.json
for the 720 factorial runs listed in the v4 index (random search has no generations). Output:
resultado_campanha_v4/descritiva_viabilidade_<UTC>.json (exclusive creation).
"""
import json
import statistics
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path

HERE = Path(__file__).resolve().parent
RAW = HERE / 'campanha_confirmatoria_proposta_20261202'
INDEX = HERE / 'protocolos_nucleo_900_v4_20261205' / 'indice.json'
OUT = HERE / 'resultado_campanha_v4'
GRID = list(range(0, 1001, 50))
WEIGHTS = ('janela', 'precedencia', 'atendimento', 'duracao', 'capacidade', 'frota')


def run_files(inst, seed, method):
    base = RAW / inst / str(seed) / method / inst / method
    return base / f'seed_{seed}_execution_log.json', base / f'seed_{seed}_results.json'


def on_grid(points):
    points = sorted(points)
    out, k, last = [], 0, None
    for g in GRID:
        while k < len(points) and points[k][0] <= g:
            last = points[k][1]
            k += 1
        out.append(last)
    return out


def main():
    runs = [r for r in json.loads(INDEX.read_text(encoding='utf-8'))['runs'] if r['method'] != 'random']
    assert len(runs) == 720
    curves = defaultdict(list)
    first_feasible_eval = defaultdict(list)
    final_fraction = defaultdict(list)
    decisions = defaultdict(list)
    penalties_changed = defaultdict(int)
    final_weights = defaultdict(lambda: defaultdict(list))
    missing = []
    for r in runs:
        key = (r['instance'], r['method'])
        log_p, res_p = run_files(r['instance'], r['seed'], r['method'])
        if not log_p.exists() or not res_p.exists():
            missing.append([r['instance'], r['seed'], r['method']])
            continue
        gens = json.loads(log_p.read_text(encoding='utf-8'))['generations']
        pts = [(g['evaluations'], g['statistics']['feasible_count'] / g['population_size']) for g in gens]
        curves[key].append(on_grid(pts))
        ff = [e for e, f in pts if f > 0]
        first_feasible_eval[key].append(min(ff) if ff else None)
        final_fraction[key].append(pts[-1][1])
        if len({json.dumps(g['adaptive_penalties'], sort_keys=True) for g in gens}) > 1:
            penalties_changed[key] += 1
        for w in WEIGHTS:
            final_weights[key][w].append(gens[-1]['adaptive_penalties'][w])
        meta = json.loads(res_p.read_text(encoding='utf-8'))['metadata']['execution_metadata']
        c = meta.get('constraint_comparison_counts')
        if c and c.get('total'):
            decisions[key].append((c['feasibility_decisive'] / c['total'], c['violation_decisive'] / c['total']))
    summary = {}
    for key in sorted(curves):
        cs = curves[key]
        mean_curve = [statistics.mean(v for v in col if v is not None) if any(v is not None for v in col) else None
                      for col in zip(*cs)]
        fe = [x for x in first_feasible_eval[key] if x is not None]
        d = decisions.get(key, [])
        summary['|'.join(key)] = {
            'runs': len(cs),
            'mean_feasible_fraction_on_grid': dict(zip(GRID, mean_curve)),
            'first_evaluation_with_feasible': {'runs_with_any': len(fe), 'median': statistics.median(fe) if fe else None,
                                               'max': max(fe) if fe else None},
            'final_generation_feasible_fraction': {'mean': statistics.mean(final_fraction[key]),
                                                   'min': min(final_fraction[key])},
            'constraint_decisions_share': ({'feasibility_decisive_mean': statistics.mean(x for x, _ in d),
                                            'violation_decisive_mean': statistics.mean(y for _, y in d), 'runs': len(d)}
                                           if d else None),
            'runs_with_changing_penalty_weights': penalties_changed[key],
            'final_penalty_weights_range': {w: [min(v), max(v)] for w, v in final_weights[key].items()},
        }
    out = {'utc': datetime.now(timezone.utc).isoformat(), 'status': 'post_hoc_descriptive_not_pre_declared',
           'grid_evaluations': GRID, 'missing_runs': missing, 'summary': summary,
           'note': 'Descriptive only; feasible fraction is of the current population per generation; no tests.'}
    OUT.mkdir(exist_ok=True)
    stamp = out['utc'].replace(':', '').replace('-', '')[:15]
    with (OUT / f'descritiva_viabilidade_{stamp}.json').open('x', encoding='utf-8') as f:
        json.dump(out, f, indent=1, ensure_ascii=False)
    print(f'written descritiva_viabilidade_{stamp}.json; missing={len(missing)}')


if __name__ == '__main__':
    main()
