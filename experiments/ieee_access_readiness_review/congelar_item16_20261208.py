"""Writes PROTOCOLO_CONGELADO_ITEM16_20261208.json once (exclusive creation) with the grid, the analysis decision
and the SHA-256 of every file the runs and the analysis depend on. Local hashes, not an independent preregistration.
Run only after the author accepts PROTOCOLO_PROPOSTO_ITEM16_20261208.md."""
import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
INSTANCES = ['a2-16', 'a3-24', 'a4-32', 'b2-16', 'b3-24', 'b4-32']
R = 'experiments/ieee_access_readiness_review/'
FILES = [R + f for f in ('formulacoes_item16_20261208.py', 'nsga3_item16_20261208.py', 'analisar_item16_20261208.py',
                         'lancar_item16_20261208.py', 'test_nsga3_item16_20261208.py', 'curvas_orcamento_item9_20261207.py',
                         'kpd_tempo_item11_20261208.py', 'amostragem_heuristica_item10_20261207.py',
                         'referencias_propostas_2x2_20261202.json', 'neutral_hypervolume.py', 'paired_analysis_guard.py',
                         'PROTOCOLO_PROPOSTO_ITEM16_20261208.md')] + [
    'experiments/article_vrppdtw/run_ablation_study.py', 'nsga2_v6_advanced.py', 'decodificador_v3.py',
    'src/route_schedule_optimizer.py', 'src/instance_readers/cordeau_reader.py',
    'scripts/analyze_objective_reduction_validation.py'] + [f'benchmarks/cordeau_darp/official/{i}' for i in INSTANCES]

proto = {
    'utc': datetime.now(timezone.utc).isoformat(),
    'status': 'frozen_before_data_local_hashes_not_independent_preregistration',
    'item': 'Péricles item 16: NSGA-III and 3D formulations',
    'decisions': 'Item chosen by the author on 8/12 (PROPOSTA_ITENS15A18_20261208.md §7); details of '
                 'PROTOCOLO_PROPOSTO_ITEM16_20261208.md accepted by the author; not an approval by Péricles',
    'grid': {'methods': ['factorial_2d_constraint', 'factorial_3d_constraint', 'nsga3_3d_constraint'],
             'objectives_3d': ['distancia', 'inconveniencia_passageiro', 'tempo_espera'], 'reference_divisions': 4,
             'instances': INSTANCES, 'seeds': list(range(42001, 42031)),
             'instance_dir': 'benchmarks/cordeau_darp/official', 'max_evaluations': 1000,
             'pinned_logical_cpus': [0, 2, 4, 6, 8, 10], 'runs': 540,
             'machine': '12th Gen Intel Core i7-12700H (6 performance cores with 2 threads each, 8 efficiency cores)'},
    'analysis': {'family': '12 exact paired two-sided Wilcoxon tests, per instance 3d-2d and nsga3-3d, primary HV (50%) '
                 'at 1000 evaluations, Holm m=12 alpha 0.05; non-evaluable instance p=1 for its 2 contrasts',
                 'hv_rule': 'points outside the fixed reference box excluded and counted (zero contribution)',
                 'caveat': '3D formulations optimize two of the three HV axes; HV favors them by construction',
                 'descriptive': 'bootstrap 10000 seed 42998; quartiles per method/arm; best distance; feasible candidates; '
                                'distinct points; outside counts; wall time; niching calls; nsga3-2d median (no test)',
                 'not': ['no TOST; non-significance is not equivalence', 'no test nsga3 vs 2d'],
                 'script': R + 'analisar_item16_20261208.py', 'run_once': True},
    'pilot': 'piloto_item16_20261208 (seed 49201, unpinned) is exploratory and not part of the analysis',
    'artifacts_sha256': {f: hashlib.sha256((ROOT / f).read_bytes()).hexdigest() for f in FILES},
}
with (HERE / 'PROTOCOLO_CONGELADO_ITEM16_20261208.json').open('x', encoding='utf-8') as f:
    json.dump(proto, f, indent=1, ensure_ascii=False)
print(hashlib.sha256((HERE / 'PROTOCOLO_CONGELADO_ITEM16_20261208.json').read_bytes()).hexdigest())
