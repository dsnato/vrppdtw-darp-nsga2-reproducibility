"""One experimental baseline run per new directory; not a confirmatory runner."""
from __future__ import annotations

import argparse
import hashlib
import json
import platform
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from experiments.article_vrppdtw.run_ablation_study import FactorialNSGA2
from experiments.ieee_access_readiness_review.neutral_evaluation_archive import write_evaluation_record
from experiments.ieee_access_readiness_review.simple_baseline_controls import initial_population_only, random_search
from experiments.ieee_access_readiness_review.control_resume_preflight import verify_complete_random_control
from experiments.ieee_access_readiness_review.protocol_freeze import enforce_protocol
from src.instance_readers.cordeau_reader import read_cordeau_instance


def digest(path): return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def save_new(path, data):
    with path.open('x', encoding='utf-8') as f:
        json.dump(data, f, indent=2, ensure_ascii=False, allow_nan=False)
        f.write('\n')


def control_context(instance_path, *, mode, seed, population, evaluations, max_attempts):
    if mode not in ('random', 'initial') or population <= 0 or evaluations <= 0 or max_attempts <= 0:
        raise ValueError('Invalid mode or limits')
    if mode == 'initial' and evaluations < population:
        raise ValueError('Initial population may not fit in evaluation budget')
    instance_path = Path(instance_path).resolve()
    if not instance_path.is_file(): raise FileNotFoundError(instance_path)
    sources = [instance_path, Path(__file__), ROOT / 'experiments/ieee_access_readiness_review/simple_baseline_controls.py',
        ROOT / 'experiments/ieee_access_readiness_review/neutral_evaluation_archive.py',
        ROOT / 'experiments/article_vrppdtw/run_ablation_study.py', ROOT / 'nsga2_v6_advanced.py',
        ROOT / 'decodificador_v3.py', ROOT / 'src/instance_readers/cordeau_reader.py']
    hashes = {str(p.relative_to(ROOT)) if p.is_relative_to(ROOT) else p.name: digest(p) for p in sources}
    config = {'mode': mode, 'seed': seed, 'population': population, 'max_evaluations': evaluations,
        'max_attempts': max_attempts if mode == 'random' else None, 'decoder': 'route_schedule_optimizer',
        'local_search': 0., 'alns': 0., 'ppdd': 0., 'cache': True}
    return instance_path, hashes, config


def execute(instance_path, output_dir, *, mode, seed, population, evaluations, max_attempts):
    instance_path, hashes, config = control_context(instance_path, mode=mode, seed=seed,
        population=population, evaluations=evaluations, max_attempts=max_attempts)
    output_dir = Path(output_dir)
    fingerprint = hashlib.sha256(json.dumps({'config': config, 'hashes': hashes}, sort_keys=True).encode()).hexdigest()
    output_dir.mkdir(parents=True, exist_ok=False)
    started = {'config': config, 'input_sha256': hashes, 'fingerprint': fingerprint,
        'python': platform.python_version(), 'status': 'started',
        'note': 'Separate experimental fingerprint; not equal to factorial runner fingerprint; not all dependencies covered.'}
    save_new(output_dir / 'started.json', started)
    try:
        instance = read_cordeau_instance(instance_path)
        solver = FactorialNSGA2(instance, pop_size=population, generations=1, seed=seed,
            decoder_mode='route_schedule_optimizer', max_evaluations=evaluations,
            prob_local_search=0., prob_alns=0., prob_ppdd=0.,
            objective_names=['distancia', 'inconveniencia_passageiro'], constraint_dominance=True)
        wall, cpu = time.perf_counter(), time.process_time()
        if mode == 'random':
            metrics = random_search(solver, target_evaluations=evaluations, max_attempts=max_attempts)
        else:
            _, metrics = initial_population_only(solver)
            metrics['status'] = 'initial_population_completed'
        wall, cpu = time.perf_counter() - wall, time.process_time() - cpu
        sidepath = output_dir / 'neutral_evaluated.json'
        sidecar = write_evaluation_record(solver.evaluated_candidates, sidepath, run_fingerprint=fingerprint)
        if metrics['recorded_candidates'] != sidecar['recorded_complete_candidates']:
            raise ValueError('Candidate count mismatch')
        result = {'config': config, 'metrics': metrics, 'fingerprint': fingerprint,
            'wall_seconds': wall, 'cpu_seconds': cpu, 'sidecar_sha256': digest(sidepath),
            'timing_scope': 'Control function only; excludes input reading, solver construction, serialization and validation.',
            'limitations': ['Experimental: route representatives require independent validation.',
                'Started/result/sidecar are not one atomic transaction; partial directory requires inspection.',
                'A fingerprint covers only listed sources; not all dependencies or execution environment.',
                'Initial population alone is not an equal-evaluation-budget baseline.',
                'Same seed does not guarantee identical random streams with another method.']}
        save_new(output_dir / 'result.json', result)
        return result
    except Exception as exc:
        save_new(output_dir / 'failed.json', {'type': type(exc).__name__, 'message': str(exc)})
        raise


