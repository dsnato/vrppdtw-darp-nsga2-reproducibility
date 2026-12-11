"""Read-only experimental binding of a run to an anchored master manifest.

No execution, reservations, or independent timestamp/authorship are provided.
The caller must obtain the expected digest from a separately preserved source.
"""
import hashlib
import json
import re
from pathlib import Path


def _unique_object(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError('duplicate JSON key')
        result[key] = value
    return result


def _digest(value):
    if not isinstance(value, str) or re.fullmatch(r'[0-9a-f]{64}', value) is None:
        raise ValueError('expected lowercase SHA-256')
    return value


def _file(root, value):
    path = (root / value).resolve(strict=True)
    if not path.is_relative_to(root) or not path.is_file():
        raise ValueError('file outside workspace or not a file')
    return path


def verify_binding(root, *, master_path, expected_master_sha256, instance,
                   method, seed, protocol_path):
    """Validate manifest digest, unique identity and actual protocol bytes.

    Identity is (instance, method, seed). Only schema 1 and exact fields are
    accepted to prevent silently ignored settings. Paths stay inside root.
    """
    root = Path(root).resolve(strict=True)
    expected = _digest(expected_master_sha256)
    master = _file(root, master_path)
    content = master.read_bytes()
    actual = hashlib.sha256(content).hexdigest()
    if actual != expected:
        raise ValueError('master digest mismatch')
    plan = json.loads(content.decode('utf-8'), object_pairs_hook=_unique_object)
    if not isinstance(plan, dict) or set(plan) != {'schema', 'campaign_id', 'runs'}:
        raise ValueError('invalid manifest fields')
    if type(plan['schema']) is not int or plan['schema'] != 1:
        raise ValueError('invalid manifest schema')
    if not isinstance(plan['campaign_id'], str) or not plan['campaign_id'].strip():
        raise ValueError('missing campaign identifier')
    if not isinstance(plan['runs'], list) or not plan['runs']:
        raise ValueError('empty run list')
    identities = {}
    for run in plan['runs']:
        if not isinstance(run, dict) or set(run) != {'instance', 'method', 'seed', 'protocol_sha256'}:
            raise ValueError('invalid run fields')
        if any(not isinstance(run[k], str) or not run[k].strip() for k in ('instance', 'method')):
            raise ValueError('invalid run identity')
        if type(run['seed']) is not int or run['seed'] < 0:
            raise ValueError('invalid seed')
        key = (run['instance'], run['method'], run['seed'])
        if key in identities:
            raise ValueError('duplicate run identity')
        identities[key] = _digest(run['protocol_sha256'])
    if not isinstance(instance, str) or not isinstance(method, str) or type(seed) is not int:
        raise ValueError('invalid requested identity')
    key = (instance, method, seed)
    if key not in identities:
        raise ValueError('run absent from manifest')
    protocol = _file(root, protocol_path)
    protocol_digest = hashlib.sha256(protocol.read_bytes()).hexdigest()
    if identities[key] != protocol_digest:
        raise ValueError('individual protocol digest mismatch')
    return {'status': 'binding_verified_only', 'campaign_id': plan['campaign_id'],
            'campaign_sha256': actual, 'protocol_sha256': protocol_digest,
            'instance': instance, 'method': method, 'seed': seed,
            'limitations': ['no launch or runner preflight', 'no independent anchor verification',
                            'no atomic reservation or protection against later mutation']}
