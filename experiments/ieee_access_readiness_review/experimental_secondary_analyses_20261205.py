"""Secondary and descriptive analyses, pre-declared before any campaign data (5/12/2026).

Implements the proposal already recorded in DECISOES_PROTOCOLO_NUCLEO_900_PROPOSTAS_20261204.md
("Estatística e relógios"), without new choices:

1. Paired bootstrap, percentile 95%, 10,000 resamples, seed 31999, for the median
   paired difference of every EVALUABLE primary contrast (constraint minus Pareto,
   primary HV). DESCRIPTIVE effect-size interval; never used to decide or to select a test.
2. Dimension x dominance interaction per instance:
   (5D constraint - 5D Pareto) - (2D constraint - 2D Pareto), paired by seed,
   exact two-sided Wilcoxon, its OWN Holm family of the 6 instances (m = 6, alpha 0.05).
   SECONDARY: it never changes or re-adjusts the 12 primary results. An instance is
   evaluable only if both of its primary contrasts are; otherwise p = 1 in its Holm
   (same per-contrast rule, m stays 6). The same bootstrap gives a descriptive interval.
3. Random search: DESCRIPTIVE only (per instance and method: n, median, quartiles of
   primary HV); no test against the factorial methods.

Runs only on top of `run_contrast_rule_flow`: if the primary analysis is blocked, every
secondary analysis is blocked too. Synthetic inputs give technical diagnostics only.
"""
from __future__ import annotations

import statistics

from experiments.ieee_access_readiness_review.experimental_contrast_rule_flow_20261205 import (
    classify_cell, run_contrast_rule_flow,
)
from experiments.ieee_access_readiness_review.experimental_primary_family_gate_20261205 import INSTANCES
from experiments.ieee_access_readiness_review.paired_analysis_guard import (
    adjust_family, interaction_2x2, percentile_interval_paired_median,
)

BOOTSTRAP_SEED, RESAMPLES, CONFIDENCE, ALPHA = 31999, 10000, 0.95, 0.05


def _quartiles(values):
    v = sorted(values)
    if len(v) < 2:
        return {'n': len(v), 'median': v[0] if v else None, 'q1': None, 'q3': None}
    q = statistics.quantiles(v, n=4, method='inclusive')
    return {'n': len(v), 'median': statistics.median(v), 'q1': q[0], 'q3': q[2], 'min': v[0], 'max': v[-1]}


def run_secondary(ledger, *, seeds, methods, budget, reference_binding, resamples=RESAMPLES):
    primary = run_contrast_rule_flow(ledger, seeds=seeds, methods=methods, budget=budget,
                                     reference_binding=reference_binding)
    out = {'primary_status': primary['status'], 'bootstrap': {'seed': BOOTSTRAP_SEED, 'resamples': resamples,
           'confidence': CONFIDENCE, 'kind': 'paired percentile, median of paired differences'},
           'interaction_family': {'size': len(INSTANCES), 'alpha': ALPHA, 'adjustment': 'Holm within the 6 only'}}
    if primary['status'] == 'blocked':
        return {**out, 'status': 'blocked_because_primary_blocked', 'reason': primary.get('reason'),
                'effect_intervals': None, 'interaction': None, 'random_descriptive': None}
    rows = []
    for cell in sorted(ledger):
        kind, value = classify_cell(ledger[cell])
        if kind == 'row':
            rows.append(value)
    values = [{'instance': r['instance'], 'method': r['method'], 'seed': r['seed'], 'status': 'ok',
               'value': r['dual_reference']['arms']['primary']['hv']} for r in rows]

    intervals = []
    evaluable = set()
    for t in primary['primary_analysis']:
        dim = t['right'].split('_')[1]
        if t['evaluable']:
            evaluable.add((t['instance'], dim))
            ci = percentile_interval_paired_median(t['differences_right_favorable_positive'],
                                                   bootstrap_seed=BOOTSTRAP_SEED, resamples=resamples,
                                                   confidence=CONFIDENCE)
            intervals.append({'instance': t['instance'], 'dimension': dim, 'interval': ci,
                              'role': 'descriptive effect-size interval; not a decision rule'})
        else:
            intervals.append({'instance': t['instance'], 'dimension': dim, 'interval': None,
                              'role': 'primary contrast not evaluable'})

    tests = []
    for instance in INSTANCES:
        if (instance, '2d') in evaluable and (instance, '5d') in evaluable:
            t = interaction_2x2(values, instance=instance, expected_seeds=list(seeds))
            t['evaluable'] = True
            t['interval'] = percentile_interval_paired_median(t['interaction_5d_minus_2d'],
                                                              bootstrap_seed=BOOTSTRAP_SEED, resamples=resamples,
                                                              confidence=CONFIDENCE)
        else:
            t = {'instance': instance, 'evaluable': False,
                 'test': {'p_value': 1.0, 'note': 'not evaluable: a primary contrast of this instance was lost; '
                                                  'p=1 only for the Holm of this secondary family'}}
        tests.append(t)
    for t, p in zip(tests, adjust_family(tests)):
        t['p_holm_secondary_m6'] = p
        t['reject_at_alpha_holm_secondary'] = t['evaluable'] and p <= ALPHA

    random_desc = {}
    for instance in INSTANCES:
        random_desc[instance] = {m: _quartiles([v['value'] for v in values
                                                if v['instance'] == instance and v['method'] == m])
                                 for m in methods}
    return {**out, 'status': 'technical_secondary_analysis_not_confirmatory',
            'effect_intervals': intervals, 'interaction': tests, 'random_descriptive': random_desc,
            'limitations': [
                'Secondary results never change or re-adjust the 12 primary results.',
                'Bootstrap percentile intervals with 30 paired blocks are approximate and may be '
                'degenerate for discrete data; they are descriptive.',
                'The interaction mixes two primary contrasts per seed; it is evaluable only when both are.',
                'Random search is descriptive only; no test against factorial methods is planned.',
                'Synthetic inputs give technical diagnostics, not results.']}
