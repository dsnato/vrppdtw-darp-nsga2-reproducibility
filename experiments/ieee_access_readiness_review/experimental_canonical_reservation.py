"""Cooperative reservations for experiments; never launches a process.

Claims persist on success and failure. Only participants using this exact
workspace, directory and convention coordinate; not a security boundary.
"""
import hashlib
import json
import os
import re
from pathlib import Path

CLAIMS = Path('experiments/ieee_access_readiness_review/canonical_claims_experimental')


def reserve(workspace, *, campaign_sha256, instance, method, seed, destination):
    root = Path(workspace).resolve(strict=True)
    if not re.fullmatch(r'[0-9a-f]{64}', campaign_sha256):
        raise ValueError('campaign digest must be lowercase SHA-256')
    if not re.fullmatch(r'[A-Za-z0-9_-]+', instance) or not re.fullmatch(r'[A-Za-z0-9_-]+', method):
        raise ValueError('invalid instance or method')
    if type(seed) is not int or seed < 0:
        raise ValueError('invalid seed')
    target = (root / destination).resolve()
    if not target.is_relative_to(root) or target == root or target.exists():
        raise ValueError('destination must be a new workspace path')
    claims = root / CLAIMS
    claims.mkdir(parents=True, exist_ok=True)
    claims = claims.resolve(strict=True)
    if not claims.is_relative_to(root):
        raise ValueError('claim directory escapes workspace')
    identity = {'campaign_sha256': campaign_sha256, 'instance': instance,
                'method': method, 'seed': seed}
    normalized = json.dumps(identity, sort_keys=True, separators=(',', ':'))
    key_identity = hashlib.sha256(normalized.encode('utf-8')).hexdigest()
    key_target = hashlib.sha256(os.path.normcase(str(target)).encode('utf-8')).hexdigest()
    evidence = {**identity, 'destination': str(target), 'status': 'manual_review_required'}
    # Ordered, permanent claims: if the second creation fails the first remains.
    # This intentionally fails closed and needs manual review; it is not atomic
    # as a pair, and it is not a transactional scheduler.
    for kind, key in (('run', key_identity), ('destination', key_target)):
        path = claims / f'{kind}-{key}.claim'
        fd = os.open(str(path), os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        with os.fdopen(fd, 'w', encoding='utf-8') as f:
            json.dump(evidence, f, sort_keys=True)
            f.flush()
            os.fsync(f.fileno())
    return {'status': 'reserved_not_launched', 'identity': identity,
            'destination': str(target), 'claim_dir': str(claims)}
