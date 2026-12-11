"""Structural gate for original, random and fixed-weight control evidence.

This module performs no statistical inference and does not create a protocol.
Caller-supplied hashes require independent preservation for stronger provenance.
"""
import json
from pathlib import Path
from experiments.ieee_access_readiness_review.campaign_completeness import assess_campaign
from experiments.ieee_access_readiness_review.campaign_evidence import extract_evidence
from experiments.ieee_access_readiness_review.fixed_violation_evidence import extract_fixed, EXPECTED
from experiments.ieee_access_readiness_review.factorial_audited_pipeline import digest
from experiments.ieee_access_readiness_review.protocol_freeze import verify_protocol
from experiments.ieee_access_readiness_review.resume_manifest_preflight import verify_resume_preflight
from experiments.ieee_access_readiness_review.dual_reference_diagnostic import inspect_dual_reference

ORIGINAL = ('factorial_2d_pareto', 'factorial_2d_constraint', 'factorial_5d_pareto', 'factorial_5d_constraint')
METHODS = (*ORIGINAL, *EXPECTED, 'random')


def process_mixed_grid(root, specs, *, instances, seeds, budget, references, references_sha256):
    root = Path(root).resolve(strict=True)
    references = Path(references).resolve(strict=True)
    if not references.is_relative_to(root) or digest(references) != references_sha256:
        raise ValueError('Reference file hash mismatch')
    ref = json.loads(references.read_text(encoding='utf-8'))['instances']
    specs, instances, seeds = list(specs), list(instances), list(seeds)
    rows = []
    for spec in specs:
        instance = Path(spec['instance_path']).stem
        method, seed = spec['method'], spec['seed']
        if method not in METHODS or instance not in instances or seed not in seeds:
            raise ValueError('Unexpected grid entry')
        row = {'instance': instance, 'method': method, 'seed': seed, 'status': 'invalid',
               'evaluations': None, 'artifact_audit': 'unverified', 'route_audit': 'unverified',
               'bounds': 'unverified', 'wall_seconds': None, 'cpu_seconds': None}
        try:
            plan = verify_protocol(root, spec['protocol'], expected_sha256=spec['protocol_sha256'])
            ref_key = references.relative_to(root).as_posix()
            if plan['artifacts'].get(ref_key) != references_sha256:
                raise ValueError('Reference file not covered by protocol')
            proposed = ref[instance]
            primary = proposed['proposed_primary_50_percent']
            sensitivity = proposed['proposed_sensitivity_20_percent']
            if plan['bounds'][instance] != primary:
                raise ValueError('Protocol primary reference mismatch')
            if method in EXPECTED:
                required = [spec['instance_path'], spec['result_path'], spec['sidecar_path']]
                verify_resume_preflight(root, spec['manifest'], expected_manifest_sha256=spec['manifest_sha256'],
                                        required_paths=required)
                entry = {'method': method, 'seed': seed, 'result_path': spec['result_path'],
                         'sidecar_path': spec['sidecar_path'], 'result_sha256': digest(spec['result_path']),
                         'sidecar_sha256': digest(spec['sidecar_path'])}
                out = extract_fixed(entry, root=root, instance_path=spec['instance_path'],
                    instance_hash=plan['artifacts'][Path(spec['instance_path']).resolve().relative_to(root).as_posix()],
                    budget=budget, protocol=spec['protocol'], protocol_sha256=spec['protocol_sha256'], sensitivity=sensitivity)
                meta = json.loads(Path(spec['result_path']).read_text(encoding='utf-8'))['metadata']['execution_metadata']
                row.update(status='complete' if out['status'] == 'audited' else 'reference_blocked',
                           evaluations=out['evaluations'], artifact_audit='verified', route_audit='verified',
                           bounds='inside' if out['status'] == 'audited' else 'outside',
                           wall_seconds=meta['runtime_seconds'], cpu_seconds=meta['cpu_seconds'],
                           dual_reference=out['dual_reference'])
            else:
                kind = 'random' if method == 'random' else 'factorial'
                allowed = ('instance_path', 'method', 'seed', 'protocol', 'protocol_sha256', 'manifest',
                           'manifest_sha256', 'result_path', 'sidecar_path', 'started_path')
                args = {k: spec[k] for k in allowed if k in spec}
                out = extract_evidence(root, kind=kind, budget=budget, **args)
                row.update(out)
                if row['status'] == 'complete':
                    side = json.loads(Path(spec['sidecar_path']).read_text(encoding='utf-8'))
                    dual = inspect_dual_reference([p['objectives'] for p in side['points']],
                                                  primary=primary, sensitivity=sensitivity)
                    row['dual_reference'] = dual
                    if dual['status'] != 'computed':
                        row.update(status='reference_blocked', bounds='outside')
        except (OSError, ValueError, KeyError, TypeError, json.JSONDecodeError) as exc:
            row['reason'] = f'{type(exc).__name__}: {exc}'
        rows.append(row)
    grid = assess_campaign(rows, instances=instances, seeds=seeds, methods=METHODS, budget=budget)
    return {'status': grid['status'], 'rows': rows, 'grid': grid, 'analysis': None,
            'limitations': ['Structural technical gate only; no ranking or inference.',
                'Hashes supplied by caller do not establish independent attestation.',
                'Representative routes only; timing scopes differ.',
                'No automatic confirmation of protocol registration or scientific assumptions.']}
