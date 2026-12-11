"""[v4 set] Read-only verification of the 900 generated protocols; launches nothing.

For every run: protocol hash and artifact bytes, master binding, parameters,
and the real controllers' preflight (`build_checked_command` for factorial,
`checked_command` for random), which reserve nothing and start no process.
Writes one new report file (exclusive creation).
"""
import collections
import hashlib
import json
from pathlib import Path

from experiments.ieee_access_readiness_review.experimental_bound_controller import build_checked_command
from experiments.ieee_access_readiness_review.experimental_master_manifest import verify_binding
from experiments.ieee_access_readiness_review.experimental_random_master_job_20261204 import checked_command
from experiments.ieee_access_readiness_review.protocol_freeze import verify_protocol

ROOT = Path(__file__).resolve().parents[2]
REVIEW = ROOT / 'experiments/ieee_access_readiness_review'
DEST = REVIEW / 'protocolos_nucleo_900_v4_20261205'
REF = REVIEW / 'referencias_propostas_2x2_20261202.json'
CLAIMS = REVIEW / 'canonical_claims_experimental'


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def main():
    index = json.loads((DEST / 'indice.json').read_text(encoding='utf-8'))
    master = DEST / 'master.json'
    msha = sha(master)
    if msha != index['master_sha256']:
        raise ValueError('master changed')
    claims_before = sorted(p.name for p in CLAIMS.glob('*'))
    problems, counts, params_seen = [], collections.Counter(), collections.Counter()
    for row in index['runs']:
        key = (row['position'], row['instance'], row['method'], row['seed'])
        protocol = DEST / row['protocol']
        try:
            plan = verify_protocol(ROOT, protocol, expected_sha256=row['protocol_sha256'])
            binding = verify_binding(ROOT, master_path=master, expected_master_sha256=msha, instance=row['instance'],
                                     method=row['method'], seed=row['seed'], protocol_path=protocol)
            assert binding['protocol_sha256'] == row['protocol_sha256']
            assert plan['evaluation_budget'] == 1000 and plan['seeds'] == [row['seed']]
            assert plan['artifacts'][REF.relative_to(ROOT).as_posix()] == sha(REF)
            inst = ROOT / 'benchmarks/cordeau_darp/official' / row['instance']
            if row['method'] == 'random':
                cfg = plan['parameters']['config']
                assert (cfg['population'], cfg['max_evaluations'], cfg['max_attempts'], cfg['seed']) == (20, 1000, 100000, row['seed'])
                assert (cfg['ppdd'], cfg['alns'], cfg['local_search']) == (0.0, 0.0, 0.0)
                params_seen[('random', cfg['population'], cfg['max_evaluations'], cfg['max_attempts'])] += 1
                checked_command(ROOT, master_path=master, expected_master_sha256=msha, protocol=protocol,
                                protocol_sha256=row['protocol_sha256'], reference_file=REF, instance_path=inst,
                                seed=row['seed'], budget=1000, population=20, max_attempts=100000,
                                output_dir=row['output_dir'])
            else:
                p = plan['parameters']
                assert (p['pop_size'], p['generations']) == (20, 100)
                params_seen[('factorial', p['pop_size'], p['generations'], p['local_search_max_requests'],
                             p['ppdd_attempts'], p['disable_surrogate_prefilter'])] += 1
                build_checked_command(ROOT, protocol=protocol, protocol_sha256=row['protocol_sha256'],
                                      reference_file=REF, instance_path=inst, method=row['method'],
                                      seed=row['seed'], budget=1000, output_dir=row['output_dir'])
            counts[row['method']] += 1
        except Exception as exc:  # noqa: BLE001 - report every failure
            problems.append({'run': key, 'error': f'{type(exc).__name__}: {exc}'})
    outputs_created = [r['output_dir'] for r in index['runs'] if Path(r['output_dir']).exists()]
    report = {'status': 'verified_read_only' if not problems else 'problems_found',
              'runs_checked': len(index['runs']), 'by_method': dict(counts), 'problems': problems,
              'parameter_sets_seen': {str(k): v for k, v in params_seen.items()},
              'output_dirs_created': outputs_created,
              'claims_unchanged': claims_before == sorted(p.name for p in CLAIMS.glob('*')),
              'master_sha256': msha,
              'limitations': ['Preflight checks bytes at check time only (TOCTOU remains).',
                              'No run executed; runtime behaviour, timeout and resources untested at scale.',
                              'Local hashes; not independent preregistration.']}
    with (DEST / 'verificacao_somente_leitura.json').open('x', encoding='utf-8') as f:
        json.dump(report, f, indent=2, ensure_ascii=False)
    print(json.dumps({k: report[k] for k in ('status', 'runs_checked', 'by_method', 'parameter_sets_seen',
                                             'output_dirs_created', 'claims_unchanged')}, indent=1))
    print('problems:', problems[:5])


if __name__ == '__main__':
    main()
