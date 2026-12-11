"""Experimental structural gate; does not calculate or authorize inference.

Input rows MUST already have independent protocol, budget, artifact and route
audits. This module cannot authenticate them or establish statistical validity.
"""
import math

from experiments.ieee_access_readiness_review.campaign_completeness import assess_campaign


def assess_primary_sensitivity(rows, *, instances, seeds, methods, budget):
    """Separate structurally usable primary data from sensitivity coverage.

    Only `blocked_outside` for the secondary arm may be tolerated. A missing,
    malformed, empty or unaudited arm is an error, not an unavailable sensitivity.
    No values are clipped, replaced, or synthesized; no inference is performed.
    """
    original = list(rows)
    normalized = []
    secondary_failures = []
    for source in original:
        row = dict(source)
        if row.get('budget_audit') != 'verified':
            row['status'] = 'invalid_budget_audit'
        dual = row.get('dual_reference')
        arms = dual.get('arms') if isinstance(dual, dict) else None
        primary = arms.get('primary') if isinstance(arms, dict) else None
        secondary = arms.get('sensitivity') if isinstance(arms, dict) else None

        def valid_computed(arm):
            if not isinstance(arm, dict) or arm.get('status') != 'computed' or arm.get('outside_points') != 0:
                return False
            hv = arm.get('hv')
            return type(hv) in (int, float) and math.isfinite(hv) and hv >= 0

        valid_outside = (isinstance(secondary, dict) and secondary.get('status') == 'blocked_outside'
                         and type(secondary.get('outside_points')) is int
                         and secondary['outside_points'] > 0 and 'hv' not in secondary)
        primary_ok = valid_computed(primary)
        secondary_ok = valid_computed(secondary)
        dual_status_ok = isinstance(dual, dict) and dual.get('status') == (
            'computed' if secondary_ok else 'blocked_or_partial')
        if not primary_ok or not (secondary_ok or valid_outside) or not dual_status_ok:
            row['status'] = 'invalid_reference'
        elif valid_outside:
            secondary_failures.append((row.get('instance'), row.get('method'), row.get('seed')))
            # An earlier audited gate sets this status for secondary-only failure.
            if row.get('status') == 'reference_blocked' and row.get('bounds') == 'outside':
                row['status'], row['bounds'] = 'complete', 'inside'
        if row.get('budget_audit') != 'verified':
            row['status'] = 'invalid_budget_audit'
        normalized.append(row)

    gate = assess_campaign(normalized, instances=instances, seeds=seeds, methods=methods, budget=budget)
    ready = gate['status'] == 'structurally_complete_only'
    return {'status': 'primary_structurally_eligible_only' if ready else 'blocked',
            'sensitivity': ('not_evaluable' if secondary_failures else 'structurally_available') if ready else 'blocked',
            'secondary_outside_runs': secondary_failures, 'grid': gate, 'analysis': None,
            'limitations': ['No inference, approval, provenance verification, or protocol freeze.',
                            'Rows and reference bounds must be independently audited and fixed beforehand.',
                            'No imputation or clipping; a partial sensitivity cannot establish robustness.']}
