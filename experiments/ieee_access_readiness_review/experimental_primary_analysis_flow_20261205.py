"""Experimental integration of the primary/sensitivity and 12-family gates.

NOT a confirmatory pipeline, NOT a frozen protocol, NOT an approval. It chains:

1. `assess_primary_sensitivity` (structural eligibility; secondary-only
   `blocked_outside` tolerated, any other failure blocks);
2. a fixed-reference binding check (file bytes and per-row hash must equal the
   hash declared by the caller BEFORE analysis; no later substitution);
3. a value-consistency check (primary HV must equal `neutral_hv`; no clipping,
   imputation or recomputation here);
4. paired exact Wilcoxon per contrast via `paired_analysis_guard.analyze_pair`;
5. Holm only through `adjust_primary_family` (exactly the 12 planned identities);
6. descriptive assumption diagnostics (zeros, ties, sign test, symmetry
   indicators, minimum attainable p) that are reported, never used to select
   a test.

Sensitivity (secondary reference) is analysed only if every row computed it;
otherwise it is declared `not_evaluable` and robustness cannot be claimed.

Outputs are written only to NEW files (exclusive create); inputs are never
modified. Synthetic or historical data passed through this flow produce
technical diagnostics, not scientific results.
"""
from __future__ import annotations

import copy
import hashlib
import json
import math
import statistics
from pathlib import Path

from experiments.ieee_access_readiness_review.experimental_primary_family_gate_20261205 import (
    DIMENSIONS, EXPECTED, INSTANCES, adjust_primary_family,
)
from experiments.ieee_access_readiness_review.paired_analysis_guard import analyze_pair
from experiments.ieee_access_readiness_review.primary_sensitivity_gate_experimental_20261205 import (
    assess_primary_sensitivity,
)

FACTOR_METHODS = ('factorial_2d_pareto', 'factorial_2d_constraint',
                  'factorial_5d_pareto', 'factorial_5d_constraint')
ALPHA = 0.05
ZERO_TOL = 1e-12  # same tolerance as exact_wilcoxon; documented, not tuned


