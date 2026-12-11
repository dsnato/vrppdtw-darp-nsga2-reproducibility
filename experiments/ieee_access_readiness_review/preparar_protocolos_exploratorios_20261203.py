"""Prepare local exploratory snapshots; deliberately never execute a run."""
import hashlib
import json
import sys
from pathlib import Path
from unittest.mock import patch

from experiments.article_vrppdtw import run_ablation_study as factorial
from experiments.ieee_access_readiness_review import run_simple_controls as control
from experiments.ieee_access_readiness_review.protocol_freeze import freeze_protocol, enforce_protocol

ROOT = Path(__file__).resolve().parents[2]
HERE = Path(__file__).resolve().parent
PLAN = HERE / 'lote_exploratorio_candidato_20261202.json'
REFERENCES = HERE / 'referencias_propostas_2x2_20261202.json'
DEST = HERE / 'protocolos_exploratorios_locais_20261203'


class Captured(Exception):
    pass


def capture(module, argv):
    result = {}
    def intercept(*args, **kwargs):
        result.update(kwargs)
        raise Captured()
    with patch.object(sys, 'argv', argv), patch.object(module, 'enforce_protocol', side_effect=intercept):
        try:
            module.main()
        except Captured:
            return result
    raise RuntimeError('Executor did not reach protocol gate')


def main():
    plan = json.loads(PLAN.read_text(encoding='utf-8'))
    refs = json.loads(REFERENCES.read_text(encoding='utf-8'))
    if plan['status'] != 'draft_not_runnable' or len(plan['runs']) != 20:
        raise ValueError('Unexpected candidate schedule')
    if any(Path(run['output_dir']).exists() for run in plan['runs']):
        raise FileExistsError('A proposed run destination already exists')
    DEST.mkdir(exist_ok=False)
    records = []
    for run in plan['runs']:
        instance = ROOT / 'benchmarks/cordeau_darp/official' / run['instance']
        output = run['output_dir']
        protocol = DEST / f"{run['position']:02d}_{run['instance']}_{run['seed']}_{run['method']}.json"
        common = ['--protocol', str(protocol), '--protocol-sha256', 'placeholder']
        if run['method'] == 'random':
            module = control
            argv = ['runner', '--instance', str(instance), '--output-dir', output, '--mode', 'random',
                    '--seed', str(run['seed']), '--population', '20', '--evaluations', '1000',
                    '--max-attempts', '100000', *common]
        else:
            module = factorial
            argv = ['runner', '--instances', str(instance), '--methods', run['method'],
                    '--seeds', str(run['seed']), '--pop-size', '20', '--generations', '100',
                    '--max-evaluations', '1000', '--output-dir', output, *common]
        captured = capture(module, argv)
        files = list(dict.fromkeys([instance, *captured['required_artifacts'], PLAN, REFERENCES, Path(__file__)]))
        primary = refs['instances'][run['instance']]['proposed_primary_50_percent']
        digest = freeze_protocol(ROOT, protocol, instances=[run['instance']], seeds=[run['seed']],
            methods=[run['method']], budget=1000, bounds={run['instance']: primary}, artifacts=files,
            purpose='Local exploratory operational test; not confirmatory or independent registration.',
            parameters=captured['parameters'])
        enforce_protocol(ROOT, protocol, expected_sha256=digest,
            **{k: captured[k] for k in ('instance_paths', 'seeds', 'methods', 'budget', 'parameters', 'required_artifacts')})
        records.append({'position': run['position'], 'protocol': protocol.name, 'sha256': digest,
                        'sensitivity': refs['instances'][run['instance']]['proposed_sensitivity_20_percent'],
                        'argv_candidate': argv[1:-1] + [digest]})
    summary = {'status': 'local_exploratory_snapshots_not_launched', 'runs': records,
        'limitations': ['Digests stored locally, not independent registration.',
        'Sensitivity is recorded but not enforced by runner protocol gate.',
        'Timeout, process isolation, resource availability and seed independence remain unverified.',
        'No checkpoint; no execution authorized by this snapshot.']}
    data = (json.dumps(summary, ensure_ascii=False, indent=2, allow_nan=False) + '\n').encode()
    (DEST / 'indice.json').write_bytes(data)
    print('Validated snapshots:', len(records), 'index SHA-256:', hashlib.sha256(data).hexdigest())


if __name__ == '__main__':
    main()
