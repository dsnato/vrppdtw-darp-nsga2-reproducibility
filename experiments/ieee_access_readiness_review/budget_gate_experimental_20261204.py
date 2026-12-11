"""Read-only, fail-closed budget consistency gate; not a route or protocol audit."""
import hashlib
import json
from pathlib import Path

FACTORIAL = {f'factorial_{dim}_{rule}' for dim in ('2d', '5d') for rule in ('pareto', 'constraint')}


def _int(value, name):
    if type(value) is not int or value < 0:
        raise ValueError(f'invalid {name}')
    return value


def verify_budget(*, method, budget, seed, result_path, sidecar_path, execution_log_path=None):
    """Check saved counters and operator settings; caller must separately audit identity and routes."""
    if method not in FACTORIAL | {'random'} or _int(budget, 'budget') == 0:
        raise ValueError('unsupported method or budget')
    _int(seed, 'seed')
    raw = Path(sidecar_path).read_bytes()
    side = json.loads(raw)
    result = json.loads(Path(result_path).read_text(encoding='utf-8'))
    recorded = _int(side['recorded_complete_candidates'], 'recorded_complete_candidates')
    if method == 'random':
        c, m = result['config'], result['metrics']
        if c['mode'] != 'random' or c['seed'] != seed or c['max_evaluations'] != budget:
            raise ValueError('random configuration mismatch')
        if any(c[k] != 0 for k in ('local_search', 'alns', 'ppdd')):
            raise ValueError('random operators enabled')
        if m['status'] != 'evaluation_budget_reached':
            raise ValueError('random budget not reached')
        attempts = _int(m['attempts'], 'attempts')
        hits = _int(m['cache_hits'], 'cache_hits')
        count = _int(m['evaluations'], 'evaluations')
        if attempts != hits + count or m['recorded_candidates'] != recorded:
            raise ValueError('random counters inconsistent')
        if result['sidecar_sha256'] != hashlib.sha256(raw).hexdigest():
            raise ValueError('sidecar hash mismatch')
        fingerprint = result['fingerprint']
    else:
        if execution_log_path is None:
            raise ValueError('factorial execution log required')
        e = result['metadata']['execution_metadata']
        params = json.loads(Path(execution_log_path).read_text(encoding='utf-8'))['parameters']
        if e['method'] != method or e['seed'] != seed or e['max_evaluations'] != budget or params['seed'] != seed:
            raise ValueError('factorial configuration mismatch')
        if any(params[k] != 0 for k in ('prob_local_search', 'prob_alns', 'prob_ppdd')):
            raise ValueError('factorial operators enabled')
        if e['ppdd_attempted'] != 0 or e['ppdd_evaluated_candidates'] != 0:
            raise ValueError('PPDD activity observed')
        if e['termination_reason'] != 'evaluation_budget_reached':
            raise ValueError('factorial budget not reached')
        count = _int(e['evaluations'], 'evaluations')
        fingerprint = e['run_fingerprint']
    if not isinstance(fingerprint, str) or not fingerprint or side['run_fingerprint'] != fingerprint:
        raise ValueError('fingerprint mismatch')
    if count != budget or recorded != budget:
        raise ValueError('budget or candidate count mismatch')
    return {'status': 'budget_record_consistent_only', 'method': method, 'seed': seed,
            'evaluations': count, 'recorded_complete_candidates': recorded,
            'limitations': ['Same instrumentation; not independent proof of evaluations.',
                            'Does not audit routes, source hashes, environment or hypervolume.',
                            'Factorial general cache hits are not recorded by this gate.']}
