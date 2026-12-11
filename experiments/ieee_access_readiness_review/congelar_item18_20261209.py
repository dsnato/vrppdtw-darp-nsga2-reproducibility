"""Writes PROTOCOLO_CONGELADO_ITEM18_20261209.json once (exclusive creation): grid, analysis decision and SHA-256 of
every file the campaign and the analysis depend on. Local hashes, not an independent preregistration.
Run ONLY after (1) the author accepted PROTOCOLO_PROPOSTO_ITEM18_20261209.md (adjust F2_VARIANTS / SEEDS / HV_RULE
below to the accepted decisions BEFORE running), and (2) referencias_item18_20261209.json was fixed from the pilot.
"""
import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
R = 'experiments/ieee_access_readiness_review/'
F1 = ['a2-20', 'b2-20', 'a3-30', 'b3-30', 'a5-40', 'b5-40']
F2_VARIANTS = ['a2-16-tw15', 'a3-24-tw15', 'a4-32-tw15', 'b2-16-tw15', 'b3-24-tw15', 'b4-32-tw15']  # accepted 10/12
SEEDS = list(range(48001, 48031))
HV_RULE = ('points outside the box excluded and counted (items 11 and 16); empty run has HV 0; reserve box for an '
           'instance without pilot points: per-axis maxima of all its campaign points, both methods pooled, same margins')
INSTANCE_FILES = ['benchmarks/cordeau_darp/official/' + i for i in F1] + \
                 ['benchmarks/cordeau_darp/janelas_apertadas_20261209/' + v for v in F2_VARIANTS]
FILES = [R + f for f in (
    'executar_item18_20261209.py', 'lancar_item18_20261209.py', 'analisar_item18_20261209.py',
    'fixar_caixas_item18_20261209.py', 'gerar_janelas_apertadas_item18_20261209.py',
    'verificar_janelas_item18_20261209.py', 'test_item18_20261209.py', 'verificacao_janelas_item18_20261209/resumo.json', 'referencias_item18_20261209.json',
    'PROTOCOLO_PROPOSTO_ITEM18_20261209.md', 'formulacoes_item16_20261208.py',
    'amostragem_heuristica_item10_20261207.py', 'kpd_tempo_item11_20261208.py', 'neutral_hypervolume.py',
    'paired_analysis_guard.py')] + [
    'experiments/article_vrppdtw/run_ablation_study.py', 'nsga2_v6_advanced.py', 'decodificador_v3.py',
    'src/route_schedule_optimizer.py', 'src/independent_route_validator.py', 'src/instance_readers/cordeau_reader.py',
    'src/problem_instance.py', 'benchmarks/cordeau_darp/janelas_apertadas_20261209/manifesto_geracao.json'] + \
    INSTANCE_FILES


def main():
    refs = json.loads((HERE / 'referencias_item18_20261209.json').read_text(encoding='utf-8'))['instances']
    reserve = [i for i in F1 + F2_VARIANTS if 'proposed_primary_50_percent' not in refs.get(i, {})]
    if any(i in F2_VARIANTS for i in reserve):
        raise SystemExit(f'F2 variant without pilot box: {reserve}')
    proto = {
        'utc': datetime.now(timezone.utc).isoformat(),
        'status': 'frozen_before_data_local_hashes_not_independent_preregistration',
        'item': 'Péricles item 18: more Cordeau instances and tight time windows',
        'decisions': 'Scope chosen by the author on 8/12 (PROPOSTA_ITENS15A18_20261208.md §7); proposal accepted by the '
                     'author; after the pilot, the author accepted on 10/12 ("Aceito as duas") F2 = tw15 variants '
                     'and keeping b2-20/b3-30 with the reserve box; not an approval by Péricles',
        'grid': {'f1_instances': F1, 'f2_variants': F2_VARIANTS, 'seeds': SEEDS, 'max_evaluations': 1000,
                 'methods': ['heuristic_sampling', 'factorial_2d_constraint'], 'pinned_logical_cpus': [0, 2, 4, 6, 8, 10],
                 'jobs': 2 * len(SEEDS) * (len(F1) + len(F2_VARIANTS)),
                 'machine': '12th Gen Intel Core i7-12700H (6 performance cores with 2 threads each, 8 efficiency cores)'},
        'analysis': {'comparison': 'item 10: heuristic_sampling (left) vs factorial_2d_constraint (right)',
                     'metric': 'primary HV (50% box) of distinct feasible (distance, total time, waiting) points',
                     'hv_rule': HV_RULE, 'test': 'exact two-sided paired Wilcoxon, Holm within F1 and within F2, alpha 0.05',
                     'not_evaluable': 'any of the 60 runs missing or inconsistent -> p = 1, family size kept',
                     'descriptive': 'paired percentile bootstrap of the median difference (10000, seed 48999), '
                                    'quartiles, sensitivity box, outside counts, feasible candidates, best distance, time',
                     'caveats': ['non-significance is not equivalence; no TOST', 'pairing by seed is nominal',
                                 'boxes fixed from a 2-seed exploratory pilot', 'F2 instances are synthetic, derived '
                                 'from Cordeau by a stated rule; not benchmarks'],
                     'script': R + 'analisar_item18_20261209.py', 'run_once': True},
        'pilot': 'piloto_item18_20261209 (seeds 47001-47002) is exploratory, used only for the boxes and cost',
        'reserve_box_instances': reserve,
        'feasibility_findings': {'decoder_no_feasible_in_pilot': ['b2-20', 'b3-30'],
                                 'b2-20_exact_optimum_audited': 332.6382491669241,
                                 'tw0_proved_infeasible': ['b2-16-tw0', 'b3-24-tw0'],
                                 'verification': R + 'verificacao_janelas_item18_20261209/resumo.json'},
        'artifacts_sha256': {f: hashlib.sha256((ROOT / f).read_bytes()).hexdigest() for f in FILES},
    }
    with (HERE / 'PROTOCOLO_CONGELADO_ITEM18_20261209.json').open('x', encoding='utf-8') as f:
        json.dump(proto, f, indent=1, ensure_ascii=False)
    print(hashlib.sha256((HERE / 'PROTOCOLO_CONGELADO_ITEM18_20261209.json').read_bytes()).hexdigest(), len(FILES))


if __name__ == '__main__':
    main()
