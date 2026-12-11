"""Experimental attempt recorder v2: EVERY launch attempt leaves a durable record.

v2 (2026-12-05) differs from experimental_attempt_record_20261205.py ONLY in
that `controller` is positional-only, so a forwarded `controller=` keyword
(e.g. for launch_repetition) no longer collides. The v1 file is kept
unchanged because its hash is bound in earlier exploratory protocols.

Wraps an existing controller (`run_master_job`, `run_random_master_job` or
`launch_repetition`) without modifying it. Before the call it creates the
record file exclusively (`status: started`); afterwards it writes a second
exclusive file with the outcome, including when the controller raises
(exception type, message, traceback) or the operator interrupts it
(KeyboardInterrupt is recorded and then re-raised).

The recorded `provisional_outcome` is NOT the policy classification:
`technical_failure` still requires human inspection under
`experimental_repetition_policy_20261205.authorize_repetition`.
Not a campaign supervisor; does not detect processes outside the Job Object.
"""
from __future__ import annotations

import json
import os
import time
import traceback
from datetime import datetime, timezone
from pathlib import Path

PROCESS_STATUS = {
    'completed': 'process_completed_audit_pending',
    'timeout': 'timeout',
    'failed': 'process_failed_inspection_required',
    'containment_unconfirmed': 'containment_unconfirmed_inspection_required',
}


def _now():
    return datetime.now(timezone.utc).isoformat()


def _write_new(path, payload):
    with Path(path).open('x', encoding='utf-8') as f:
        json.dump(payload, f, ensure_ascii=False, indent=2, sort_keys=True, default=str)
        f.flush()
        os.fsync(f.fileno())


def _process_status(result):
    if not isinstance(result, dict):
        return None
    inner = result.get('controller_result', result)
    inner = inner.get('controller', inner) if isinstance(inner, dict) else inner
    return inner.get('status') if isinstance(inner, dict) else None


def recorded_attempt(controller, /, *, attempt_record_dir, identity, **kwargs):
    """Call `controller(**kwargs)` and record start and outcome in a NEW directory.

    `identity` = {'instance', 'method', 'seed', 'attempt', 'protocol_sha256'}.
    Returns the outcome record. Re-raises KeyboardInterrupt/SystemExit after
    recording; other exceptions become a recorded `launch_exception`.
    """
    record_dir = Path(attempt_record_dir)
    record_dir.mkdir(parents=False, exist_ok=False)  # never reuse a record location
    started = {'status': 'started', 'identity': identity, 'started_utc': _now(),
               'controller': getattr(controller, '__qualname__', repr(controller)),
               'note': 'If no outcome.json exists next to this file, the recorder itself '
                       'was killed: inspect processes, claims and partial outputs.'}
    _write_new(record_dir / 'started.json', started)
    t0 = time.monotonic()
    outcome = {'identity': identity, 'started_utc': started['started_utc']}
    try:
        result = controller(**kwargs)
    except (KeyboardInterrupt, SystemExit) as exc:
        outcome.update(provisional_outcome='interrupted_inspection_required',
                       exception_type=type(exc).__name__, exception=str(exc),
                       traceback=traceback.format_exc())
        outcome.update(ended_utc=_now(), recorder_wall_seconds=time.monotonic() - t0)
        _write_new(record_dir / 'outcome.json', outcome)
        raise
    except Exception as exc:  # noqa: BLE001 - every failure must be recorded
        outcome.update(provisional_outcome='launch_exception_inspection_required',
                       exception_type=type(exc).__name__, exception=str(exc),
                       traceback=traceback.format_exc(), controller_result=None)
    else:
        status = _process_status(result)
        outcome.update(provisional_outcome=PROCESS_STATUS.get(status, 'unrecognized_inspection_required'),
                       process_status=status, controller_result=result)
    outcome.update(ended_utc=_now(), recorder_wall_seconds=time.monotonic() - t0,
                   classification_note='Provisional; scientific eligibility needs independent audit, '
                                       'and repetition needs documented inspection.')
    _write_new(record_dir / 'outcome.json', outcome)
    return outcome
