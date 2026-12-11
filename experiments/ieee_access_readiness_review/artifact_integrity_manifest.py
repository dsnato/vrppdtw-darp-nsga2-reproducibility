"""Experimental, opt-in artifact checks; does not replace runner resume."""
from __future__ import annotations

import hashlib
import importlib.metadata
import json
import platform
import sys
from pathlib import Path


def _hash(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def environment(packages):
    versions = {}
    for name in packages:
        try:
            versions[name] = importlib.metadata.version(name)
        except importlib.metadata.PackageNotFoundError:
            versions[name] = None
    return {'python': platform.python_version(), 'implementation': platform.python_implementation(),
            'platform': platform.platform(), 'executable': sys.executable, 'packages': versions}


def create_manifest(root, paths, destination, *, packages=()):
    """Record explicitly listed workspace files; create destination exclusively."""
    root = Path(root).resolve(strict=True)
    if not paths:
        raise ValueError('At least one input required')
    files = {}
    for item in paths:
        path = (root / item).resolve(strict=True)
        if not path.is_file() or not path.is_relative_to(root):
            raise ValueError(f'Input is not a file inside root: {item}')
        key = path.relative_to(root).as_posix()
        if key in files:
            raise ValueError(f'Duplicate input: {key}')
        files[key] = _hash(path)
    destination = Path(destination).resolve()
    if destination.is_relative_to(root) and destination.relative_to(root).as_posix() in files:
        raise ValueError('Manifest cannot hash itself')
    payload = {'schema': 1, 'files': files, 'environment': environment(packages),
               'limitations': ['Manifest is not signed and can be altered with its files.',
                   'Coverage is limited to listed files and selected package versions.',
                   'Does not prove prior freezing, semantic correctness or interruption safety.']}
    with destination.open('x', encoding='utf-8') as f:
        json.dump(payload, f, ensure_ascii=False, indent=2, sort_keys=True, allow_nan=False)
        f.write('\n')
    return payload


def verify_manifest(root, manifest, *, expected_manifest_sha256, compare_environment=True):
    """Reject changed manifest/files/environment, without changing the workspace."""
    root = Path(root).resolve(strict=True)
    manifest = Path(manifest).resolve(strict=True)
    data = manifest.read_bytes()
    if hashlib.sha256(data).hexdigest() != expected_manifest_sha256:
        raise ValueError('Manifest digest mismatch')
    payload = json.loads(data)
    if payload.get('schema') != 1 or not isinstance(payload.get('files'), dict) or not payload['files']:
        raise ValueError('Invalid manifest')
    for relative, expected in payload['files'].items():
        path = (root / relative).resolve(strict=True)
        if not path.is_relative_to(root) or not path.is_file() or _hash(path) != expected:
            raise ValueError(f'Artifact mismatch: {relative}')
    if compare_environment:
        expected = payload['environment']
        if environment(expected['packages']) != expected:
            raise ValueError('Execution environment mismatch')
    return {'status': 'verified_listed_artifacts_only', 'count': len(payload['files']),
            'manifest_sha256': expected_manifest_sha256, 'environment_compared': compare_environment}