def main():
    p = argparse.ArgumentParser()
    p.add_argument('--instance', required=True)
    p.add_argument('--output-dir', required=True)
    p.add_argument('--mode', required=True, choices=['random', 'initial'])
    p.add_argument('--seed', type=int, required=True)
    p.add_argument('--population', type=int, default=20)
    p.add_argument('--evaluations', type=int, required=True)
    p.add_argument('--max-attempts', type=int, default=10000)
    p.add_argument('--reuse-complete', action='store_true', help='Somente verifica e reutiliza resultado concluido; nao retoma interrupcao.')
    p.add_argument('--integrity-manifest', help='Manifesto dos artefatos concluidos e das fontes.')
    p.add_argument('--integrity-manifest-sha256', help='SHA-256 do manifesto guardado separadamente.')
    p.add_argument('--protocol', help='Protocolo congelado antes da execucao.')
    p.add_argument('--protocol-sha256', help='SHA-256 do protocolo guardado separadamente.')
    args = p.parse_args()
    if bool(args.protocol) != bool(args.protocol_sha256):
        p.error('--protocol e --protocol-sha256 devem ser informados juntos')
    if args.protocol:
        instance, sources, config = control_context(args.instance, mode=args.mode, seed=args.seed,
            population=args.population, evaluations=args.evaluations, max_attempts=args.max_attempts)
        required = [*(ROOT / name for name in sources),
            ROOT / 'experiments/ieee_access_readiness_review/protocol_freeze.py',
            ROOT / 'experiments/ieee_access_readiness_review/control_resume_preflight.py',
            ROOT / 'experiments/ieee_access_readiness_review/resume_manifest_preflight.py',
            ROOT / 'experiments/ieee_access_readiness_review/artifact_integrity_manifest.py',
            *sorted(ROOT.glob('*.py')), *sorted((ROOT / 'src').rglob('*.py'))]
        enforce_protocol(ROOT, args.protocol, expected_sha256=args.protocol_sha256,
            instance_paths=[instance], seeds=[args.seed], methods=[args.mode], budget=args.evaluations,
            parameters={'config': config, 'output_dir': str(Path(args.output_dir).resolve())},
            required_artifacts=required)
        print('[OK] Protocolo e arquivos listados verificados antes do controle.')
    if args.reuse_complete:
        if args.mode != 'random' or not args.integrity_manifest or not args.integrity_manifest_sha256:
            p.error('--reuse-complete exige modo random, manifesto e SHA-256')
        _, sources, config = control_context(args.instance, mode=args.mode, seed=args.seed,
            population=args.population, evaluations=args.evaluations, max_attempts=args.max_attempts)
        outcome = verify_complete_random_control(ROOT, args.output_dir, manifest=args.integrity_manifest,
            manifest_sha256=args.integrity_manifest_sha256, expected_config=config, expected_sources=sources)
        print(json.dumps({'mode': args.mode, 'reuse': outcome}, ensure_ascii=False))
        return
    if args.integrity_manifest or args.integrity_manifest_sha256:
        p.error('Manifesto de conclusao so pode ser usado com --reuse-complete')
    result = execute(args.instance, args.output_dir, mode=args.mode, seed=args.seed,
                     population=args.population, evaluations=args.evaluations, max_attempts=args.max_attempts)
    print(json.dumps({'mode': args.mode, 'metrics': result['metrics']}, ensure_ascii=False))


if __name__ == '__main__': main()
