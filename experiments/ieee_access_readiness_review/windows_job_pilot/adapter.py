"""Experimental Windows Job Object wrapper; not an independent supervisor."""
import math
import os
import re
import subprocess
import json
import secrets
from pathlib import Path
from experiments.ieee_access_readiness_review.windows_job_pilot.controller_identity import identity_from_handle

HERE = Path(__file__).resolve().parent
STATUS = re.compile(r'^timedOut=(True|False);active=(\d+);total=(\d+);exit=(\d+)$')


def run_windows_job(command, *, workspace, timeout_seconds, stdout_path, stderr_path, identity_path):
    if os.name != 'nt':
        raise ValueError('Windows Job Object backend requires Windows')
    if not command or any(not isinstance(x, str) or not x for x in command):
        raise ValueError('Command must contain nonempty strings')
    if not Path(command[0]).is_absolute() or not Path(command[0]).is_file():
        raise ValueError('Executable must be an existing absolute path')
    if isinstance(timeout_seconds, bool) or not isinstance(timeout_seconds, (int, float)) or not math.isfinite(timeout_seconds):
        raise ValueError('Timeout must be finite')
    ms = math.ceil(timeout_seconds * 1000)
    if ms <= 0 or ms > 2147483647:
        raise ValueError('Timeout out of supported range')
    root = Path(workspace).resolve(strict=True)
    stdout_path, stderr_path, identity_path = map(lambda p: Path(p).resolve(), (stdout_path, stderr_path, identity_path))
    if (not all(p.is_relative_to(root) for p in (stdout_path, stderr_path, identity_path)) or
            len({stdout_path, stderr_path, identity_path}) != 3):
        raise ValueError('Log and identity paths must be distinct and inside workspace')
    if identity_path.exists():
        raise ValueError('Controller identity file already exists; preserved')
    ready_path = identity_path.with_name('controller_ready.txt')
    if ready_path.exists() or ready_path in (stdout_path, stderr_path, identity_path):
        raise ValueError('Controller confirmation path already exists or conflicts')
    token = secrets.token_hex(32)
    args = ['powershell.exe', '-NoProfile', '-NonInteractive', '-File', str(HERE / 'launch_logged.ps1'),
            '-Exe', command[0], '-CommandLine', subprocess.list2cmdline(command), '-Workspace', str(root),
            '-TimeoutMs', str(ms), '-StdoutPath', str(stdout_path), '-StderrPath', str(stderr_path),
            '-ReadyPath', str(ready_path), '-ReadyToken', token]
    wrapper = subprocess.Popen(args, cwd=root, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True,
                               creationflags=subprocess.CREATE_NO_WINDOW)
    try:
        identity = identity_from_handle(wrapper.pid, wrapper._handle)
        with identity_path.open('x', encoding='utf-8') as f:
            json.dump(identity, f, ensure_ascii=False, allow_nan=False)
            f.write('\n')
            f.flush()
            os.fsync(f.fileno())
        # The wrapper must not launch the scientific process before this acknowledgment.
        with ready_path.open('x', encoding='ascii') as f:
            f.write(token + '\n')
            f.flush()
            os.fsync(f.fileno())
    except (OSError, ValueError):
        # Only the just-created wrapper is terminated; its job containment is not assumed.
        wrapper.kill()
        wrapper.communicate()
        return {'status': 'containment_unconfirmed', 'returncode': None,
                'detail': 'Controller identity could not be recorded; inspect processes and partial logs.'}
    try:
        stdout, stderr = wrapper.communicate(timeout=timeout_seconds + 30)
    except subprocess.TimeoutExpired:
        wrapper.kill()
        wrapper.communicate()
        return {'status': 'containment_unconfirmed', 'returncode': None,
                'detail': 'Job controller exceeded its external timeout; inspect processes and partial logs.'}
    match = STATUS.fullmatch(stdout.strip())
    if wrapper.returncode != 0 or match is None:
        return {'status': 'containment_unconfirmed', 'returncode': None,
                'detail': 'Job controller failed or returned an invalid status; inspect processes and partial logs.'}
    timed_out, active, total, code = match.group(1) == 'True', int(match.group(2)), int(match.group(3)), int(match.group(4))
    if active != 0:
        return {'status': 'containment_unconfirmed', 'returncode': code,
                'detail': f'Job reports {active} active processes; inspect before continuing.'}
    return {'status': 'timeout' if timed_out else ('completed' if code == 0 else 'failed'),
            'returncode': code, 'job_total_processes': total,
            'detail': 'Zero active processes reported inside job; external-service processes not covered.'}
