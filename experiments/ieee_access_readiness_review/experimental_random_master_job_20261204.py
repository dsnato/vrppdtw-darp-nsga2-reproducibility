"""Experimental guarded random-control launcher; never a campaign controller.

Claims persist for manual review. No checkpoint, full environment freeze or
protection against writers outside the cooperative reservation convention.
"""
import json
import math
import os
import sys
from pathlib import Path

from experiments.ieee_access_readiness_review.confirmatory_preflight_guard import R, preflight
from experiments.ieee_access_readiness_review.experimental_canonical_reservation import reserve
from experiments.ieee_access_readiness_review.experimental_master_manifest import verify_binding
from experiments.ieee_access_readiness_review.protocol_freeze import verify_protocol
from experiments.ieee_access_readiness_review.run_simple_controls import control_context
from experiments.ieee_access_readiness_review.windows_job_pilot.adapter import run_windows_job

SUPPORT = (
    'experiments/ieee_access_readiness_review/experimental_random_master_job_20261204.py',
    'experiments/ieee_access_readiness_review/experimental_master_manifest.py',
    'experiments/ieee_access_readiness_review/experimental_canonical_reservation.py',
    'experiments/ieee_access_readiness_review/confirmatory_preflight_guard.py',
    'experiments/ieee_access_readiness_review/protocol_freeze.py',
    'experiments/ieee_access_readiness_review/simple_baseline_controls.py',
    'experiments/ieee_access_readiness_review/neutral_evaluation_archive.py',
    'experiments/ieee_access_readiness_review/control_resume_preflight.py',
    'experiments/ieee_access_readiness_review/resume_manifest_preflight.py',
    'experiments/ieee_access_readiness_review/artifact_integrity_manifest.py',
    'experiments/ieee_access_readiness_review/windows_job_pilot/adapter.py',
    'experiments/ieee_access_readiness_review/windows_job_pilot/controller_identity.py',
    'experiments/ieee_access_readiness_review/windows_job_pilot/JobPilot.cs',
    'experiments/ieee_access_readiness_review/windows_job_pilot/launch_logged.ps1',
)


def checked_command(root, *, master_path, expected_master_sha256, protocol,
                    protocol_sha256, reference_file, instance_path, seed,
                    budget, population, max_attempts, output_dir):
    root = Path(root).resolve(strict=True)
    if any(type(x) is not int or x <= 0 for x in (budget, population, max_attempts)):
        raise ValueError('invalid positive integer parameters')
    if type(seed) is not int or seed < 0:
        raise ValueError('invalid seed')
    instance = (root / instance_path).resolve(strict=True)
    if not instance.is_relative_to(root):
        raise ValueError('instance outside workspace')
    output = (root / output_dir).resolve()
    binding = verify_binding(root, master_path=master_path,
        expected_master_sha256=expected_master_sha256, instance=instance.stem,
        method='random', seed=seed, protocol_path=protocol)
    if binding['protocol_sha256'] != protocol_sha256:
        raise ValueError('protocol digest differs from master')
    _, _, config = control_context(instance, mode='random', seed=seed,
        population=population, evaluations=budget, max_attempts=max_attempts)
    params = {'config': config, 'output_dir': str(output)}
    required = [root / p for p in SUPPORT]
    required += sorted(root.glob('*.py')) + sorted((root / 'src').rglob('*.py'))
    preflight(root, protocol=protocol, protocol_sha256=protocol_sha256,
        reference_file=reference_file, module=R, instance_path=instance,
        method='random', seed=seed, budget=budget, parameters=params,
        required_artifacts=required, output_dir=output)
    plan = verify_protocol(root, protocol, expected_sha256=protocol_sha256)
    if any(p not in plan['artifacts'] for p in SUPPORT):
        raise ValueError('protocol omits launcher support')
    cmd = [sys.executable, '-u', '-m', R, '--instance', str(instance),
        '--output-dir', str(output), '--mode', 'random', '--seed', str(seed),
        '--population', str(population), '--evaluations', str(budget),
        '--max-attempts', str(max_attempts), '--protocol', str(protocol),
        '--protocol-sha256', protocol_sha256]
    return binding, cmd


def run_random_master_job(root, *, log_dir, timeout_seconds, **spec):
    root = Path(root).resolve(strict=True)
    if isinstance(timeout_seconds, bool) or not isinstance(timeout_seconds, (int, float)) or not math.isfinite(timeout_seconds) or not 0 < timeout_seconds <= 1800:
        raise ValueError('timeout must be within (0, 1800]')
    logs = (root / log_dir).resolve()
    output = (root / spec['output_dir']).resolve()
    if not logs.is_relative_to(root) or logs == root or logs.exists() or logs == output or logs.is_relative_to(output) or output.is_relative_to(logs):
        raise ValueError('log directory must be new, separate, within workspace')
    binding, command = checked_command(root, **spec)
    claim = reserve(root, campaign_sha256=binding['campaign_sha256'],
        instance=Path(spec['instance_path']).stem, method='random',
        seed=spec['seed'], destination=spec['output_dir'])
    logs.mkdir()
    binding2, command2 = checked_command(root, **spec)
    if binding != binding2 or command != command2:
        raise ValueError('binding or command changed; inspect preserved claim')
    result = run_windows_job(command2, workspace=root, timeout_seconds=timeout_seconds,
        stdout_path=logs / 'stdout.log', stderr_path=logs / 'stderr.log',
        identity_path=logs / 'controller_identity.json')
    result.update({'claim': claim, 'command': command2,
                   'status_note': 'Process status only; independent audit is required.'})
    with (logs / 'job_result.json').open('x', encoding='utf-8') as stream:
        json.dump(result, stream, ensure_ascii=False, indent=2)
        stream.flush()
        os.fsync(stream.fileno())
    return result
