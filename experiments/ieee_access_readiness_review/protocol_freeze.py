"""Small pre-run protocol snapshot; integrity aid, not a registration service."""
from __future__ import annotations

import hashlib
import json
import math
from pathlib import Path


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def freeze_protocol(root, destination, *, instances, seeds, methods, budget,
                    bounds, artifacts, purpose, parameters):
    root = Path(root).resolve(strict=True)
    if not instances or len(set(instances)) != len(instances):
        raise ValueError('Instances must be nonempty and unique')
    if not seeds or any(type(x) is not int or x < 0 for x in seeds) or len(set(seeds)) != len(seeds):
        raise ValueError('Seeds must be unique nonnegative integers')
    if not methods or len(set(methods)) != len(methods):
        raise ValueError('Methods must be nonempty and unique')
    if type(budget) is not int or budget <= 0 or not purpose.strip() or not isinstance(parameters, dict) or not parameters:
        raise ValueError('Positive budget and purpose required')
    if set(bounds) != set(instances):
        raise ValueError('Bounds must cover exactly the instances')
    for bound in bounds.values():
        lo, hi = bound['lower'], bound['reference']
        if len(lo) != 3 or len(hi) != 3 or any(not math.isfinite(v) for v in [*lo, *hi]) or any(a >= b for a, b in zip(lo, hi)):
            raise ValueError('Invalid three-dimensional bounds')
    files = {}
    for item in artifacts:
        path = (root / item).resolve(strict=True)
        if not path.is_relative_to(root) or not path.is_file():
            raise ValueError('Artifact must be a file in workspace')
        key = path.relative_to(root).as_posix()
        if key in files:
            raise ValueError('Duplicate artifact')
        files[key] = sha256(path.read_bytes())
    if not files:
        raise ValueError('At least one artifact is required')
    payload = {'schema': 1, 'purpose': purpose, 'instances': instances, 'seeds': seeds,
               'methods': methods, 'evaluation_budget': budget, 'bounds': bounds,
               'parameters': parameters, 'artifacts': files,
               'limitations': ['Not a trusted timestamp or proof of independence.',
                   'Only listed artifacts are covered; preserve digest separately.',
                   'Does not lock files or verify semantics, environment, or outputs.']}
    data = (json.dumps(payload, sort_keys=True, ensure_ascii=False, indent=2, allow_nan=False) + '\n').encode('utf-8')
    destination = Path(destination)
    if destination.resolve() in [(root / name).resolve() for name in files]:
        raise ValueError('Protocol cannot overwrite an artifact')
    with destination.open('xb') as handle:
        handle.write(data)
    return sha256(data)


def verify_protocol(root, protocol, *, expected_sha256):
    root = Path(root).resolve(strict=True)
    data = Path(protocol).read_bytes()
    if sha256(data) != expected_sha256:
        raise ValueError('Protocol digest mismatch')
    payload = json.loads(data)
    if payload.get('schema') != 1 or not payload.get('artifacts'):
        raise ValueError('Invalid protocol')
    for name, digest in payload['artifacts'].items():
        path = (root / name).resolve(strict=True)
        if not path.is_relative_to(root) or not path.is_file() or sha256(path.read_bytes()) != digest:
            raise ValueError(f'Artifact mismatch: {name}')
    return payload


def enforce_protocol(root, protocol, *, expected_sha256, instance_paths, seeds,
                     methods, budget, parameters, required_artifacts):
    """Reject a run unless its full declared configuration matches the snapshot.

    Only named files are checked. This is a preflight, not a lock or a trusted
    timestamp, and callers remain responsible for dependency coverage.
    """
    root = Path(root).resolve(strict=True)
    plan = verify_protocol(root, protocol, expected_sha256=expected_sha256)
    instances = [Path(p).stem for p in instance_paths]
    if (plan.get('instances') != instances or plan.get('seeds') != list(seeds)
            or plan.get('methods') != list(methods) or plan.get('evaluation_budget') != budget
            or plan.get('parameters') != parameters):
        raise ValueError('Run configuration differs from frozen protocol')
    required = [*instance_paths, *required_artifacts]
    for item in required:
        path = (root / item).resolve(strict=True)
        if not path.is_relative_to(root) or not path.is_file():
            raise ValueError('Required artifact is not a workspace file')
        if path.relative_to(root).as_posix() not in plan['artifacts']:
            raise ValueError(f'Protocol does not cover required artifact: {path}')
    return plan
