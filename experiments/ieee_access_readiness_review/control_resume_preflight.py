"""Read-only reuse gate for complete random-control artifacts; not a checkpoint."""
import hashlib
import json
import math
from pathlib import Path
from experiments.ieee_access_readiness_review.resume_manifest_preflight import verify_resume_preflight


def verify_complete_random_control(root, output_dir, *, manifest, manifest_sha256, expected_config,
                                   expected_sources=None):
    root = Path(root).resolve(strict=True)
    folder = Path(output_dir).resolve(strict=True)
    if not folder.is_relative_to(root):
        raise ValueError('Output directory outside workspace')
    started, result, sidecar = (folder / x for x in ('started.json', 'result.json', 'neutral_evaluated.json'))
    if (folder / 'failed.json').exists() or not all(p.is_file() for p in (started, result, sidecar)):
        raise ValueError('Incomplete or failed control; preserve artifacts')
    # Validate trusted manifest before trusting the file contents used below.
    verify_resume_preflight(root, manifest, expected_manifest_sha256=manifest_sha256,
                            required_paths=[started, result, sidecar])
    start = json.loads(started.read_text(encoding='utf-8'))
    data = json.loads(result.read_text(encoding='utf-8'))
    side = json.loads(sidecar.read_text(encoding='utf-8'))
    config = start['config']
    if config != expected_config or data.get('config') != config or config.get('mode') != 'random':
        raise ValueError('Control configuration mismatch')
    sources = start['input_sha256']
    if expected_sources is not None and sources != expected_sources:
        raise ValueError('Control input or code sources mismatch')
    verify_resume_preflight(root, manifest, expected_manifest_sha256=manifest_sha256,
                            required_paths=[started, result, sidecar, *sources])
    for name, digest in sources.items():
        path = (root / name).resolve(strict=True)
        if not path.is_relative_to(root) or hashlib.sha256(path.read_bytes()).hexdigest() != digest:
            raise ValueError(f'Input or code mismatch: {name}')
    fingerprint = hashlib.sha256(json.dumps({'config': config, 'hashes': sources}, sort_keys=True).encode()).hexdigest()
    metrics = data['metrics']
    if (start.get('fingerprint') != fingerprint or data.get('fingerprint') != fingerprint
            or side.get('run_fingerprint') != fingerprint
            or data.get('sidecar_sha256') != hashlib.sha256(sidecar.read_bytes()).hexdigest()
            or metrics.get('status') != 'evaluation_budget_reached'
            or metrics.get('evaluations') != config['max_evaluations']
            or metrics.get('recorded_candidates') != side.get('recorded_complete_candidates')
            or side.get('unique_feasible_points') != len(side['points'])
            or side.get('definition') != ['distancia', 'tempo_total', 'tempo_espera']):
        raise ValueError('Control result or sidecar inconsistent')
    if any(not math.isfinite(data[k]) or data[k] < 0 for k in ('wall_seconds', 'cpu_seconds')):
        raise ValueError('Invalid timing')
    return {'status': 'complete_verified_artifacts_only', 'evaluations': metrics['evaluations'],
            'representatives': len(side['points']), 'fingerprint': fingerprint,
            'limitations': ['Not a checkpoint; no route validation.',
                            'Manifest must be independently trusted; verification is not atomic.',
                            'Only listed dependencies and recorded environment are covered.']}
