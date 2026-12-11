"""Primary analysis with the PER-CONTRAST rule for non-repeatable final outcomes.

Decided before any campaign data (5/12/2026; see DECISOES_POS_V3_20261205.md).
NOT a confirmatory result by itself; synthetic inputs give technical diagnostics only.

Rule:
- Each cell (instance, method, seed) is resolved by the unchanged single-repetition
  rule (`select_attempt`). A cell whose final outcome is a declared NON-REPEATABLE
  result (`timeout`, `no_feasible`, `budget_incomplete`, `primary_out_of_bounds`), or
  a technical failure that was already repeated once and failed again, is a
  DECLARED MISSING cell.
- A primary contrast (instance x dimension: constraint minus Pareto) with any
  declared missing cell among its 60 cells is NOT EVALUABLE: no test is run,
  nothing is imputed, clipped or dropped seed-wise; it enters Holm with p = 1,
  so the family stays the 12 planned identities (m = 12, conservative).
- The 11 or fewer other contrasts are tested exactly as before (exact paired
  Wilcoxon, Holm via the 12-identity gate, descriptive diagnostics).
- Declared missing cells are reported per method and reason (a failure to find
  feasible solutions is itself a reported finding, not hidden).
- Random-search cells are not in the primary family; missing ones are reported only.
- Everything else still blocks the WHOLE analysis: wrong grid, process violations
  in the repetition rule, a technical failure not yet repeated, a missing
  inspection, `audit_failed`, reference file or row binding mismatch, a present
  row that is not a clean complete row, or a substituted value.
- Sensitivity: computed only if every row of every evaluable contrast computed
  the secondary arm; otherwise `not_evaluable` (approved rule, unchanged).
"""
from __future__ import annotations

import copy
import hashlib
import math
from pathlib import Path

from experiments.ieee_access_readiness_review.experimental_primary_analysis_flow_20261205 import (
    ALPHA, FACTOR_METHODS, ZERO_TOL, _diagnostics,
)
from experiments.ieee_access_readiness_review.experimental_primary_family_gate_20261205 import (
    DIMENSIONS, EXPECTED, INSTANCES, adjust_primary_family,
)
from experiments.ieee_access_readiness_review.experimental_repetition_policy_20261205 import (
    TECHNICAL_CAUSES, select_attempt,
)
from experiments.ieee_access_readiness_review.paired_analysis_guard import analyze_pair

FINAL_NON_REPEATABLE = frozenset({'timeout', 'no_feasible', 'budget_incomplete', 'primary_out_of_bounds'})
RULE = 'per_contrast_not_evaluable_p1_in_holm_m12'


