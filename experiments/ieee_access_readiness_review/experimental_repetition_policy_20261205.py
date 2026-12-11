"""Experimental single-repetition policy (author-approved 2026-12-05; not frozen).

Policy implemented, fail-closed:
- At most ONE repetition per (instance, method, seed) cell: attempts 1 and 2.
- Only after a verifiable TECHNICAL failure of attempt 1, documented by an
  inspection record whose evidence files exist and match their hashes.
- Timeout, no feasible solution, incomplete budget, audit failure or a
  completed run never authorize a repetition here (they need a separate,
  explicit protocol decision; this module refuses them).
- Unknown process or reservation state, or a needed code/protocol change,
  refuses the repetition (stop and review instead).
- The repetition restarts from scratch (no checkpoint) with the SAME seed and
  configuration, in a NEW destination, NEW log directory and NEW claim, linked
  to attempt 1, whose files must stay byte-identical.
- For analysis, the attempt is selected by rule, never by result: attempt 1 if
  it was not repeated; otherwise attempt 2, whatever its outcome.

This module never launches processes and is not integrated into the Job
controllers; it plans, reserves, verifies and selects only.
"""
from __future__ import annotations

import hashlib
import json
import os
import re
from pathlib import Path

TECHNICAL_CAUSES = frozenset({
    'controller_crash', 'host_interruption', 'process_launch_failure',
    'io_error', 'job_containment_unconfirmed'})
NON_REPEATABLE_OUTCOMES = frozenset({
    'timeout', 'no_feasible', 'budget_incomplete', 'audit_failed', 'complete'})
CLAIMS = Path('experiments/ieee_access_readiness_review/canonical_claims_experimental')


def _sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def _config_identity(spec):
    """Configuration without per-attempt locations; must be identical across attempts."""
    return {k: v for k, v in spec.items() if k not in ('output_dir', 'log_dir', 'attempt')}


def snapshot(paths):
    """Hash every file under the given paths (files or directories)."""
    out = {}
    for p in map(Path, paths):
        files = [p] if p.is_file() else sorted(x for x in p.rglob('*') if x.is_file())
        for f in files:
            out[str(f)] = _sha(f)
    return out


def authorize_repetition(attempt1, inspection, *, root):
    """Return (True, reasons=[]) or (False, reasons) for a single repetition.

    `attempt1`: {'attempt': 1, 'outcome': ..., 'spec': {...}, 'preserved': {path: sha}}
    `inspection`: {'cause', 'evidence': {path: sha}, 'process_state',
                   'reservation_state', 'code_or_protocol_change_required',
                   'inspected_by'}
    """
    reasons = []
    root = Path(root)
    if attempt1.get('attempt') != 1:
        reasons.append('only_attempt_1_may_be_repeated')
    outcome = attempt1.get('outcome')
    if outcome in NON_REPEATABLE_OUTCOMES:
        reasons.append(f'outcome_not_repeatable:{outcome}')
    elif outcome != 'technical_failure':
        reasons.append('outcome_not_classified_as_technical_failure')
    if inspection.get('cause') not in TECHNICAL_CAUSES:
        reasons.append('cause_not_in_predeclared_technical_list')
    evidence = inspection.get('evidence') or {}
    if not evidence:
        reasons.append('no_inspection_evidence')
    for path, digest in evidence.items():
        p = root / path
        if not p.is_file():
            reasons.append(f'evidence_missing:{path}')
        elif _sha(p) != digest:
            reasons.append(f'evidence_hash_mismatch:{path}')
    if inspection.get('process_state') != 'no_active_processes_verified':
        reasons.append('process_state_not_verified')
    if inspection.get('reservation_state') != 'inspected_consistent':
        reasons.append('reservation_state_not_verified')
    if inspection.get('code_or_protocol_change_required') is not False:
        reasons.append('code_or_protocol_change_requires_review_not_repetition')
    if not inspection.get('inspected_by'):
        reasons.append('inspector_not_recorded')
    preserved = attempt1.get('preserved') or {}
    if not preserved:
        reasons.append('attempt1_files_not_snapshotted')
    elif snapshot_subset(preserved) != preserved:
        reasons.append('attempt1_files_changed_or_missing')
    return (not reasons), reasons


def snapshot_subset(expected):
    return {p: (_sha(p) if Path(p).is_file() else None) for p in expected}


