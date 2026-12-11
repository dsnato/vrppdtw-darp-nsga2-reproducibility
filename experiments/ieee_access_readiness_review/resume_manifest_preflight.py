"""Opt-in preflight for completed run artifacts; not an automatic resume gate."""
from pathlib import Path
from experiments.ieee_access_readiness_review.artifact_integrity_manifest import verify_manifest


def verify_resume_preflight(root, manifest, *, expected_manifest_sha256, required_paths):
    """Verify manifest plus explicit coverage of all caller-required artifacts.

    This is read-only. The caller must derive required_paths from a trusted
    campaign plan and protect the expected manifest hash independently.
    Verification is not atomic with later use and does not lock the files.
    """
    import hashlib
    import json
    root = Path(root).resolve(strict=True)
    required = list(required_paths)
    if not required:
        raise ValueError('Required artifact list must not be empty')
    canonical = []
    for item in required:
        path = (root / item).resolve(strict=True)
        if not path.is_relative_to(root) or not path.is_file():
            raise ValueError('Required artifact is not a file inside the workspace')
        canonical.append(path.relative_to(root).as_posix())
    if len(set(canonical)) != len(canonical):
        raise ValueError('Duplicate required artifact')
    result = verify_manifest(root, manifest, expected_manifest_sha256=expected_manifest_sha256)
    data = Path(manifest).read_bytes()
    if hashlib.sha256(data).hexdigest() != expected_manifest_sha256:
        raise ValueError('Manifest changed during preflight')
    payload = json.loads(data)
    missing = set(canonical) - set(payload['files'])
    if missing:
        raise ValueError(f'Manifest does not cover required artifacts: {sorted(missing)}')
    return {**result, 'required_artifacts_verified': len(canonical),
            'limitation': 'Preflight only; files may change after verification and runner is not automatically gated.'}