def _sha256(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def _blocked(reason, **extra):
    return {'status': 'blocked', 'reason': reason, 'rule': RULE, 'primary_analysis': None,
            'sensitivity_analysis': None, 'robustness': 'not_claimable', **extra}


def classify_cell(attempts):
    """Return ('row', row) | ('declared_missing', reason) | ('block', reason)."""
    row, reason = select_attempt(attempts)
    if row is not None:
        return 'row', row
    for prefix in ('attempt_1_', 'attempt_2_'):
        if reason.startswith(prefix):
            outcome = reason[len(prefix):]
            if outcome in FINAL_NON_REPEATABLE:
                return 'declared_missing', reason
            if prefix == 'attempt_2_' and outcome in TECHNICAL_CAUSES:
                return 'declared_missing', reason  # the one allowed repetition also failed technically
            if prefix == 'attempt_1_' and outcome in TECHNICAL_CAUSES:
                return 'block', f'{reason}_repetition_pending'
    return 'block', reason


def _row_problem(r, declared):
    if r.get('references_sha256') != declared:
        return 'row_reference_binding_missing_or_different'
    if r.get('budget_audit') != 'verified':
        return 'budget_not_verified'
    if r.get('artifact_audit') != 'verified' or r.get('route_audit') != 'verified':
        return 'artifact_or_route_audit_not_verified'
    arms = (r.get('dual_reference') or {}).get('arms') or {}
    prim, sec = arms.get('primary') or {}, arms.get('sensitivity') or {}
    hv = prim.get('hv')
    if (prim.get('status') != 'computed' or prim.get('outside_points') != 0 or type(hv) not in (int, float)
            or not math.isfinite(hv) or hv < 0):
        return 'primary_arm_not_cleanly_computed'
    if 'neutral_hv' not in r or hv != r['neutral_hv']:
        return 'primary_value_differs_from_audited_neutral_hv'
    sec_ok = (sec.get('status') == 'computed' and sec.get('outside_points') == 0
              and type(sec.get('hv')) in (int, float) and math.isfinite(sec['hv']) and sec['hv'] >= 0)
    sec_out = (sec.get('status') == 'blocked_outside' and type(sec.get('outside_points')) is int
               and sec['outside_points'] > 0 and 'hv' not in sec)
    if not (sec_ok or sec_out):
        return 'sensitivity_arm_malformed'
    status_ok = r.get('status') == 'complete' or (sec_out and r.get('status') == 'reference_blocked')
    if not status_ok:
        return 'row_status_not_complete'
    return None


def _family(rows, evaluable, *, arm, seeds):
    values = [{'instance': r['instance'], 'method': r['method'], 'seed': r['seed'], 'status': 'ok',
               'value': r['dual_reference']['arms'][arm]['hv']} for r in rows if r['method'] in FACTOR_METHODS]
    tests = []
    for instance in INSTANCES:
        for dim in DIMENSIONS:
            left, right = f'factorial_{dim}_pareto', f'factorial_{dim}_constraint'
            if (instance, dim) in evaluable:
                t = analyze_pair(values, instance=instance, left=left, right=right,
                                 expected_seeds=seeds, higher_is_better=True)
                t['assumption_diagnostics'] = _diagnostics(t['differences_right_favorable_positive'], len(EXPECTED))
                t['evaluable'] = True
            else:
                t = {'instance': instance, 'left': left, 'right': right, 'evaluable': False,
                     'test': {'p_value': 1.0, 'note': 'not evaluable by the per-contrast rule; p=1 only for Holm'}}
            tests.append(t)
    adjusted = {(a['instance'], a['left'], a['right']): a['p_holm'] for a in adjust_primary_family(tests)}
    for t in tests:
        t['p_holm'] = adjusted[(t['instance'], t['left'], t['right'])]
        t['reject_at_alpha_holm'] = t['evaluable'] and t['p_holm'] <= ALPHA
    return tests


def run_contrast_rule_flow(ledger, *, seeds, methods, budget, reference_binding):
    """`ledger`: {(instance, method, seed): [attempt, ...]} for the FULL planned grid."""
    seeds, methods = list(seeds), list(methods)
    base = {'rule': RULE, 'design': {'instances': list(INSTANCES), 'seeds': seeds, 'methods': methods,
                                     'budget': budget, 'alpha': ALPHA, 'zero_tolerance': ZERO_TOL,
                                     'family_size': len(EXPECTED)}}
    if not set(FACTOR_METHODS).issubset(methods):
        return {**_blocked('factorial_methods_missing'), **base}
    planned = {(i, m, s) for i in INSTANCES for m in methods for s in seeds}
    cells = set(ledger)
    if cells != planned:
        return {**_blocked('grid_differs_from_plan', missing=sorted(planned - cells)[:20],
                           unexpected=sorted(cells - planned, key=str)[:20]), **base}
    ref_path, declared = Path(reference_binding['path']), reference_binding['sha256']
    if not ref_path.is_file():
        return {**_blocked('reference_artifact_missing'), **base}
    if _sha256(ref_path) != declared:
        return {**_blocked('reference_file_hash_mismatch'), **base}

    original = copy.deepcopy(ledger)
    rows, missing, blocks = [], {}, []
    for cell in sorted(planned):
        kind, value = classify_cell(ledger[cell])
        if kind == 'row':
            if (value.get('instance'), value.get('method'), value.get('seed')) != cell:
                blocks.append({'cell': cell, 'reason': 'row_identity_differs_from_cell'})
                continue
            problem = _row_problem(value, declared)
            if problem:
                blocks.append({'cell': cell, 'reason': problem})
                continue
            rows.append(copy.deepcopy(value))
        elif kind == 'declared_missing':
            missing[cell] = value
        else:
            blocks.append({'cell': cell, 'reason': value})
    if blocks:
        return {**_blocked('process_or_integrity_failure', cells=blocks[:50], count=len(blocks)), **base}

    evaluable, not_evaluable = set(), []
    for instance in INSTANCES:
        for dim in DIMENSIONS:
            pair = [(instance, f'factorial_{dim}_{k}', s) for k in ('pareto', 'constraint') for s in seeds]
            gone = [{'cell': c, 'reason': missing[c]} for c in pair if c in missing]
            if gone:
                not_evaluable.append({'instance': instance, 'dimension': dim, 'missing_cells': gone})
            else:
                evaluable.add((instance, dim))
    by_method = {}
    for (inst, method, seed), reason in missing.items():
        by_method.setdefault(method, {}).setdefault(reason, 0)
        by_method[method][reason] += 1
    primary = _family(rows, evaluable, arm='primary', seeds=seeds)
    used = [r for r in rows if r['method'] in FACTOR_METHODS
            and (r['instance'], r['method'].split('_')[1]) in evaluable]
    if used and all(r['dual_reference']['arms']['sensitivity'].get('status') == 'computed' for r in used):
        sensitivity, sens_status = _family(rows, evaluable, arm='sensitivity', seeds=seeds), \
            'computed_descriptive_robustness_check'
    else:
        sensitivity, sens_status = None, 'not_evaluable'
    if ledger != original:
        raise RuntimeError('Input ledger was mutated during analysis')
    return {**base, 'status': 'technical_analysis_not_confirmatory' if evaluable else 'no_evaluable_contrast',
            'reference_binding': {'path': str(ref_path), 'sha256': declared},
            'evaluable_contrasts': len(evaluable), 'not_evaluable_contrasts': not_evaluable,
            'declared_missing_by_method_and_reason': by_method,
            'random_cells_missing': sorted([list(c) for c in missing if c[1] == 'random']),
            'primary_analysis': primary, 'sensitivity_status': sens_status, 'sensitivity_analysis': sensitivity,
            'robustness': 'not_claimable' if sensitivity is None else 'requires_human_review',
            'limitations': [
                'A not-evaluable contrast supports no claim in either direction.',
                'Declared missing cells may be informative (e.g. a method failing to find feasible '
                'solutions); they are reported per method and must be discussed, not ignored.',
                'p = 1 for not-evaluable contrasts keeps m = 12 in Holm (conservative); it is not a test result.',
                'Inputs must come from independently audited runs; synthetic inputs give diagnostics only.',
                'Non-rejection does not establish equivalence.']}
