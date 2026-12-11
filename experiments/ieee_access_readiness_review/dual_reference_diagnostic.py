"""Separate two fixed-reference HV diagnostics without clipping or imputation."""
from experiments.ieee_access_readiness_review.neutral_hypervolume import audit_reference_bounds, hypervolume_3d


def inspect_dual_reference(points, *, primary, sensitivity):
    """Each arm blocks independently if empty or outside its predeclared bounds.

    Caller must authenticate inputs, fix bounds in advance and validate routes.
    This helper does not establish provenance, inference or scientific approval.
    """
    points = list(points)
    arms = {}
    for name, bound in [('primary', primary), ('sensitivity', sensitivity)]:
        audit = audit_reference_bounds(points, bound['lower'], bound['reference'])
        if not points:
            arms[name] = {'status': 'blocked_empty', 'outside_points': 0}
        elif audit['outside_points']:
            arms[name] = {'status': 'blocked_outside', **audit}
        else:
            arms[name] = {'status': 'computed', 'outside_points': 0,
                          'hv': hypervolume_3d(points, bound['lower'], bound['reference'])}
    return {'status': 'computed' if all(x['status'] == 'computed' for x in arms.values()) else 'blocked_or_partial',
            'arms': arms,
            'limitations': ['No clipping or imputation.', 'Caller must verify provenance and routes.',
                            'Values depend on reference choice and are not comparable across instances.']}
