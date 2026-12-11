"""Experimental evidence adapters: caller supplies independently trusted hashes.

No artifact is created or changed here. A verified manifest made after a run does
not prove prospective registration or authenticity of prior data.
"""
import json
from pathlib import Path
from experiments.ieee_access_readiness_review.protocol_freeze import verify_protocol
from experiments.ieee_access_readiness_review.resume_manifest_preflight import verify_resume_preflight
from experiments.ieee_access_readiness_review.factorial_audited_pipeline import extract_factorial, digest
from experiments.ieee_access_readiness_review.control_resume_preflight import verify_complete_random_control
from experiments.ieee_access_readiness_review.audit_controles_a2_20511 import validate
from experiments.ieee_access_readiness_review.neutral_hypervolume import audit_reference_bounds, hypervolume_3d
from src.instance_readers.cordeau_reader import read_cordeau_instance


def extract_evidence(root, *, kind, instance_path, method, seed, budget, protocol, protocol_sha256,
                     manifest, manifest_sha256, result_path, sidecar_path, started_path=None):
    """Return a conservative row; absence/failure does not become a zero score."""
    root = Path(root).resolve(strict=True)
    instance_path, result_path, sidecar_path = map(Path, (instance_path, result_path, sidecar_path))
    base = {'instance': instance_path.stem, 'method': method, 'seed': seed,
            'status': 'invalid', 'evaluations': None, 'artifact_audit': 'unverified',
            'route_audit': 'unverified', 'bounds': 'unverified', 'wall_seconds': None, 'cpu_seconds': None}
    if kind not in ('factorial', 'random'):
        raise ValueError('Unexpected kind')
    if kind == 'random' and started_path is None:
        raise ValueError('Random control requires a started path')
    started_path = Path(started_path) if started_path is not None else None
    if started_path is not None and (started_path.parent / 'failed.json').exists():
        return {**base, 'status': 'failed', 'reason': 'failure_marker'}
    if not result_path.exists() and not sidecar_path.exists() and (started_path is None or not started_path.exists()):
        return {**base, 'status': 'missing', 'reason': 'no_artifacts'}
    required = [instance_path, result_path, sidecar_path, *([started_path] if started_path else [])]
    if not all(p.is_file() for p in required):
        return {**base, 'status': 'incomplete', 'reason': 'missing_artifact'}
    try:
        plan = verify_protocol(root, protocol, expected_sha256=protocol_sha256)
        expected_method = 'random' if kind == 'random' else method
        if (base['instance'] not in plan['instances'] or seed not in plan['seeds'] or
            expected_method not in plan['methods'] or plan['evaluation_budget'] != budget):
            raise ValueError('Protocol configuration mismatch')
        verify_resume_preflight(root, manifest, expected_manifest_sha256=manifest_sha256, required_paths=required)
        instance_key = instance_path.resolve().relative_to(root).as_posix()
        if plan['artifacts'].get(instance_key) != digest(instance_path):
            raise ValueError('Instance not bound to protocol')
        raw = json.loads(result_path.read_text(encoding='utf-8'))
        side = json.loads(sidecar_path.read_text(encoding='utf-8'))
        if kind == 'factorial':
            meta = raw['metadata']['execution_metadata']
            evaluations = meta['evaluations']
            wall, cpu = meta['runtime_seconds'], meta['cpu_seconds']
            if (meta.get('method') != method or meta.get('seed') != seed or
                meta.get('max_evaluations') != budget or not meta.get('run_fingerprint') or
                meta.get('run_fingerprint') != side.get('run_fingerprint')):
                raise ValueError('Factorial metadata mismatch')
        else:
            meta = raw['metrics']
            evaluations = meta['evaluations']
            wall, cpu = raw['wall_seconds'], raw['cpu_seconds']
            started = json.loads(started_path.read_text(encoding='utf-8'))
            sources = started['input_sha256']
            if not any((root / name).resolve() == instance_path.resolve() and value == digest(instance_path)
                       for name, value in sources.items()):
                raise ValueError('Control instance mismatch')
        base.update(evaluations=evaluations, wall_seconds=wall, cpu_seconds=cpu)
        if evaluations != budget:
            return {**base, 'status': 'incomplete', 'reason': 'budget_mismatch'}
        if kind == 'random' and meta['status'] != 'evaluation_budget_reached':
            return {**base, 'status': 'incomplete', 'reason': 'termination_status'}
        if kind == 'random':
            verify_complete_random_control(root, started_path.parent, manifest=manifest,
                manifest_sha256=manifest_sha256, expected_config=plan['parameters']['config'])
        if (side.get('definition') != ['distancia', 'tempo_total', 'tempo_espera'] or
                side.get('unique_feasible_points') != len(side['points'])):
            raise ValueError('Sidecar metadata mismatch')
        if not side['points']:
            return {**base, 'status': 'no_feasible', 'reason': 'empty_feasible_set'}
        bound = plan['bounds'][base['instance']]
        points = [point['objectives'] for point in side['points']]
        check = audit_reference_bounds(points, bound['lower'], bound['reference'])
        if check['outside_points']:
            return {**base, 'status': 'out_of_bounds', 'bounds': 'outside', 'reason': 'reference_exceeded',
                    'outside_points': check['outside_points']}
        if kind == 'factorial':
            entry = {'instance': base['instance'], 'method': method, 'seed': seed,
                     'result_path': str(result_path), 'result_sha256': digest(result_path),
                     'sidecar_path': str(sidecar_path), 'sidecar_sha256': digest(sidecar_path),
                     'expected_objectives': ['distancia', 'inconveniencia_passageiro', 'num_rotas', 'tempo_total', 'tempo_espera']}
            validated = extract_factorial(entry, instance_path=instance_path, instance_hash=plan['artifacts'][instance_key],
                                          lower=bound['lower'], reference=bound['reference'], budget=budget)
            hv = validated['value']
        else:
            validate(side, read_cordeau_instance(instance_path))
            hv = hypervolume_3d(points, bound['lower'], bound['reference'])
        return {**base, 'status': 'complete', 'artifact_audit': 'verified', 'route_audit': 'verified',
                'bounds': 'inside', 'representatives': len(points), 'manifest_sha256': manifest_sha256,
                'protocol_sha256': protocol_sha256, 'neutral_hv': hv}
    except (OSError, ValueError, KeyError, TypeError, json.JSONDecodeError) as exc:
        return {**base, 'status': 'invalid', 'reason': f'{type(exc).__name__}: {exc}'}
