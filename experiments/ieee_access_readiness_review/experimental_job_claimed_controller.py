"""Experimental single-run Job Object launcher; not a campaign supervisor."""
import hashlib
import json
import math
import os
from pathlib import Path

from experiments.ieee_access_readiness_review.experimental_bound_controller import build_checked_command
from experiments.ieee_access_readiness_review.windows_job_pilot.adapter import run_windows_job


def run_claimed_job(root, *, claim_dir, log_dir, timeout_seconds, **spec):
    root = Path(root).resolve(strict=True)
    claims = Path(claim_dir).resolve(strict=True)
    logs = (root / log_dir).resolve()
    destination = (root / spec['output_dir']).resolve()
    if not claims.is_dir() or not claims.is_relative_to(root):
        raise ValueError('claim directory must exist within workspace')
    if not logs.is_relative_to(root) or logs == root or logs.exists():
        raise ValueError('log directory must be new and inside workspace')
    if not destination.is_relative_to(root) or destination == root:
        raise ValueError('destination outside workspace')
    if claims == destination or claims.is_relative_to(destination) or logs == destination or logs.is_relative_to(destination) or destination.is_relative_to(logs):
        raise ValueError('log and claim directories must be separate from output')
    if isinstance(timeout_seconds, bool) or not isinstance(timeout_seconds, (int, float)) or not math.isfinite(timeout_seconds) or not 0 < timeout_seconds <= 1800:
        raise ValueError('timeout must be within (0, 1800]')
    original = build_checked_command(root, **spec)
    key = hashlib.sha256(os.path.normcase(str(destination)).encode('utf-8')).hexdigest()
    claim = claims / (key + '.claim')
    fd = os.open(str(claim), os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(fd, 'w', encoding='utf-8') as f:
        json.dump({'destination': str(destination), 'protocol_sha256': spec['protocol_sha256'],
                   'status': 'manual_review_required'}, f)
        f.flush()
        os.fsync(f.fileno())
    logs.mkdir()  # no reuse, including failed attempts; claim remains in place
    checked = build_checked_command(root, **spec)
    if original != checked:
        raise ValueError('command changed between preflight checks')
    result = run_windows_job(checked, workspace=root, timeout_seconds=timeout_seconds,
                             stdout_path=logs / 'stdout.log', stderr_path=logs / 'stderr.log',
                             identity_path=logs / 'controller_identity.json')
    result['claim'] = str(claim)
    result['logs'] = str(logs)
    with (logs / 'job_result.json').open('x', encoding='utf-8') as f:
        json.dump(result, f, indent=2, ensure_ascii=False)
        f.flush()
        os.fsync(f.fileno())
    return result
