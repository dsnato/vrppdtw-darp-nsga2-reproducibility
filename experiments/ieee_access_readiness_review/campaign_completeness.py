"""Structural campaign completeness gate; does not authenticate input rows."""
import math


def assess_campaign(rows, *, instances, seeds, methods, budget):
    instances, seeds, methods = list(instances), list(seeds), list(methods)
    for label, seq in [('instances', instances), ('seeds', seeds), ('methods', methods)]:
        if not seq or len(seq) != len(set(seq)):
            raise ValueError(f'{label} must be nonempty and unique')
    if type(budget) is not int or budget <= 0:
        raise ValueError('budget must be a positive integer')
    if any(not isinstance(x, str) or not x for x in instances + methods):
        raise ValueError('instance and method names must be nonempty strings')
    if any(type(seed) is not int or seed < 0 for seed in seeds):
        raise ValueError('seeds must be nonnegative integers')
    expected = {(instance, method, seed) for instance in instances for method in methods for seed in seeds}
    found = {}
    for row in rows:
        key = (row['instance'], row['method'], row['seed'])
        if key not in expected:
            raise ValueError(f'Unexpected run: {key}')
        if key in found:
            raise ValueError(f'Duplicate run: {key}')
        found[key] = row
    issues = []
    for key in sorted(expected):
        row = found.get(key)
        if row is None:
            issues.append({'key': key, 'reason': 'missing'})
            continue
        if row.get('status') != 'complete':
            issues.append({'key': key, 'reason': 'not_complete'})
        if type(row.get('evaluations')) is not int or row['evaluations'] != budget:
            issues.append({'key': key, 'reason': 'budget_mismatch'})
        if row.get('artifact_audit') != 'verified':
            issues.append({'key': key, 'reason': 'artifact_audit_not_verified'})
        if row.get('route_audit') != 'verified':
            issues.append({'key': key, 'reason': 'route_audit_not_verified'})
        if row.get('bounds') != 'inside':
            issues.append({'key': key, 'reason': 'bounds_not_inside'})
        for metric in ('wall_seconds', 'cpu_seconds'):
            value = row.get(metric)
            if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value) or value < 0:
                issues.append({'key': key, 'reason': f'invalid_{metric}'})
    return {'status': 'blocked' if issues else 'structurally_complete_only',
            'expected_runs': len(expected), 'observed_runs': len(found), 'issues': issues,
            'limitations': ['Input rows must come from independently verified provenance and route audits.',
                            'Does not freeze a protocol or prove statistical validity, independence or fairness.',
                            'Equal evaluation counts do not imply equal computation time.']}
