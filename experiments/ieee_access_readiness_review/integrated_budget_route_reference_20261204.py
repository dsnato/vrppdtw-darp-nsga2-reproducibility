"""Retrospective structural check; no runners or statistical inference."""
from pathlib import Path

from experiments.ieee_access_readiness_review.budget_gate_experimental_20261204 import verify_budget
from experiments.ieee_access_readiness_review.mixed_controls_grid import process_mixed_grid
from experiments.ieee_access_readiness_review.factorial_audited_pipeline import digest


def inspect_block(root, specs, *, instances, seeds, budget, references, references_sha256):
    specs = list(specs)
    if not specs:
        raise ValueError('empty block')
    keys = [(Path(s['instance_path']).stem, s['method'], s['seed']) for s in specs]
    if len(keys) != len(set(keys)):
        raise ValueError('duplicate identity')
    budget_checks, eligible = {}, []
    for key, spec in zip(keys, specs):
        try:
            args = {name: spec[name] for name in ('method', 'seed', 'result_path', 'sidecar_path')}
            args['budget'] = budget
            if spec['method'] != 'random':
                log = Path(spec['execution_log_path']).resolve(strict=True)
                if not log.is_relative_to(Path(root).resolve(strict=True)):
                    raise ValueError('execution log outside workspace')
                if digest(log) != spec['execution_log_sha256']:
                    raise ValueError('execution log hash mismatch')
                args['execution_log_path'] = spec['execution_log_path']
            budget_checks[key] = verify_budget(**args)
            if spec['method'] != 'random' and digest(log) != spec['execution_log_sha256']:
                raise ValueError('execution log changed during budget check')
            eligible.append(spec)
        except (OSError, ValueError, KeyError, TypeError) as exc:
            budget_checks[key] = {'status': 'budget_blocked', 'reason': f'{type(exc).__name__}: {exc}'}
    technical = process_mixed_grid(root, eligible, instances=instances, seeds=seeds,
                                   budget=budget, references=references,
                                   references_sha256=references_sha256)
    by_key = {(r['instance'], r['method'], r['seed']): r for r in technical['rows']}
    rows = []
    for key in keys:
        budget_result = budget_checks[key]
        technical_result = by_key.get(key)
        row = {'instance': key[0], 'method': key[1], 'seed': key[2],
               'budget': budget_result, 'technical': technical_result}
        row['status'] = ('individual_checks_passed' if technical_result is not None
                         and technical_result['status'] == 'complete' else 'blocked')
        rows.append(row)
    return {'status': 'block_checks_only', 'rows': rows, 'global_grid_status': technical['status'],
            'analysis': None, 'limitations': [
                'No statistical inference or declaration of a complete campaign.',
                'Budget counters use the same instrumentation as recorded candidates.',
                'Route audit covers representatives, not all evaluated candidates.',
                'Caller-supplied hashes do not prove independent preservation.',
                'Not integrated into a runner or real-time launch controller.']}
