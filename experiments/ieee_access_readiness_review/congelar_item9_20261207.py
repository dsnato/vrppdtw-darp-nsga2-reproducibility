"""Writes PROTOCOLO_CONGELADO_ITEM9_20261207.json once (exclusive creation) with the grid, the analysis decision
and the SHA-256 of every file the runs and the analysis depend on. Local hashes, not an independent preregistration."""
import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
INSTANCES = ['a2-16', 'a3-24', 'a4-32', 'b2-16', 'b3-24', 'b4-32']
R = 'experiments/ieee_access_readiness_review/'
FILES = [R + f for f in ('curvas_orcamento_item9_20261207.py', 'analisar_item9_20261207.py', 'lancar_item9_20261207.py',
                         'amostragem_heuristica_item10_20261207.py', 'referencias_propostas_2x2_20261202.json',
                         'neutral_hypervolume.py', 'paired_analysis_guard.py', 'PROTOCOLO_PROPOSTO_ITEM9_20261207.md')] + [
    'experiments/article_vrppdtw/run_ablation_study.py', 'nsga2_v6_advanced.py', 'decodificador_v3.py',
    'src/route_schedule_optimizer.py', 'src/instance_readers/cordeau_reader.py',
    'scripts/analyze_objective_reduction_validation.py'] + [f'benchmarks/cordeau_darp/official/{i}' for i in INSTANCES]

proto = {
    'utc': datetime.now(timezone.utc).isoformat(),
    'status': 'frozen_before_data_local_hashes_not_independent_preregistration',
    'item': 'Péricles item 9: budget curves (factorial_2d_constraint vs heuristic_sampling)',
    'decisions': 'Recommendations of PROTOCOLO_PROPOSTO_ITEM9_20261207.md accepted by the author on 7/12 ("Sim, prossiga"); '
                 'not an approval by Péricles',
    'grid': {'methods': ['factorial_2d_constraint', 'heuristic_sampling'], 'instances': INSTANCES,
             'seeds': list(range(40001, 40031)), 'instance_dir': 'benchmarks/cordeau_darp/official',
             'max_evaluations': 10000, 'checkpoints': [1000, 2000, 5000, 10000], 'runs': 360, 'parallel': 14},
    'analysis': {'family': '6 exact paired two-sided Wilcoxon tests, one per instance, factorial_2d_constraint vs '
                 'heuristic_sampling, primary HV (50%) at B=10000, Holm m=6 alpha 0.05; non-evaluable instance p=1',
                 'hv_rule': 'points outside the fixed reference box excluded and counted (zero contribution)',
                 'descriptive': 'bootstrap 10000 seed 41999; per checkpoint and arm: medians/quartiles, median paired '
                                'difference, outside counts; no tests at other checkpoints',
                 'not': ['no TOST; non-significance is not equivalence', 'no test at checkpoints < 10000'],
                 'script': R + 'analisar_item9_20261207.py', 'run_once': True},
    'pilot': 'piloto_item9_20261207 (seed 49001, verification seeds 30001) is exploratory and not part of the analysis',
    'artifacts_sha256': {f: hashlib.sha256((ROOT / f).read_bytes()).hexdigest() for f in FILES},
}
with (HERE / 'PROTOCOLO_CONGELADO_ITEM9_20261207.json').open('x', encoding='utf-8') as f:
    json.dump(proto, f, indent=1, ensure_ascii=False)
print(hashlib.sha256((HERE / 'PROTOCOLO_CONGELADO_ITEM9_20261207.json').read_bytes()).hexdigest())
