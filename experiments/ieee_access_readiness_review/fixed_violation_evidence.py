"""Extract fixed-weight control evidence with explicit vectors; no inference."""
from pathlib import Path
from experiments.ieee_access_readiness_review.factorial_audited_pipeline import digest, read_bound_json
from experiments.ieee_access_readiness_review.protocol_freeze import verify_protocol
from experiments.ieee_access_readiness_review.dual_reference_diagnostic import inspect_dual_reference
from experiments.ieee_access_readiness_review.audit_controles_a2_20511 import validate
from src.instance_readers.cordeau_reader import read_cordeau_instance

EXPECTED = {
    'factorial_2d_violation_pareto_pesos_fixos': ['distancia', 'violacoes_ponderado'],
    'factorial_5d_violation_pareto_pesos_fixos': ['distancia', 'num_rotas', 'tempo_total', 'violacoes_ponderado', 'tempo_espera'],
}
REQUIRED = ('run_violation_controls_fixed_weights.py', 'violation_fixed_weights_candidate.py',
            'run_violation_controls_refreshed_archive.py', 'run_violation_controls_consistent_cache.py',
            'run_violation_objective_controls.py')


def extract_fixed(entry, *, root, instance_path, instance_hash, budget, protocol, protocol_sha256, sensitivity):
    """Verify local bindings and routes; caller must preserve hashes independently.

    Sensitivity is caller-supplied and must be authenticated independently;
    returned local hashes are not evidence of independent preregistration.
    """
    root = Path(root).resolve(strict=True)
    instance_path = Path(instance_path).resolve(strict=True)
    if not instance_path.is_relative_to(root) or digest(instance_path) != instance_hash:
        raise ValueError('Instance hash mismatch')
    method, seed = entry['method'], entry['seed']
    if method not in EXPECTED:
        raise ValueError('Unexpected fixed-weight method')
    plan = verify_protocol(root, protocol, expected_sha256=protocol_sha256)
    key = instance_path.relative_to(root).as_posix()
    if (plan['instances'] != [instance_path.stem] or plan['seeds'] != [seed] or plan['methods'] != [method]
            or plan['evaluation_budget'] != budget or plan['artifacts'].get(key) != instance_hash):
        raise ValueError('Protocol configuration mismatch')
    for name in REQUIRED:
        path = root / 'experiments/ieee_access_readiness_review' / name
        if plan['artifacts'].get(path.relative_to(root).as_posix()) != digest(path):
            raise ValueError(f'Protocol does not cover required source: {name}')
    result = read_bound_json(entry['result_path'], entry['result_sha256'])
    side = read_bound_json(entry['sidecar_path'], entry['sidecar_sha256'])
    meta = result['metadata']['execution_metadata']
    if (meta['method'] != method or meta['seed'] != seed or meta['max_evaluations'] != budget or
        meta['evaluations'] != budget or meta['termination_reason'] != 'evaluation_budget_reached' or
        meta['decoder_mode'] != 'route_schedule_optimizer' or meta['constraint_dominance'] is not False or
        meta['objectives'] != EXPECTED[method] or not meta['run_fingerprint'] or
        meta['run_fingerprint'] != side['run_fingerprint'] or side['recorded_complete_candidates'] != budget or
        side['definition'] != ['distancia', 'tempo_total', 'tempo_espera'] or
        side['unique_feasible_points'] != len(side['points']) or not side['points']):
        raise ValueError('Control metadata or neutral archive mismatch')
    validate(side, read_cordeau_instance(instance_path))
    dual = inspect_dual_reference([p['objectives'] for p in side['points']],
                                  primary=plan['bounds'][instance_path.stem], sensitivity=sensitivity)
    return {'status': 'audited' if dual['status'] == 'computed' else 'reference_partial_or_blocked',
            'instance': instance_path.stem, 'seed': seed, 'method': method, 'evaluations': budget,
            'representatives_validated': len(side['points']), 'dual_reference': dual,
            'result_sha256': entry['result_sha256'], 'sidecar_sha256': entry['sidecar_sha256'],
            'limitations': ['Caller-supplied hashes are not independent authentication.',
                            'Sensitivity reference is caller-supplied; authenticate it separately.',
                            'Representative route validation does not validate every chromosome.',
                            'Does not check run-output directory, all parameters, or preregistration.']}