def plan_repetition(attempt1, *, root, output_dir, log_dir):
    """Same seed/config, new destination and logs; never reuses attempt-1 paths."""
    root = Path(root).resolve(strict=True)
    spec1 = attempt1['spec']
    new_out, new_log = (root / output_dir).resolve(), (root / log_dir).resolve()
    old = [(root / spec1['output_dir']).resolve(), (root / spec1['log_dir']).resolve()]
    for p in (new_out, new_log):
        if not p.is_relative_to(root) or p == root or p.exists():
            raise ValueError('repetition paths must be new and inside the workspace')
        if any(p == o or p.is_relative_to(o) or o.is_relative_to(p) for o in old):
            raise ValueError('repetition paths must be separate from attempt 1')
    if new_out == new_log or new_out.is_relative_to(new_log) or new_log.is_relative_to(new_out):
        raise ValueError('output and log directories must be separate')
    spec2 = dict(spec1, output_dir=output_dir, log_dir=log_dir, attempt=2)
    assert _config_identity(spec2) == _config_identity(spec1)
    return spec2


def reserve_repetition(root, *, campaign_sha256, instance, method, seed, destination, attempt1_claim):
    """Permanent O_EXCL claim for attempt 2, linked to the existing attempt-1 claim.

    A second call for the same cell fails (FileExistsError): at most one repetition.
    """
    root = Path(root).resolve(strict=True)
    if not re.fullmatch(r'[0-9a-f]{64}', campaign_sha256):
        raise ValueError('campaign digest must be lowercase SHA-256')
    first = Path(attempt1_claim)
    if not first.is_file():
        raise ValueError('attempt-1 claim must exist and be preserved')
    target = (root / destination).resolve()
    if not target.is_relative_to(root) or target == root or target.exists():
        raise ValueError('destination must be a new workspace path')
    claims = (root / CLAIMS)
    claims.mkdir(parents=True, exist_ok=True)
    identity = {'campaign_sha256': campaign_sha256, 'instance': instance, 'method': method,
                'seed': seed, 'attempt': 2}
    key = hashlib.sha256(json.dumps(identity, sort_keys=True, separators=(',', ':')).encode()).hexdigest()
    path = claims / f'retry-{key}.claim'
    record = {**identity, 'destination': str(target), 'attempt1_claim': str(first),
              'attempt1_claim_sha256': _sha(first), 'status': 'manual_review_required'}
    fd = os.open(str(path), os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(fd, 'w', encoding='utf-8') as f:
        json.dump(record, f, sort_keys=True)
        f.flush()
        os.fsync(f.fileno())
    return {'status': 'repetition_reserved_not_launched', 'claim': str(path), **record}


def select_attempt(cell_attempts):
    """Rule-based selection for one cell; returns (row or None, reason).

    Each attempt: {'attempt', 'outcome', 'row', 'authorization': {'authorized': bool}
    (attempt 2 only), 'spec', 'preserved'}.
    """
    by_index = {}
    for a in cell_attempts:
        if a.get('attempt') in by_index:
            return None, 'duplicate_attempt_index'
        by_index[a.get('attempt')] = a
    if not by_index or set(by_index) - {1, 2}:
        return None, 'attempts_missing_or_more_than_two'
    if 1 not in by_index:
        return None, 'attempt_1_missing'
    if 2 not in by_index:
        a1 = by_index[1]
        return (a1['row'], 'attempt_1') if a1.get('outcome') == 'complete' else (None, f"attempt_1_{a1.get('outcome')}")
    a1, a2 = by_index[1], by_index[2]
    if not (a2.get('authorization') or {}).get('authorized'):
        return None, 'repetition_without_authorization'
    if _config_identity(a1['spec']) != _config_identity(a2['spec']):
        return None, 'repetition_config_or_seed_differs'
    if snapshot_subset(a1.get('preserved') or {}) != (a1.get('preserved') or {}) or not a1.get('preserved'):
        return None, 'attempt_1_evidence_not_preserved'
    if a1.get('outcome') == 'complete':
        return None, 'completed_attempt_was_repeated'
    if a2.get('outcome') != 'complete':
        return None, f"attempt_2_{a2.get('outcome')}"
    return a2['row'], 'attempt_2_after_authorized_technical_failure'
