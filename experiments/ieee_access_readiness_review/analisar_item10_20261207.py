"""PRE-DECLARED analysis of the item-10 campaign (heuristic_sampling). Written 7/12/2026 BEFORE any campaign data.

Decision B (author delegated; agent's reasoning recorded in PROTOCOLO_PROPOSTO_ITEM10_20261207.md):
- Family: 6 contrasts, one per instance, factorial_2d_constraint (article candidate, v4 data, seeds 30001-30030)
  versus heuristic_sampling (this campaign, same seeds). Primary HV arm (50% reference), higher is better.
  Exact two-sided paired Wilcoxon (scripts/analyze_objective_reduction_validation.exact_wilcoxon, zeros |d|<=1e-12
  dropped as in v4), Holm within these 6 only (alpha 0.05). Positive differences favor the NSGA-II candidate.
- Evaluability (same rule as v4): an instance whose 30 heuristic_sampling runs are not all complete with a computed
  primary HV is NOT evaluable; it enters Holm with p = 1 and m stays 6.
- Descriptive only (never used to decide): paired percentile bootstrap of the median difference (10,000 resamples,
  seed 31999, 95%); median and quartiles of heuristic_sampling and of every v4 method; sensitivity arm (20%) medians.
- A non-significant result is NOT evidence of equivalence (Péricles item 13); no TOST is applied.
- Random search stays descriptive as declared in v4 (its data were already seen; a test now would be post hoc).
- Pairing by seed is nominal: the same seed does not give the same random stream in different methods.

Run once, only after 180/180 runs: python -m experiments.ieee_access_readiness_review.analisar_item10_20261207 --analisar
Without --analisar it only reports progress. Output: resultado_item10/analise_<UTC>.json (exclusive creation).
"""
from __future__ import annotations

import argparse
import json
import statistics
from datetime import datetime, timezone
from pathlib import Path

from experiments.ieee_access_readiness_review import lancar_bloco_campanha_v4_20261205 as L
from experiments.ieee_access_readiness_review.dual_reference_diagnostic import inspect_dual_reference
from experiments.ieee_access_readiness_review.experimental_attempt_ledger_builder_20261205 import build_attempt_ledger
from experiments.ieee_access_readiness_review.experimental_contrast_rule_flow_20261205 import classify_cell
from experiments.ieee_access_readiness_review.paired_analysis_guard import (
    adjust_family, analyze_pair, percentile_interval_paired_median,
)

HERE = Path(__file__).resolve().parent
RUNS = HERE / 'campanha_item10_20261207'
OUT = HERE / 'resultado_item10'
REFS = json.loads((HERE / 'referencias_propostas_2x2_20261202.json').read_text(encoding='utf-8'))['instances']
INSTANCES = ['a2-16', 'a3-24', 'a4-32', 'b2-16', 'b3-24', 'b4-32']
SEEDS = list(range(30001, 30031))
CANDIDATE, BASELINE = 'factorial_2d_constraint', 'heuristic_sampling'
V4_METHODS = ['factorial_2d_constraint', 'factorial_2d_pareto', 'factorial_5d_constraint', 'factorial_5d_pareto', 'random']
BOOTSTRAP_SEED, RESAMPLES, ALPHA = 31999, 10000, 0.05


def _quart(values):
    v = sorted(values)
    q = statistics.quantiles(v, n=4, method='inclusive')
    return {'n': len(v), 'median': statistics.median(v), 'q1': q[0], 'q3': q[2], 'min': v[0], 'max': v[-1]}


def baseline_rows():
    rows, problems = [], []
    for inst in INSTANCES:
        for seed in SEEDS:
            d = RUNS / inst / str(seed)
            res, side = d / 'result.json', d / 'neutral_evaluated.json'
            if not res.exists() or not side.exists():
                problems.append([inst, seed, 'missing']); continue
            r = json.loads(res.read_text(encoding='utf-8'))
            if r['config']['seed'] != seed or r['metrics']['status'] != 'evaluation_budget_reached':
                problems.append([inst, seed, r['metrics']['status']]); continue
            s = json.loads(side.read_text(encoding='utf-8'))
            dual = inspect_dual_reference([p['objectives'] for p in s['points']],
                                          primary=REFS[inst]['proposed_primary_50_percent'],
                                          sensitivity=REFS[inst]['proposed_sensitivity_20_percent'])
            rows.append({'instance': inst, 'method': BASELINE, 'seed': seed, 'arms': dual['arms']})
    return rows, problems


