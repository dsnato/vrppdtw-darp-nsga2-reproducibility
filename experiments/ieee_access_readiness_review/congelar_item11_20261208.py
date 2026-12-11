"""Writes PROTOCOLO_CONGELADO_ITEM11_20261208.json once (exclusive creation) with the grid, the analysis decision
and the SHA-256 of every file the runs and the analysis depend on. Local hashes, not an independent preregistration."""
import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
INSTANCES = ['a2-16', 'a3-24', 'a4-32', 'b2-16', 'b3-24', 'b4-32']
R = 'experiments/ieee_access_readiness_review/'
FILES = [R + f for f in ('kpd_tempo_item11_20261208.py', 'analisar_item11_20261208.py', 'lancar_item11_20261208.py',
                         'referencias_propostas_2x2_20261202.json', 'neutral_hypervolume.py', 'paired_analysis_guard.py',
                         'PROTOCOLO_PROPOSTO_ITEM11_20261208.md')] + [
    'experiments/article_vrppdtw/run_ablation_study.py', 'nsga2_v6_advanced.py', 'decodificador_v3.py',
    'src/route_schedule_optimizer.py', 'src/instance_readers/cordeau_reader.py',
    'scripts/analyze_objective_reduction_validation.py'] + [f'benchmarks/cordeau_darp/official/{i}' for i in INSTANCES]

proto = {
    'utc': datetime.now(timezone.utc).isoformat(),
    'status': 'frozen_before_data_local_hashes_not_independent_preregistration',
    'item': 'Péricles item 11: k-PD under comparable CPU time, recorded evaluations and statistical tests',
    'decisions': 'Recommendations of PROTOCOLO_PROPOSTO_ITEM11_20261208.md accepted by the author on 8/12 '
                 '("Aceito as recomendações"); not an approval by Péricles',
    'grid': {'methods': ['pure', 'ppdd', 'kpd3'], 'instances': INSTANCES, 'seeds': list(range(41001, 41031)),
             'instance_dir': 'benchmarks/cordeau_darp/official', 'cpu_seconds': 120, 'cuts_seconds': [30, 60, 120],
             'pinned_logical_cpus': [0, 2, 4, 6, 8, 10], 'runs': 540,
             'machine': '12th Gen Intel Core i7-12700H (6 performance cores with 2 threads each, 8 efficiency cores)'},
    'analysis': {'family': '12 exact paired two-sided Wilcoxon tests, per instance ppdd-pure and kpd3-pure, primary HV '
                 '(50%) at 120 CPU s, Holm m=12 alpha 0.05; non-evaluable instance p=1 for its 2 contrasts',
                 'hv_rule': 'points outside the fixed reference box excluded and counted (zero contribution)',
                 'descriptive': 'bootstrap 10000 seed 42999; quartiles per method/cut/arm; best distance; recorded '
                                'candidates; total and k-PD route evaluations; wall time; kpd3-ppdd median (no test)',
                 'not': ['no TOST; non-significance is not equivalence', 'no test at 30 or 60 s', 'no test kpd3 vs ppdd'],
                 'script': R + 'analisar_item11_20261208.py', 'run_once': True},
    'pilot': 'piloto_item11_20261208 (seed 49101) is exploratory and not part of the analysis',
    'artifacts_sha256': {f: hashlib.sha256((ROOT / f).read_bytes()).hexdigest() for f in FILES},
}
with (HERE / 'PROTOCOLO_CONGELADO_ITEM11_20261208.json').open('x', encoding='utf-8') as f:
    json.dump(proto, f, indent=1, ensure_ascii=False)
print(hashlib.sha256((HERE / 'PROTOCOLO_CONGELADO_ITEM11_20261208.json').read_bytes()).hexdigest())
