"""Experimental manifest-bound launcher; not a confirmatory campaign runner.

The expected digest must come from a separately preserved source. This wrapper
does not authenticate the anchor, freeze files, or eliminate TOCTOU races.
"""
from pathlib import Path

from experiments.ieee_access_readiness_review.experimental_master_manifest import verify_binding
from experiments.ieee_access_readiness_review.experimental_canonical_job_controller import run_canonical_job
from experiments.ieee_access_readiness_review.protocol_freeze import verify_protocol

REQUIRED = (
    'experiments/ieee_access_readiness_review/experimental_master_job_controller.py',
    'experiments/ieee_access_readiness_review/experimental_master_manifest.py',
)


def run_master_job(root, *, master_path, expected_master_sha256, log_dir,
                   timeout_seconds, **spec):
    """Verify binding before the inner controller allocates its reservations."""
    root = Path(root).resolve(strict=True)
    binding = verify_binding(root, master_path=master_path,
        expected_master_sha256=expected_master_sha256,
        instance=Path(spec['instance_path']).stem, method=spec['method'],
        seed=spec['seed'], protocol_path=spec['protocol'])
    if spec['protocol_sha256'] != binding['protocol_sha256']:
        raise ValueError('runner protocol digest differs from manifest binding')
    plan = verify_protocol(root, spec['protocol'], expected_sha256=spec['protocol_sha256'])
    if any(path not in plan['artifacts'] for path in REQUIRED):
        raise ValueError('protocol omits master controller or verifier')
    # Recheck immediately before entry; inner controller separately validates
    # its preflight before reservation. This does not freeze either file.
    checked = verify_binding(root, master_path=master_path,
        expected_master_sha256=expected_master_sha256,
        instance=Path(spec['instance_path']).stem, method=spec['method'],
        seed=spec['seed'], protocol_path=spec['protocol'])
    if binding != checked:
        raise ValueError('manifest binding changed')
    result = run_canonical_job(root, campaign_sha256=binding['campaign_sha256'],
        log_dir=log_dir, timeout_seconds=timeout_seconds, **spec)
    return {'manifest_binding': binding, 'controller': result}