def v4_rows():
    built = build_attempt_ledger(L.SESSIONS, L.PROTOCOLS, expected_master_sha256=L.MASTER_SHA,
                                 repetitions_dir=L.SESSIONS.parent / 'campanha_repeticoes')
    rows = []
    for (inst, method, seed), cell in built['ledger'].items():
        kind, value = classify_cell(cell)
        if kind == 'row' and seed in SEEDS:
            rows.append({'instance': inst, 'method': method, 'seed': seed, 'arms': value['dual_reference']['arms']})
    return rows


def analyse():
    base, problems = baseline_rows()
    v4 = v4_rows()
    tests = []
    for inst in INSTANCES:
        complete = [r for r in base if r['instance'] == inst and r['arms']['primary']['status'] == 'computed']
        if len(complete) != len(SEEDS):
            tests.append({'instance': inst, 'evaluable': False,
                          'test': {'p_value': 1.0, 'note': 'not evaluable; p=1 only for Holm'}})
            continue
        values = [{'instance': r['instance'], 'method': r['method'], 'seed': r['seed'], 'status': 'ok',
                   'value': r['arms']['primary']['hv']} for r in complete + v4
                  if r['instance'] == inst and r['method'] in (CANDIDATE, BASELINE)]
        t = analyze_pair(values, instance=inst, left=BASELINE, right=CANDIDATE, expected_seeds=SEEDS,
                         higher_is_better=True)
        t['evaluable'] = True
        t['bootstrap_descriptive'] = percentile_interval_paired_median(
            t['differences_right_favorable_positive'], bootstrap_seed=BOOTSTRAP_SEED, resamples=RESAMPLES)
        tests.append(t)
    for t, p in zip(tests, adjust_family(tests)):
        t['p_holm'] = p
        t['reject_at_alpha_holm'] = bool(t['evaluable'] and p <= ALPHA)
    descriptive = {}
    for inst in INSTANCES:
        descriptive[inst] = {}
        for method in V4_METHODS + [BASELINE]:
            src = base if method == BASELINE else v4
            for arm in ('primary', 'sensitivity'):
                vals = [r['arms'][arm]['hv'] for r in src if r['instance'] == inst and r['method'] == method
                        and r['arms'][arm]['status'] == 'computed']
                if vals:
                    descriptive[inst][f'{method}|{arm}'] = _quart(vals)
    return {'status': 'analysed', 'utc': datetime.now(timezone.utc).isoformat(), 'baseline_problems': problems,
            'family': {'size': 6, 'alpha': ALPHA, 'adjustment': 'Holm within the 6 only',
                       'direction': 'positive difference favors factorial_2d_constraint'},
            'tests': tests, 'descriptive': descriptive,
            'notes': ['Pre-declared before data; one run.', 'Non-significance is not equivalence; no TOST.',
                      'Random search descriptive only, as declared in v4.', 'Pairing by seed is nominal.']}


def main(argv=None):
    p = argparse.ArgumentParser()
    p.add_argument('--analisar', action='store_true')
    a = p.parse_args(argv)
    base, problems = baseline_rows()
    print(json.dumps({'complete_runs': len(base), 'planned': len(INSTANCES) * len(SEEDS), 'problems': problems[:10]}))
    if not a.analisar:
        return
    if len(base) != len(INSTANCES) * len(SEEDS) or problems:
        print('refused: campaign not complete or with problems'); return
    out = analyse()
    OUT.mkdir(exist_ok=True)
    stamp = out['utc'].replace(':', '').replace('-', '')[:15]
    with (OUT / f'analise_{stamp}.json').open('x', encoding='utf-8') as f:
        json.dump(out, f, indent=1, ensure_ascii=False)
    for t in out['tests']:
        print(t['instance'], t.get('test', {}).get('p_value'), t['p_holm'], t['reject_at_alpha_holm'])


if __name__ == '__main__':
    main()
