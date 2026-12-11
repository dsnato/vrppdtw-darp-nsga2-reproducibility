"""Experimental factorial integration: strict inputs, no confirmatory claims."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path
from experiments.ieee_access_readiness_review.audit_controles_a2_20511 import validate
from experiments.ieee_access_readiness_review.neutral_hypervolume import hypervolume_3d
from experiments.ieee_access_readiness_review.paired_analysis_guard import (
    analyze_pair, interaction_2x2, adjust_family, percentile_interval_paired_median,
)
from src.instance_readers.cordeau_reader import read_cordeau_instance

METHODS = ('factorial_2d_pareto', 'factorial_2d_constraint', 'factorial_5d_pareto', 'factorial_5d_constraint')

def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()

def read_bound_json(path, expected_hash):
    path = Path(path)
    data = path.read_bytes()
    if hashlib.sha256(data).hexdigest() != expected_hash:
        raise ValueError(f'Hash mismatch: {path}')
    return json.loads(data)

def extract_factorial(entry, *, instance_path, instance_hash, lower, reference, budget, route_validator=validate):
    """Read one run, check provenance and route representatives, compute neutral HV.

    Hashes bind to a caller-supplied manifest; by themselves they do not establish
    that its bounds, seeds, code, environment or choices were frozen beforehand.
    The injectable validator is for tests; production callers must use the default.
    """
    if digest(instance_path) != instance_hash:
        raise ValueError('Instance hash mismatch')
    result = read_bound_json(entry['result_path'], entry['result_sha256'])
    side = read_bound_json(entry['sidecar_path'], entry['sidecar_sha256'])
    meta = result['metadata']['execution_metadata']
    method, seed = entry['method'], entry['seed']
    expected_objectives = {
        'factorial_2d_pareto': ['distancia', 'inconveniencia_passageiro'],
        'factorial_2d_constraint': ['distancia', 'inconveniencia_passageiro'],
    }
    if method not in METHODS:
        raise ValueError('Unexpected method')
    if (meta['method'] != method or meta['seed'] != seed or meta['max_evaluations'] != budget
        or meta['evaluations'] != budget or meta['termination_reason'] != 'evaluation_budget_reached'
        or meta['decoder_mode'] != 'route_schedule_optimizer'
        or bool(meta['constraint_dominance']) != method.endswith('_constraint')
        or not meta['run_fingerprint'] or meta['run_fingerprint'] != side['run_fingerprint']
        or side['recorded_complete_candidates'] != budget
        or side['definition'] != ['distancia', 'tempo_total', 'tempo_espera']
        or side['unique_feasible_points'] != len(side['points']) or not side['points']):
        raise ValueError('Run metadata or sidecar is incomplete or incompatible')
    if method in expected_objectives and meta['objectives'] != expected_objectives[method]:
        raise ValueError('Unexpected 2D objective vector')
    # Do not assume objective labels for 5D; require them in the manifest.
    if method.startswith('factorial_5d_') and meta['objectives'] != entry['expected_objectives']:
        raise ValueError('Unexpected 5D objective vector')
    instance = read_cordeau_instance(Path(instance_path))
    route_validator(side, instance)
    points = [p['objectives'] for p in side['points']]
    hv = hypervolume_3d(points, lower, reference)
    return {'instance': entry['instance'], 'method': method, 'seed': seed, 'status': 'ok', 'value': hv,
            'representatives_validated': len(points), 'result_sha256': entry['result_sha256'],
            'sidecar_sha256': entry['sidecar_sha256']}

def analyze_complete_factorial(rows, *, instances, seeds_by_instance, bootstrap_seed, resamples=10000):
    """Compute two within-dimension tests plus interaction for every instance.

    Primary and secondary Holm families are separate and include every specified
    instance. This function does not validate route provenance of supplied rows;
    callers must create them with extract_factorial and preserve audit evidence.
    """
    instances = list(instances)
    if not instances or len(set(instances)) != len(instances):
        raise ValueError('Instances must be nonempty and unique')
    if {r['instance'] for r in rows} != set(instances):
        raise ValueError('Unexpected or missing instance')
    if any(r['method'] not in METHODS for r in rows):
        raise ValueError('Unexpected method')
    primary, interactions = [], []
    for instance in instances:
        seeds = seeds_by_instance[instance]
        for dim in ('2d', '5d'):
            result = analyze_pair(rows, instance=instance, left=f'factorial_{dim}_pareto',
                right=f'factorial_{dim}_constraint', expected_seeds=seeds, higher_is_better=True)
            result['interval'] = percentile_interval_paired_median(result['differences_right_favorable_positive'],
                bootstrap_seed=bootstrap_seed, resamples=resamples)
            primary.append(result)
        interactions.append(interaction_2x2(rows, instance=instance, expected_seeds=seeds))
    for result, p in zip(primary, adjust_family(primary)):
        result['p_holm'] = p
    for result, p in zip(interactions, adjust_family(interactions)):
        result['p_holm'] = p
    return {'primary': primary, 'interaction_secondary': interactions,
            'status': 'experimental_not_confirmatory',
            'limitations': ['Requires pre-frozen independent manifest and validated extraction.',
                'Representative validation does not validate every chromosome.',
                'Paired bootstrap and signed-rank assumptions need scientific review.']}
