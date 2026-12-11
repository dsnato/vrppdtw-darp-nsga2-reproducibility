"""Writes PROTOCOLO_CONGELADO_ITEM15_20261209.json once (exclusive creation) with the grid, the analysis decision and
the SHA-256 of every file the campaign and the analysis depend on. Local hashes, not an independent preregistration.
Run only after the author accepted PROTOCOLO_PROPOSTO_ITEM15_20261209.md (accepted 9/12/2026)."""
import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
R = 'experiments/ieee_access_readiness_review/'
INSTANCE_PATHS = {'v9_ufrpe': 'instances/v9_ufrpe.txt', 'a2-16': 'benchmarks/cordeau_darp/official/a2-16',
                  'b2-16': 'benchmarks/cordeau_darp/official/b2-16'}
POOLS = {i: R + f'piloto_item15_20261209/pool_{i}.json' for i in INSTANCE_PATHS}
FILES = [R + f for f in (
    'fronteira_epsilon_item15_20261209.py', 'enumerar_frente_item15_20261209.py', 'nsga2_rotas_item15_20261209.py',
    'analisar_item15_20261209.py', 'lancar_item15_20261209.py', 'test_item15_20261209.py',
    'PROTOCOLO_PROPOSTO_ITEM15_20261209.md', 'formulacoes_item16_20261208.py', 'nsga3_item16_20261208.py',
    'curvas_orcamento_item9_20261207.py', 'kpd_tempo_item11_20261208.py',
    'resultado_item16/sha256_campanha_item16.txt')] + [
    'experiments/article_vrppdtw/run_ablation_study.py', 'nsga2_v6_advanced.py', 'decodificador_v3.py',
    'src/route_schedule_optimizer.py', 'src/passenger_service_metrics.py', 'src/independent_route_validator.py',
    'src/instance_readers/cordeau_reader.py', 'src/problem_instance.py', 'instances/v9_ufrpe_matrix.json'] + \
    list(INSTANCE_PATHS.values()) + list(POOLS.values())

proto = {
    'utc': datetime.now(timezone.utc).isoformat(),
    'status': 'frozen_before_data_local_hashes_not_independent_preregistration',
    'item': 'Péricles item 15: exact epsilon-constraint front (distance x passenger inconvenience) and IGD+',
    'decisions': 'Item and scope chosen by the author on 8/12 (PROPOSTA_ITENS15A18_20261208.md §7); the 5 '
                 'recommendations of PROTOCOLO_PROPOSTO_ITEM15_20261209.md accepted by the author on 9/12 without '
                 'change; not an approval by Péricles',
    'grid': {'instances': list(INSTANCE_PATHS), 'instance_paths': INSTANCE_PATHS, 'pools': POOLS,
             'front': {'method': 'lexicographic epsilon-constraint, min distance s.t. I<=eps then min I s.t. D<=D1',
                       'delta': 0.01, 'time_limit_per_stage_seconds': 600, 'mip_rel_gap': 0.0, 'mip_abs_gap': 1e-6,
                       'solver': 'HiGHS 1.16, 1 thread', 'certified': 'both stages Optimal and routes independently valid',
                       'warm_starts': 'frozen pools only (current pipeline, seed 45001), never front points'},
             'nsga2': {'method': 'factorial_2d_constraint (item-16 runner)', 'max_evaluations': 1000,
                       'seeds': list(range(42001, 42031)), 'records': 'every feasible candidate: distance, decoder '
                       'inconvenience, routes; every distinct route set rescheduled by the fixed-route model'},
             'seeds': list(range(42001, 42031)), 'pinned_logical_cpus': [0, 2, 4, 6, 8, 10], 'jobs': 93,
             'machine': '12th Gen Intel Core i7-12700H (6 performance cores with 2 threads each, 8 efficiency cores)'},
    'analysis': {'type': 'descriptive only, no statistical test (one method against a fixed reference)',
                 'readings': {'a': 'nondominated (distance, decoder inconvenience) over feasible candidates',
                              'b': 'nondominated (distance, rescheduled inconvenience) over distinct feasible route sets'},
                 'metrics': ['IGD+ normalized by the certified front ideal/nadir (Ishibuchi et al. 2015)',
                             'coverage of certified points, relative tolerance 1e-6 per objective',
                             'best-distance gap to the exact minimum distance', 'median and quartiles over 30 seeds',
                             'same metrics for the union of the 30 runs', 'item-16 curve identity for a2-16 and b2-16'],
                 'caveats': ['exact = optimal for this MIP and solver tolerances, not an independent proof',
                             'decoder builds adjacent pickup-delivery blocks; part of the exact front may be unreachable',
                             'reading a mixes routes and heuristic scheduling; reading b isolates routes',
                             'points with I within delta below the previous point may be skipped',
                             'v9 matrix provenance not established',
                             'IGD+ against the exact front is distance to a reference of this model, not a ranking'],
                 'script': R + 'analisar_item15_20261209.py', 'run_once': True},
    'pilot': 'piloto_item15_20261209 (endpoints, one eps point and the warm-start pools) is exploratory',
    'artifacts_sha256': {f: hashlib.sha256((ROOT / f).read_bytes()).hexdigest() for f in FILES},
}
with (HERE / 'PROTOCOLO_CONGELADO_ITEM15_20261209.json').open('x', encoding='utf-8') as f:
    json.dump(proto, f, indent=1, ensure_ascii=False)
print(hashlib.sha256((HERE / 'PROTOCOLO_CONGELADO_ITEM15_20261209.json').read_bytes()).hexdigest(), len(FILES))
