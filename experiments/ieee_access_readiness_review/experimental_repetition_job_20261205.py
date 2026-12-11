"""Experimental launcher for ONE authorized repetition through the existing controllers.

Does not modify the factorial (`run_master_job`) or random
(`run_random_master_job`) controllers. Because the master manifest binds one
protocol per (instance, method, seed) and the protocol binds the output
directory, attempt 2 needs:

- a new protocol identical to attempt 1 except `output_dir` (verified here);
- a one-run repetition master whose `campaign_id` names the original master
  hash and cell (created exclusively; it is a local link, not an anchor);
- the permanent `retry-` claim from `reserve_repetition`, keyed by the ORIGINAL
  campaign hash, so a second repetition of the same cell is refused.

Not a campaign supervisor; TOCTOU, external processes and absence of
checkpoint remain as documented elsewhere.
"""
from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path

from experiments.ieee_access_readiness_review.experimental_master_manifest import verify_binding
from experiments.ieee_access_readiness_review.experimental_repetition_policy_20261205 import (
    authorize_repetition, reserve_repetition,
)
from experiments.ieee_access_readiness_review.protocol_freeze import verify_protocol

SUPPORT = (
    'experiments/ieee_access_readiness_review/experimental_repetition_job_20261205.py',
    'experiments/ieee_access_readiness_review/experimental_repetition_policy_20261205.py',
)


def _sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def _write_new(path, payload):
    with Path(path).open('x', encoding='utf-8') as f:
        json.dump(payload, f, ensure_ascii=False, indent=2, sort_keys=True)
        f.flush()
        os.fsync(f.fileno())
    return _sha(path)


def _output_dir(params):
    return params['output_dir']


def check_same_protocol_except_output(root, protocol1, sha1, protocol2, sha2):
    """Both protocols verified on disk; only parameters.output_dir may differ."""
    p1 = verify_protocol(root, protocol1, expected_sha256=sha1)
    p2 = verify_protocol(root, protocol2, expected_sha256=sha2)
    if sha1 == sha2 or _output_dir(p1['parameters']) == _output_dir(p2['parameters']):
        raise ValueError('repetition must use a distinct output directory')
    a, b = json.loads(json.dumps(p1)), json.loads(json.dumps(p2))
    a['parameters'].pop('output_dir')
    b['parameters'].pop('output_dir')
    if a != b:
        raise ValueError('repetition protocol differs beyond output_dir')
    if any(s not in p1['artifacts'] for s in SUPPORT):
        raise ValueError('protocol omits repetition launcher/policy artifacts')
    if len(p1['seeds']) != 1 or len(p1['methods']) != 1 or len(p1['instances']) != 1:
        raise ValueError('protocol must describe exactly one run')
    return p1, p2


def launch_repetition(root, *, controller, master_path, master_sha256, protocol1, protocol1_sha256,
                      protocol2, protocol2_sha256, attempt1, inspection, attempt1_claim,
                      record_dir, log_dir, timeout_seconds, controller_kwargs):
    """Verify everything, reserve the single repetition, then call `controller`.

    `controller` is `run_master_job` (factorial) or `run_random_master_job`.
    `controller_kwargs` are the per-kind arguments WITHOUT master/protocol/log
    fields; `output_dir` must equal protocol 2's output directory.
    """
    root = Path(root).resolve(strict=True)
    record = (root / record_dir).resolve()
    if not record.is_relative_to(root) or record.exists():
        raise ValueError('record directory must be new and inside workspace')
    p1, p2 = check_same_protocol_except_output(root, protocol1, protocol1_sha256, protocol2, protocol2_sha256)
    instance, method, seed = p1['instances'][0], p1['methods'][0], p1['seeds'][0]
    binding = verify_binding(root, master_path=master_path, expected_master_sha256=master_sha256,
                             instance=instance, method=method, seed=seed, protocol_path=protocol1)
    spec = attempt1.get('spec') or {}
    if (spec.get('instance'), spec.get('method'), spec.get('seed')) != (instance, method, seed):
        raise ValueError('attempt-1 record does not match the bound run')
    if spec.get('protocol_sha256') != protocol1_sha256:
        raise ValueError('attempt-1 record names another protocol')
    if (root / controller_kwargs['output_dir']).resolve() != Path(_output_dir(p2['parameters'])).resolve():
        raise ValueError('controller output differs from repetition protocol')
    ok, reasons = authorize_repetition(attempt1, inspection, root=root)
    if not ok:
        raise PermissionError('repetition not authorized: ' + ', '.join(reasons))

    # Permanent single-repetition claim FIRST: a second repetition fails here
    # before any new file or process is created.
    claim = reserve_repetition(root, campaign_sha256=master_sha256, instance=instance, method=method,
                               seed=seed, destination=controller_kwargs['output_dir'],
                               attempt1_claim=attempt1_claim)
    record.mkdir(parents=True)
    rep_master = record / 'repetition_master.json'
    rep_master_sha = _write_new(rep_master, {
        'schema': 1,
        'campaign_id': f"repetition-of:{master_sha256}:{instance}:{method}:{seed}:attempt-2",
        'runs': [{'instance': instance, 'method': method, 'seed': seed,
                  'protocol_sha256': protocol2_sha256}]})
    link = {'original_master_sha256': master_sha256, 'original_campaign_id': binding['campaign_id'],
            'attempt1_protocol_sha256': protocol1_sha256, 'attempt2_protocol_sha256': protocol2_sha256,
            'repetition_master_sha256': rep_master_sha, 'authorization_reasons': reasons,
            'inspection': inspection, 'attempt1_preserved': attempt1['preserved'],
            'note': 'Local link only; no checkpoint; restart from scratch with same seed/config.'}
    _write_new(record / 'repetition_link.json', link)
    result = controller(root, master_path=rep_master, expected_master_sha256=rep_master_sha,
                        protocol=protocol2, protocol_sha256=protocol2_sha256, log_dir=log_dir,
                        timeout_seconds=timeout_seconds, **controller_kwargs)
    _write_new(record / 'repetition_result.json', {'retry_claim': claim, 'controller_result': result})
    return {'retry_claim': claim, 'controller_result': result, 'record_dir': str(record),
            'repetition_master_sha256': rep_master_sha}
