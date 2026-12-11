"""Isolated cooperative identity reservation plus Job containment prototype.

Not a campaign launcher: the two reservations are not transactional and
uncooperative processes, environment changes and TOCTOU remain outside scope.
"""
from pathlib import Path

from experiments.ieee_access_readiness_review.experimental_bound_controller import build_checked_command
from experiments.ieee_access_readiness_review.experimental_canonical_reservation import reserve
from experiments.ieee_access_readiness_review.experimental_job_claimed_controller import run_claimed_job
from experiments.ieee_access_readiness_review.protocol_freeze import verify_protocol

EXTRA = (
    'experiments/ieee_access_readiness_review/experimental_canonical_job_controller.py',
    'experiments/ieee_access_readiness_review/experimental_canonical_reservation.py',
    'experiments/ieee_access_readiness_review/experimental_job_claimed_controller.py',
    'experiments/ieee_access_readiness_review/windows_job_pilot/adapter.py',
    'experiments/ieee_access_readiness_review/windows_job_pilot/controller_identity.py',
    'experiments/ieee_access_readiness_review/windows_job_pilot/JobPilot.cs',
    'experiments/ieee_access_readiness_review/windows_job_pilot/launch_logged.ps1',
)


def _extra(root, protocol, digest):
    plan = verify_protocol(root, protocol, expected_sha256=digest)
    missing = [p for p in EXTRA if p not in plan['artifacts']]
    if missing:
        raise ValueError('Protocol omits integrated controller artifacts: ' + ', '.join(missing))


def run_canonical_job(root, *, campaign_sha256, log_dir, timeout_seconds, **spec):
    root = Path(root).resolve(strict=True)
    # Reject invalid protocol before allocating a permanent claim.
    build_checked_command(root, **spec)
    _extra(root, spec['protocol'], spec['protocol_sha256'])
    reservation = reserve(root, campaign_sha256=campaign_sha256,
                          instance=Path(spec['instance_path']).stem,
                          method=spec['method'], seed=spec['seed'],
                          destination=spec['output_dir'])
    # A second permanent destination claim is made by the existing job layer.
    # Failures deliberately retain all claims for manual review.
    _extra(root, spec['protocol'], spec['protocol_sha256'])
    result = run_claimed_job(root, claim_dir=reservation['claim_dir'],
                             log_dir=log_dir, timeout_seconds=timeout_seconds, **spec)
    result['canonical_reservation'] = reservation
    return result