def _sha256(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def _blocked(reason, **extra):
    out = {'status': 'blocked', 'reason': reason, 'primary_analysis': None,
           'sensitivity_analysis': None, 'robustness': 'not_claimable'}
    out.update(extra)
    return out


def _sign_test(differences):
    """Exact two-sided sign test; zeros excluded (reported separately)."""
    pos = sum(1 for d in differences if d > ZERO_TOL)
    neg = sum(1 for d in differences if d < -ZERO_TOL)
    n = pos + neg
    if n == 0:
        return {'n': 0, 'positive': 0, 'negative': 0, 'p_value': 1.0}
    k = min(pos, neg)
    tail = sum(math.comb(n, i) for i in range(k + 1)) / 2 ** n
    return {'n': n, 'positive': pos, 'negative': neg, 'p_value': min(1.0, 2 * tail)}


def _diagnostics(differences, family_size):
    nonzero = [d for d in differences if abs(d) > ZERO_TOL]
    zeros = len(differences) - len(nonzero)
    abs_vals = [round(abs(d), 12) for d in nonzero]
    tied = sum(c for c in (abs_vals.count(v) for v in set(abs_vals)) if c > 1)
    n = len(nonzero)
    min_p = 1.0 if n == 0 else min(1.0, 2 / 2 ** n)
    diag = {'pairs': len(differences), 'zeros': zeros, 'nonzero': n,
            'tied_abs_values_in_groups': tied,
            'min_attainable_p_raw': min_p,
            'min_attainable_p_holm_worst_rank': min(1.0, min_p * family_size),
            'sign_test_sensitivity': _sign_test(differences)}
    if len(differences) >= 3:
        mean = statistics.fmean(differences)
        med = statistics.median(differences)
        sd = statistics.pstdev(differences)
        skew = (statistics.fmean([(d - mean) ** 3 for d in differences]) / sd ** 3) if sd > 0 else 0.0
        diag['symmetry_descriptive'] = {
            'mean': mean, 'median': med, 'mean_minus_median': mean - med,
            'sample_skewness_population_moment': skew,
            'note': 'Descriptive only; no formal symmetry test; not used to choose a test.'}
    else:
        diag['symmetry_descriptive'] = None
    return diag


def _family(rows, *, arm, seeds):
    """Run the 12 planned contrasts on one reference arm, Holm via the 12-gate."""
    values = [{'instance': r['instance'], 'method': r['method'], 'seed': r['seed'],
               'status': 'ok', 'value': r['dual_reference']['arms'][arm]['hv']}
              for r in rows if r['method'] in FACTOR_METHODS]
    tests = []
    for instance in INSTANCES:
        for dim in DIMENSIONS:
            result = analyze_pair(values, instance=instance, left=f'factorial_{dim}_pareto',
                                  right=f'factorial_{dim}_constraint', expected_seeds=seeds,
                                  higher_is_better=True)
            result['assumption_diagnostics'] = _diagnostics(
                result['differences_right_favorable_positive'], len(EXPECTED))
            tests.append(result)
    adjusted = {(a['instance'], a['left'], a['right']): a['p_holm']
                for a in adjust_primary_family(tests)}
    for t in tests:
        t['p_holm'] = adjusted[(t['instance'], t['left'], t['right'])]
        t['reject_at_alpha_holm'] = t['p_holm'] <= ALPHA
    return tests


def run_primary_flow(rows, *, seeds, methods, budget, reference_binding,
                     expected_instances=INSTANCES):
    """Gate, then (only if every gate passes) compute the planned 12-test family.

    `reference_binding` = {'path': ..., 'sha256': ...} declared beforehand.
    Every row must carry `references_sha256` equal to it. Returns a dict; never
    raises for data failures that should block (they become `blocked`).
    """
    original = copy.deepcopy(list(rows))
    rows = copy.deepcopy(original)
    seeds, methods = list(seeds), list(methods)
    base = {'design': {'instances': list(expected_instances), 'seeds': seeds,
                       'methods': methods, 'budget': budget, 'alpha': ALPHA,
                       'zero_tolerance': ZERO_TOL, 'family_size': len(EXPECTED)}}

    if tuple(expected_instances) != INSTANCES:
        return {**_blocked('design_instances_differ_from_planned_family'), **base}
    if not set(FACTOR_METHODS).issubset(methods):
        return {**_blocked('factorial_methods_missing'), **base}

    # Fixed reference: file bytes and every row must match the declared hash.
    ref_path = Path(reference_binding['path'])
    declared = reference_binding['sha256']
    if not ref_path.is_file():
        return {**_blocked('reference_artifact_missing'), **base}
    if _sha256(ref_path) != declared:
        return {**_blocked('reference_file_hash_mismatch'), **base}
    unbound = [(r.get('instance'), r.get('method'), r.get('seed'))
               for r in rows if r.get('references_sha256') != declared]
    if unbound:
        return {**_blocked('row_reference_binding_missing_or_different', rows_affected=unbound), **base}

    # Primary value must be exactly the audited primary arm (no substitution).
    for r in rows:
        arms = (r.get('dual_reference') or {}).get('arms') or {}
        prim = arms.get('primary') or {}
        # Non-computed primary arms are left to the structural gate (reported there).
        if prim.get('status') == 'computed' and 'neutral_hv' in r and prim.get('hv') != r['neutral_hv']:
            return {**_blocked('primary_value_differs_from_audited_neutral_hv',
                               run=(r.get('instance'), r.get('method'), r.get('seed'))), **base}

    try:
        gate = assess_primary_sensitivity(rows, instances=list(expected_instances), seeds=seeds,
                                          methods=methods, budget=budget)
    except ValueError as exc:  # duplicates / unexpected runs
        return {**_blocked('grid_structure_error', detail=str(exc)), **base}
    base['gate'] = gate
    if gate['status'] != 'primary_structurally_eligible_only':
        return {**_blocked('primary_gate_blocked'), **base}

    try:
        primary = _family(rows, arm='primary', seeds=seeds)
    except ValueError as exc:
        return {**_blocked('primary_family_error', detail=str(exc)), **base}

    if gate['sensitivity'] == 'structurally_available':
        sensitivity = _family(rows, arm='sensitivity', seeds=seeds)
        sens_status = 'computed_descriptive_robustness_check'
    else:
        sensitivity, sens_status = None, 'not_evaluable'

    if rows != original:
        raise RuntimeError('Input rows were mutated during analysis')
    return {**base, 'status': 'technical_analysis_not_confirmatory',
            'reference_binding': {'path': str(ref_path), 'sha256': declared},
            'primary_analysis': primary,
            'sensitivity_status': sens_status,
            'sensitivity_analysis': sensitivity,
            'robustness': 'not_claimable' if sensitivity is None else 'requires_human_review',
            'limitations': [
                'Inputs must come from independently audited runs under a frozen protocol.',
                'Synthetic or historical inputs yield technical diagnostics, not results.',
                'Wilcoxon signed-rank assumes symmetric paired differences; only descriptive '
                'indicators are reported and the sign test is a sensitivity, not a substitute.',
                'Non-rejection does not establish equivalence.',
                'Equal evaluation counters do not establish equal computational cost or time.']}


def run_primary_flow_from_attempts(ledger, **kwargs):
    """Resolve each cell by the single-repetition rule, then run the primary flow.

    `ledger`: {(instance, method, seed): [attempt, ...]}. Selection never looks
    at the metric; any unresolved cell blocks (it is not dropped or imputed).
    """
    from experiments.ieee_access_readiness_review.experimental_repetition_policy_20261205 import select_attempt
    rows, resolution, unresolved = [], {}, []
    for cell, attempts in sorted(ledger.items()):
        row, reason = select_attempt(attempts)
        resolution['|'.join(map(str, cell))] = reason
        if row is None:
            unresolved.append({'cell': cell, 'reason': reason})
            continue
        if (row.get('instance'), row.get('method'), row.get('seed')) != tuple(cell):
            unresolved.append({'cell': cell, 'reason': 'row_identity_differs_from_cell'})
            continue
        rows.append(row)
    if unresolved:
        # Unresolved cells are passed on as missing so the structural gate also reports them.
        out = run_primary_flow(rows, **kwargs)
        if out['status'] != 'blocked':  # defensive: should be impossible with a missing cell
            out = _blocked('attempt_resolution_blocked')
        out.update(reason='attempt_resolution_blocked', unresolved_cells=unresolved,
                   attempt_resolution=resolution, primary_analysis=None, sensitivity_analysis=None)
        return out
    out = run_primary_flow(rows, **kwargs)
    out['attempt_resolution'] = resolution
    return out


def write_new(result, path):
    """Write once; refuse to overwrite existing evidence."""
    path = Path(path)
    with path.open('x', encoding='utf-8') as fh:
        json.dump(result, fh, ensure_ascii=False, indent=2)
    return _sha256(path)
