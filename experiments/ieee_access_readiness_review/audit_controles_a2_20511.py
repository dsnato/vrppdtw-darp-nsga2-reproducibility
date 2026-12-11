"""Audit the predeclared exploratory control runs against a prior factorial run."""
import hashlib
import json
import math
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from src.independent_route_validator import validate_routes_independently
from src.instance_readers.cordeau_reader import read_cordeau_instance

DIR = Path(__file__).resolve().parent
BASE = DIR / 'controles_a2_20511_20261129'
OUT = DIR / 'controles_a2_20511_auditoria_20261129.json'
PRIOR = DIR / 'piloto_fatorial_a2_1000_20511_auditoria_20261129.json'
PRIOR_HASH = '39fc0a247f1aa4f12e0cec421f37f63df3efbd1997a36cd482a86d0e3e456a6f'
HASHES = {'benchmarks/cordeau_darp/official/a2-16': '8392678f35b9981149bdc21b98000e7cd2fd7d5fdc1874dc85a6a821b813bbef',
          'decodificador_v3.py': 'b8cf955085dbea4b7fb67c1e88bc036c3f6433a5787cc90a0e381c17080f3a46',
          'src/independent_route_validator.py': '46a1114d507de716dcd33e5f87e6cba0cc1b0b0bb65cc6b658bdfa5cba2403a0'}


def sha(path): return hashlib.sha256(path.read_bytes()).hexdigest()


def validate(side, instance):
    if side['definition'] != ['distancia', 'tempo_total', 'tempo_espera'] or side['unique_feasible_points'] != len(side['points']):
        raise ValueError('Sidecar definition/count mismatch')
    for point in side['points']:
        values = point['objectives']
        if len(values) != 3 or any(not math.isfinite(v) or v < 0 for v in values): raise ValueError('Invalid objectives')
        check = validate_routes_independently(instance, point['example_routes'], point['example_time_profiles'], tolerance=1e-9)
        actual = (check.total_distance, check.total_time, check.total_waiting_time)
        if not check.is_feasible or any(not math.isclose(x, y, rel_tol=1e-9, abs_tol=1e-7) for x, y in zip(actual, values)):
            raise ValueError('Representative failed')
    return min((point['objectives'][0] for point in side['points']), default=None)


def main():
    if OUT.exists(): raise FileExistsError(OUT)
    if sha(PRIOR) != PRIOR_HASH: raise ValueError('Prior audit changed')
    for name, expected in HASHES.items():
        if sha(ROOT / name) != expected: raise ValueError('Input changed: ' + name)
    instance = read_cordeau_instance(ROOT / 'benchmarks/cordeau_darp/official/a2-16')
    rows = []
    for mode in ('initial', 'random'):
        folder = BASE / mode
        if (folder / 'failed.json').exists(): raise ValueError('Control has failure marker: ' + mode)
        started, result, side = (json.loads((folder / name).read_text(encoding='utf-8'))
                                 for name in ('started.json', 'result.json', 'neutral_evaluated.json'))
        config, metrics = result['config'], result['metrics']
        target = 20 if mode == 'initial' else 1000
        if (started['config'] != config or config['mode'] != mode or config['seed'] != 20511
            or config['population'] != 20 or config['max_evaluations'] != target
            or config['decoder'] != 'route_schedule_optimizer' or not config['cache']
            or any(config[k] != 0 for k in ('local_search', 'alns', 'ppdd'))
            or started['fingerprint'] != result['fingerprint'] or side['run_fingerprint'] != result['fingerprint']
            or result['sidecar_sha256'] != sha(folder / 'neutral_evaluated.json')
            or metrics['recorded_candidates'] != side['recorded_complete_candidates']):
            raise ValueError('Control metadata mismatch: ' + mode)
        input_hashes = {name.replace('\\', '/'): value for name, value in started['input_sha256'].items()}
        for name in ('benchmarks/cordeau_darp/official/a2-16', 'decodificador_v3.py'):
            if input_hashes[name] != HASHES[name]: raise ValueError('Control input mismatch')
        if mode == 'random' and (metrics['status'] != 'evaluation_budget_reached' or metrics['evaluations'] != 1000):
            raise ValueError('Random search did not reach target')
        if mode == 'initial' and (metrics['status'] != 'initial_population_completed' or metrics['individuals'] != 20):
            raise ValueError('Initial control incomplete')
        best = validate(side, instance)
        rows.append({'method': mode, 'evaluations': metrics['evaluations'], 'individuals': metrics.get('individuals'),
            'attempts': metrics.get('attempts'), 'cache_hits': metrics.get('cache_hits'),
            'feasible_candidates': side['feasible_candidates'], 'representatives_validated': len(side['points']),
            'best_saved_distance': best, 'wall_seconds': result['wall_seconds'], 'cpu_seconds': result['cpu_seconds'],
            'result_sha256': sha(folder / 'result.json'), 'sidecar_sha256': sha(folder / 'neutral_evaluated.json')})
    previous = json.loads(PRIOR.read_text(encoding='utf-8'))
    match = [r for r in previous['records'] if r['method'] == 'factorial_2d_constraint']
    if len(match) != 1: raise ValueError('Expected one factorial record')
    rec = match[0]
    folder = DIR / 'piloto_fatorial_a2_1000_20511_20261129/a2-16/factorial_2d_constraint'
    rp, sp = folder / 'seed_20511_results.json', folder / 'seed_20511_neutral_evaluated.json'
    if sha(rp) != rec['result_sha256'] or sha(sp) != rec['sidecar_sha256']: raise ValueError('Factorial record changed')
    side = json.loads(sp.read_text(encoding='utf-8'))
    if side['run_fingerprint'] != rec['fingerprint']: raise ValueError('Factorial fingerprint mismatch')
    rows.append({'method': 'factorial_2d_constraint', 'evaluations': rec['evaluations'],
        'feasible_candidates': side['feasible_candidates'], 'representatives_validated': len(side['points']),
        'best_saved_distance': validate(side, instance), 'wall_seconds': rec['runtime_seconds'], 'cpu_seconds': rec['cpu_seconds'],
        'result_sha256': sha(rp), 'sidecar_sha256': sha(sp)})
    output = {'status': 'exploratory_not_confirmatory', 'protocol': 'PROTOCOLO_CONTROLES_A2_20511_20261129.md',
        'prior_audit_sha256': sha(PRIOR), 'input_sha256': HASHES, 'records': rows,
        'limitations': ['One seed and instance; factorial result was known before controls.',
           'Initial population is not evaluated under the same budget as the other methods.',
           'Same seed does not guarantee synchronized random streams.',
           'Timings have similar but not necessarily identical scope; order and load uncontrolled.',
           'One representative per triple validated; best saved does not prove optimum.']}
    with OUT.open('x', encoding='utf-8') as f:
        json.dump(output, f, indent=2, ensure_ascii=False)
        f.write('\n')
    print(json.dumps(rows, ensure_ascii=False))


if __name__ == '__main__': main()
