"""Writes PROTOCOLO_CONGELADO_ITEM10_20261207.json once (exclusive creation) with the grid, the analysis decision
and the SHA-256 of every file the runs and the analysis depend on. Local hashes, not an independent preregistration."""
import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
INSTANCES = ['a2-16', 'a3-24', 'a4-32', 'b2-16', 'b3-24', 'b4-32']
R = 'experiments/ieee_access_readiness_review/'
FILES = [R + f for f in ('amostragem_heuristica_item10_20261207.py', 'analisar_item10_20261207.py',
                         'lancar_item10_20261207.py', 'referencias_propostas_2x2_20261202.json',
                         'neutral_evaluation_archive.py', 'dual_reference_diagnostic.py', 'neutral_hypervolume.py',
                         'paired_analysis_guard.py', 'experimental_contrast_rule_flow_20261205.py',
                         'experimental_attempt_ledger_builder_20261205.py', 'lancar_bloco_campanha_v4_20261205.py',
                         'protocolos_nucleo_900_v4_20261205/master.json', 'PROTOCOLO_PROPOSTO_ITEM10_20261207.md')] + [
    'experiments/article_vrppdtw/run_ablation_study.py', 'nsga2_v6_advanced.py', 'decodificador_v3.py',
    'src/route_schedule_optimizer.py', 'src/instance_readers/cordeau_reader.py',
    'scripts/analyze_objective_reduction_validation.py'] + [f'benchmarks/cordeau_darp/official/{i}' for i in INSTANCES]

proto = {
    'utc': datetime.now(timezone.utc).isoformat(),
    'status': 'frozen_before_data_local_hashes_not_independent_preregistration',
    'item': 'Péricles item 10: simple baselines (heuristic initial population); random search already in v4',
    'grid': {'method': 'heuristic_sampling', 'instances': INSTANCES, 'seeds': list(range(30001, 30031)),
             'instance_dir': 'benchmarks/cordeau_darp/official', 'max_evaluations': 1000, 'max_attempts': 10000,
             'population_for_solver': 20, 'runs': 180},
    'analysis': {'decision': 'B', 'family': '6 exact paired two-sided Wilcoxon tests, factorial_2d_constraint (v4) vs '
                 'heuristic_sampling, primary HV (50%), Holm m=6 alpha 0.05; non-evaluable instance p=1',
                 'descriptive': 'bootstrap 10000 seed 31999; medians/quartiles of all methods; sensitivity arm 20%',
                 'not': ['no test on random search (declared descriptive in v4)', 'no TOST; non-significance is not equivalence'],
                 'script': R + 'analisar_item10_20261207.py', 'run_once': True},
    'pilot': 'piloto_item10_20261207 (seeds 39001-39002) is exploratory and is not part of the analysis',
    'artifacts_sha256': {f: hashlib.sha256((ROOT / f).read_bytes()).hexdigest() for f in FILES},
}
with (HERE / 'PROTOCOLO_CONGELADO_ITEM10_20261207.json').open('x', encoding='utf-8') as f:
    json.dump(proto, f, indent=1, ensure_ascii=False)
print(hashlib.sha256((HERE / 'PROTOCOLO_CONGELADO_ITEM10_20261207.json').read_bytes()).hexdigest())
