"""[v4: includes the serial orchestrator; supersedes the v3 set] Generate the 900 individual protocols and the master manifest. NEVER launches runs.

Inputs (all verified before writing anything):
- `especificacao_candidata_nucleo_900_v4_20261205.json` (every listed hash must
  still match the disk);
- `grade_candidata_900_20261202.json` (author-chosen order; must be the v3 file);
- author-confirmed parameters: population 20, 1,000 evaluations, <=100
  generations, random <=100,000 attempts; timeout 1,800 s is recorded in the
  index for the future orchestrator (controllers take it as an argument).

Outputs (exclusive creation; the folder must not exist):
`protocolos_nucleo_900_20261205/` with NNN_*.json protocols, `master.json`
and `indice.json`. Output directories of the runs are NOT created.
Local hashes only: this is not independent preregistration.
"""
import hashlib
import json
from pathlib import Path

from experiments.article_vrppdtw import run_ablation_study as factorial
from experiments.ieee_access_readiness_review import run_simple_controls as control
from experiments.ieee_access_readiness_review.experimental_bound_controller import SUPPORT as FSUPPORT
from experiments.ieee_access_readiness_review.experimental_canonical_job_controller import EXTRA
from experiments.ieee_access_readiness_review.experimental_master_job_controller import REQUIRED
from experiments.ieee_access_readiness_review.experimental_random_master_job_20261204 import SUPPORT as RSUPPORT
from experiments.ieee_access_readiness_review.experimental_repetition_job_20261205 import SUPPORT as XSUPPORT
from experiments.ieee_access_readiness_review.preparar_protocolos_exploratorios_20261203 import capture
from experiments.ieee_access_readiness_review.protocol_freeze import freeze_protocol

ROOT = Path(__file__).resolve().parents[2]
REVIEW = ROOT / 'experiments/ieee_access_readiness_review'
SPEC = REVIEW / 'especificacao_candidata_nucleo_900_v4_20261205.json'
SPEC_SHA = '3c2858730c5f2d9d37a9a65b0d584f0b4f8e9ca2d9e3e9383eb6bdabed354884'
ORDER = REVIEW / 'grade_candidata_900_20261202.json'
REF = REVIEW / 'referencias_propostas_2x2_20261202.json'
DEST = REVIEW / 'protocolos_nucleo_900_v4_20261205'
R = 'experiments/ieee_access_readiness_review/'
ORCHESTRATION = (R + 'experimental_attempt_record_v2_20261205.py', R + 'grade_candidata_900_20261202.json',
                 R + 'experimental_orchestrator_20261205.py', R + 'experimental_audit_rows_20261205.py',
                 R + 'especificacao_candidata_nucleo_900_v4_20261205.json')
POP, BUDGET, GENERATIONS, ATTEMPTS, TIMEOUT = 20, 1000, 100, 100000, 1800
PURPOSE = ('Core 900-run NSGA-II ablation protocol (author-confirmed parameters and order, 2026-12-05); '
           'generated, not launched; local hashes, not independent preregistration')


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def main():
    if sha(SPEC) != SPEC_SHA:
        raise ValueError('v4 specification changed')
    spec = json.loads(SPEC.read_text(encoding='utf-8'))
    drift = [n for n, h in spec['artifacts_sha256'].items() if sha(ROOT / n) != h]
    if drift:
        raise ValueError(f'artifacts changed since v4: {drift}')
    scope = spec['scope']
    if sha(ORDER) != scope['execution_order']['sha256']:
        raise ValueError('order file differs from v4')
    if (scope['population_candidate'], scope['budget_counter_ceiling'], scope['generations_ceiling_candidate'],
            scope['random_attempts_ceiling_candidate'], scope['timeout_seconds_candidate']) != (POP, BUDGET, GENERATIONS, ATTEMPTS, TIMEOUT):
        raise ValueError('parameters differ from the author-confirmed v4 scope')
    runs = json.loads(ORDER.read_text(encoding='utf-8'))['runs']
    if len(runs) != 900 or any(Path(r['output_dir']).exists() for r in runs):
        raise ValueError('order invalid or an output directory already exists')
    refs = json.loads(REF.read_text(encoding='utf-8'))['instances']
    DEST.mkdir(exist_ok=False)
    index, master_runs = [], []
    for run in runs:
        inst, method, seed, out = run['instance'], run['method'], run['seed'], run['output_dir']
        instance = ROOT / 'benchmarks/cordeau_darp/official' / inst
        protocol = DEST / f"{run['position']:03d}_{inst}_{seed}_{method}.json"
        tail = ['--protocol', str(protocol), '--protocol-sha256', 'placeholder']
        if method == 'random':
            captured = capture(control, ['runner', '--instance', str(instance), '--output-dir', out, '--mode', 'random',
                '--seed', str(seed), '--population', str(POP), '--evaluations', str(BUDGET),
                '--max-attempts', str(ATTEMPTS), *tail])
            support = RSUPPORT
        else:
            captured = capture(factorial, ['runner', '--instances', str(instance), '--methods', method,
                '--seeds', str(seed), '--pop-size', str(POP), '--generations', str(GENERATIONS),
                '--max-evaluations', str(BUDGET), '--output-dir', out, *tail])
            support = FSUPPORT + EXTRA + REQUIRED
        artifacts = list(dict.fromkeys([instance, REF, *(ROOT / x for x in support + XSUPPORT + ORCHESTRATION),
                                        *captured['required_artifacts']]))
        digest = freeze_protocol(ROOT, protocol, instances=[inst], seeds=[seed], methods=[method], budget=BUDGET,
                                 bounds={inst: refs[inst]['proposed_primary_50_percent']}, artifacts=artifacts,
                                 parameters=captured['parameters'], purpose=PURPOSE)
        master_runs.append({'instance': inst, 'method': method, 'seed': seed, 'protocol_sha256': digest})
        index.append({'position': run['position'], 'instance': inst, 'method': method, 'seed': seed,
                      'protocol': protocol.name, 'protocol_sha256': digest, 'output_dir': out,
                      'timeout_seconds': TIMEOUT, 'artifacts': len(artifacts)})
    master = DEST / 'master.json'
    with master.open('x', encoding='utf-8', newline='\n') as f:
        json.dump({'schema': 1, 'campaign_id': 'nsga2-ablation-core-900-v4-20261205', 'runs': master_runs},
                  f, indent=2, ensure_ascii=False)
        f.write('\n')
    with (DEST / 'indice.json').open('x', encoding='utf-8', newline='\n') as f:
        json.dump({'status': 'generated_not_launched_not_independently_registered',
                   'spec_v4_sha256': SPEC_SHA, 'order_sha256': scope['execution_order']['sha256'],
                   'master_sha256': sha(master), 'runs': index}, f, indent=2, ensure_ascii=False)
        f.write('\n')
    drift = [n for n, h in spec['artifacts_sha256'].items() if sha(ROOT / n) != h]
    if drift:
        raise RuntimeError(f'artifacts changed during generation: {drift}')
    print(json.dumps({'protocols': len(index), 'master_sha256': sha(master),
                      'index_sha256': sha(DEST / 'indice.json')}))


if __name__ == '__main__':
    main()
