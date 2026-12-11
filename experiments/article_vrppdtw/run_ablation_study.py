from __future__ import annotations

import argparse
import csv
import hashlib
from datetime import datetime, timezone
import json
import math
import os
import platform
import random
import statistics
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from nsga2_constraint_surrogate import NSGA2ConstraintSurrogate
from nsga2_v6_advanced import EvaluationBudgetReached, NSGA2Advanced, salvar_results_advanced
from src.instance_readers.cordeau_reader import read_cordeau_instance
from experiments.ieee_access_readiness_review.neutral_evaluation_archive import write_evaluation_record
from experiments.ieee_access_readiness_review.resume_manifest_preflight import verify_resume_preflight
from experiments.ieee_access_readiness_review.protocol_freeze import enforce_protocol

EXP_DIR = Path(__file__).resolve().parent
RESULT_DIR = EXP_DIR / "ablation_results"


def runtime_environment() -> dict:
    """Return auditable, non-sensitive provenance for fair within-machine timing."""
    try:
        commit = subprocess.check_output(
            ["git", "rev-parse", "HEAD"], cwd=ROOT, text=True, stderr=subprocess.DEVNULL
        ).strip()
    except (OSError, subprocess.SubprocessError):
        commit = "unavailable"
    return {
        "python_version": sys.version.split()[0],
        "platform": platform.platform(),
        "processor": platform.processor() or "unavailable",
        "logical_cpu_count": os.cpu_count(),
        "code_commit": commit,
        "timing_scope": "solver.evoluir only; excludes instance parsing and JSON serialization",
        "timing_clock": "time.perf_counter (wall) and time.process_time (CPU)",
    }


class FactorialNSGA2(NSGA2Advanced):
    """Common evolutionary loop; vary only objective vector and dominance."""

    def __init__(self, *args, objective_names, constraint_dominance, **kwargs):
        super().__init__(*args, **kwargs)
        self.objective_names = tuple(objective_names)
        self.constraint_dominance = constraint_dominance
        self.constraint_comparison_counts = {"total": 0, "feasibility_decisive": 0, "violation_decisive": 0}
        self.execution_log["parameters"]["objectives"] = list(self.objective_names)
        self.execution_log["parameters"]["constraint_dominance"] = constraint_dominance

    def domina(self, a, b):
        self.constraint_comparison_counts["total"] += 1
        if self.constraint_dominance:
            if a.viavel != b.viavel:
                self.constraint_comparison_counts["feasibility_decisive"] += 1
                return a.viavel
            if not a.viavel and not b.viavel:
                if a.violacoes_ponderado != b.violacoes_ponderado:
                    self.constraint_comparison_counts["violation_decisive"] += 1
                return a.violacoes_ponderado < b.violacoes_ponderado
        av = [getattr(a, name) for name in self.objective_names]
        bv = [getattr(b, name) for name in self.objective_names]
        return all(x <= y for x, y in zip(av, bv)) and any(x < y for x, y in zip(av, bv))

    def selecionar_torneio(self, populacao):
        a, b = random.sample(populacao, 2)
        if a.rank != b.rank:
            return a if a.rank < b.rank else b
        if a.crowding_distance != b.crowding_distance:
            return a if a.crowding_distance > b.crowding_distance else b
        return random.choice((a, b))

    def calcular_crowding_distance(self, populacao, indices):
        if not indices:
            return
        for idx in indices:
            populacao[idx].crowding_distance = 0.0
        for name in self.objective_names:
            ordered = sorted(indices, key=lambda i: getattr(populacao[i], name))
            low, high = getattr(populacao[ordered[0]], name), getattr(populacao[ordered[-1]], name)
            if high - low < 1e-12:
                continue
            populacao[ordered[0]].crowding_distance = float('inf')
            populacao[ordered[-1]].crowding_distance = float('inf')
            for pos in range(1, len(ordered) - 1):
                populacao[ordered[pos]].crowding_distance += (
                    getattr(populacao[ordered[pos + 1]], name) - getattr(populacao[ordered[pos - 1]], name)
                ) / (high - low)


class NSGA2Advanced2D(NSGA2Advanced):
    """NSGA-II com selecao 2D, sem regra explicita de constraint-domination."""

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.execution_log["parameters"]["algorithm"] = "NSGA-II Advanced 2D"
        self.execution_log["parameters"]["objectives"] = ["distance", "weighted_violations"]

    def _objetivos_2d(self, sol):
        return (sol.distancia, sol.violacoes_ponderado)

    def domina(self, a, b) -> bool:
        obj_a = self._objetivos_2d(a)
        obj_b = self._objetivos_2d(b)
        return all(x <= y for x, y in zip(obj_a, obj_b)) and any(x < y for x, y in zip(obj_a, obj_b))

    def calcular_crowding_distance(self, populacao, indices):
        for idx in indices:
            populacao[idx].crowding_distance = 0.0
        for obj_name in ["distancia", "violacoes_ponderado"]:
            indices_ord = sorted(indices, key=lambda i: getattr(populacao[i], obj_name))
            populacao[indices_ord[0]].crowding_distance = float("inf")
            populacao[indices_ord[-1]].crowding_distance = float("inf")
            obj_min = getattr(populacao[indices_ord[0]], obj_name)
            obj_max = getattr(populacao[indices_ord[-1]], obj_name)
            if abs(obj_max - obj_min) < 1e-12:
                continue
            for pos in range(1, len(indices_ord) - 1):
                curr = indices_ord[pos]
                prev_i = indices_ord[pos - 1]
                next_i = indices_ord[pos + 1]
                populacao[curr].crowding_distance += (
                    getattr(populacao[next_i], obj_name) - getattr(populacao[prev_i], obj_name)
                ) / (obj_max - obj_min)


METHODS = {
    **{
        f"factorial_{dimension}_{rule}": {
            "description": f"Ablacao: {dimension}, dominancia {rule}, loop comum.",
            "solver": "factorial", "local_search": 0.0, "alns": 0.0,
            "surrogate_filter": None,
            "objective_names": (["distancia", "inconveniencia_passageiro"] if dimension == "2d" else
                ["distancia", "inconveniencia_passageiro", "num_rotas", "tempo_total", "tempo_espera"]),
            "constraint_dominance": rule == "constraint",
        }
        for dimension in ("2d", "5d") for rule in ("pareto", "constraint")
    },
    "baseline_nsga2": {
        "description": "NSGA-II original, sem busca local, sem ALNS e sem surrogate.",
        "solver": "advanced",
        "local_search": 0.0,
        "alns": 0.0,
        "surrogate_filter": None,
    },
    "advanced_2d": {
        "description": "NSGA-II original reduzido para 2 objetivos, sem constraint-domination explicita.",
        "solver": "advanced_2d",
        "local_search": 0.0,
        "alns": 0.0,
        "surrogate_filter": None,
    },
    "constraint_only": {
        "description": "Dominancia restrita em 2 objetivos, sem busca local, sem ALNS e sem filtro surrogate.",
        "solver": "constraint",
        "local_search": 0.0,
        "alns": 0.0,
        "surrogate_filter": 0.0,
    },
    "constraint_local_search": {
        "description": "Dominancia restrita em 2 objetivos com busca local/ALNS, sem filtro surrogate.",
        "solver": "constraint",
        "local_search": 0.12,
        "alns": 0.06,
        "surrogate_filter": 0.0,
    },
    "constraint_lite_search": {
        "description": "Dominancia restrita com intensificacao leve: busca local/ALNS reduzidos para melhorar distancia com baixo custo adicional.",
        "solver": "constraint",
        "local_search": 0.05,
        "alns": 0.02,
        "ppdd": 0.0,
        "pd_pattern_max_k": 2,
        "surrogate_filter": 0.0,
    },
    "constraint_ppdd_search": {
        "description": "Dominancia restrita com intensificacao leve e operador PPDD opt-in.",
        "solver": "constraint",
        "local_search": 0.05,
        "alns": 0.02,
        "ppdd": 0.25,
        "pd_pattern_max_k": 2,
        "surrogate_filter": 0.0,
    },
    "constraint_kpd3_search": {
        "description": "Dominancia restrita com intensificacao leve e operador k-PD ate PPPDDD.",
        "solver": "constraint",
        "local_search": 0.05,
        "alns": 0.02,
        "ppdd": 0.25,
        "pd_pattern_max_k": 3,
        "surrogate_filter": 0.0,
    },
    "constraint_kpd4_search": {
        "description": "Dominancia restrita com intensificacao leve e operador k-PD ate PPPPDDDD.",
        "solver": "constraint",
        "local_search": 0.05,
        "alns": 0.02,
        "ppdd": 0.25,
        "pd_pattern_max_k": 4,
        "surrogate_filter": 0.0,
    },
    "constraint_kpd_capacity_search": {
        "description": "Dominancia restrita com intensificacao k-PD adaptativa: testa PPDD ate o maior bloco permitido pela capacidade do veiculo, amostrando ordens de entrega quando k e grande.",
        "solver": "constraint",
        "local_search": 0.05,
        "alns": 0.02,
        "ppdd": 0.25,
        "pd_pattern_max_k": 0,
        "surrogate_filter": 0.0,
    },
    "constraint_adaptive_lite_search": {
        "description": "Dominancia restrita com intensificacao leve adaptativa acionada por estagnacao ou baixa diversidade.",
        "solver": "constraint",
        "local_search": 0.05,
        "alns": 0.02,
        "surrogate_filter": 0.0,
        "local_search_activation_mode": "adaptive",
        "local_search_activation_warmup_ratio": 0.25,
        "local_search_activation_patience": 2,
        "local_search_activation_diversity_threshold": 0.60,
    },
    "constraint_medium_lite_search": {
        "description": "Dominancia restrita com intensificacao leve apenas em instancias de 32 requisicoes.",
        "solver": "constraint",
        "local_search": 0.05,
        "alns": 0.02,
        "surrogate_filter": 0.0,
        "local_search_min_requests": 32,
        "local_search_max_requests": 32,
    },
    "full_surrogate": {
        "description": "Metodo completo: dominancia restrita, busca local/ALNS e surrogate.",
        "solver": "constraint",
        "local_search": 0.12,
        "alns": 0.06,
        "surrogate_filter": 0.25,
    },
    "surrogate_quality": {
        "description": "Surrogate adaptativo priorizando qualidade: sem limite pratico no filtro final.",
        "solver": "constraint",
        "local_search": 0.12,
        "alns": 0.06,
        "surrogate_filter": 0.25,
        "surrogate_final_max_queries_per_gen": 0,
    },
    "surrogate_efficiency": {
        "description": "Surrogate adaptativo priorizando eficiencia: limite final igual ao tamanho da populacao.",
        "solver": "constraint",
        "local_search": 0.12,
        "alns": 0.06,
        "surrogate_filter": 0.25,
        "surrogate_final_max_queries_per_gen": None,
    },
    "surrogate_selective": {
        "description": "Surrogate acionado seletivamente por estagnacao ou baixa viabilidade.",
        "solver": "constraint",
        "local_search": 0.12,
        "alns": 0.06,
        "surrogate_filter": 0.25,
        "surrogate_final_max_queries_per_gen": 0,
        "surrogate_activation_mode": "selective",
        "surrogate_activation_warmup_ratio": 0.20,
        "surrogate_activation_patience": 2,
    },
    "surrogate_selective_fast": {
        "description": "Surrogate seletivo de baixo custo: menos busca local/ALNS e filtro mais conservador.",
        "solver": "constraint",
        "local_search": 0.08,
        "alns": 0.03,
        "surrogate_filter": 0.10,
        "surrogate_final_max_queries_per_gen": None,
        "surrogate_activation_mode": "selective",
        "surrogate_activation_warmup_ratio": 0.35,
        "surrogate_activation_patience": 4,
        "surrogate_activation_feasible_threshold": 0.50,
        "surrogate_activation_diversity_threshold": 0.45,
        "surrogate_high_diversity_filter_multiplier": 0.50,
        "surrogate_low_diversity_filter_multiplier": 0.80,
        "surrogate_refinement_audit": 0.05,
        "surrogate_prefilter_min_confidence": 0.60,
        "surrogate_prefilter_start_ratio": 0.35,
        "surrogate_prefilter_max_skips_per_gen": 10,
    },
}


def register_surrogate_rate_methods(rates: list[float]) -> None:
    for rate in rates:
        safe_rate = int(round(rate * 1000))
        name = f"surrogate_r{safe_rate:03d}"
        METHODS[name] = {
            "description": (
                "Metodo completo com taxa de filtro surrogate "
                f"{rate:.2f}: dominancia restrita, busca local/ALNS e surrogate."
            ),
            "solver": "constraint",
            "local_search": 0.12,
            "alns": 0.06,
            "surrogate_filter": float(rate),
        }


def extract_best(result: dict) -> dict:
    pareto = result.get("pareto_front", [])
    feasible = [p for p in pareto if p.get("viavel")]
    candidates = feasible or pareto
    if not candidates:
        return {}
    return min(candidates, key=lambda p: (float(p.get("violacoes", 0.0)), float(p.get("distancia", math.inf))))


def output_paths(instance_path: Path, method_name: str, seed: int) -> tuple[Path, Path]:
    output_dir = RESULT_DIR / instance_path.stem / method_name
    return output_dir, output_dir / f"seed_{seed}_results.json"


def row_from_result(instance_path: Path, method_name: str, seed: int, result: dict, runtime_fallback: float = 0.0) -> dict:
    best = extract_best(result)
    metadata = result.get("metadata", {}).get("execution_metadata", {})
    surrogate = metadata.get("surrogate", {}) if isinstance(metadata, dict) else {}
    return {
        "instance": instance_path.stem,
        "method": method_name,
        "seed": seed,
        "feasible": bool(best.get("viavel", False)),
        "distance": float(best.get("distancia", math.inf)),
        "violations": float(best.get("violacoes", math.inf)),
        "weighted_violations": float(best.get("violacoes_ponderadas", math.inf)),
        "vehicles": int(best.get("num_rotas", 0)),
        "waiting": float(best.get("tempo_espera", 0.0)),
        "total_time": float(best.get("tempo_total", 0.0)),
        "pareto_size": len(result.get("pareto_front", [])),
        "evaluations": int(metadata.get("evaluations", 0) or 0),
        "saved_evaluations": int(surrogate.get("saved_evaluations", 0) or 0),
        "surrogate_refinement_filtered": int(metadata.get("surrogate_refinement_filtered", 0) or 0),
        "surrogate_final_filtered": int(metadata.get("surrogate_final_filtered", 0) or 0),
        "surrogate_refinements_skipped": int(metadata.get("surrogate_refinements_skipped", 0) or 0),
        "surrogate_final_queries_skipped": int(metadata.get("surrogate_final_queries_skipped", 0) or 0),
        "surrogate_cache_hits": int(metadata.get("surrogate_cache_hits", 0) or 0),
        "surrogate_cache_misses": int(metadata.get("surrogate_cache_misses", 0) or 0),
        "surrogate_active_generations": int(metadata.get("surrogate_active_generations", 0) or 0),
        "surrogate_inactive_generations": int(metadata.get("surrogate_inactive_generations", 0) or 0),
        "surrogate_calls_skipped_by_gate": int(metadata.get("surrogate_calls_skipped_by_gate", 0) or 0),
        "local_search_active_generations": int(metadata.get("local_search_active_generations", 0) or 0),
        "local_search_inactive_generations": int(metadata.get("local_search_inactive_generations", 0) or 0),
        "local_search_calls_skipped_by_gate": int(metadata.get("local_search_calls_skipped_by_gate", 0) or 0),
        "surrogate_last_diversity": float(metadata.get("surrogate_last_diversity", 0.0) or 0.0),
        "surrogate_effective_filter_rate": float(metadata.get("surrogate_effective_filter_rate", 0.0) or 0.0),
        "runtime_seconds": float(metadata.get("runtime_seconds", runtime_fallback) or runtime_fallback),
        "cpu_seconds": float(metadata.get("cpu_seconds", 0.0) or 0.0),
        "ppdd_attempted": int(metadata.get("ppdd_attempted", 0) or 0),
        "ppdd_evaluated_candidates": int(metadata.get("ppdd_evaluated_candidates", 0) or 0),
        "ppdd_feasible_candidates": int(metadata.get("ppdd_feasible_candidates", 0) or 0),
        "ppdd_improvements": int(metadata.get("ppdd_improvements", 0) or 0),
        "kpd_attempted_by_pattern": json.dumps(metadata.get("kpd_attempted_by_pattern", {}), sort_keys=True),
        "kpd_evaluated_by_pattern": json.dumps(metadata.get("kpd_evaluated_by_pattern", {}), sort_keys=True),
        "kpd_feasible_by_pattern": json.dumps(metadata.get("kpd_feasible_by_pattern", {}), sort_keys=True),
        "kpd_improvements_by_pattern": json.dumps(metadata.get("kpd_improvements_by_pattern", {}), sort_keys=True),
    }


def run_fingerprint(instance_path: Path, method_name: str, seed: int, args) -> str:
    """Bind resume to actual workspace code, input data, and run parameters."""
    options = {k: v for k, v in vars(args).items() if k not in {"resume", "collect_only", "output_dir", "integrity_manifest", "integrity_manifest_sha256", "protocol", "protocol_sha256"}}
    digest = hashlib.sha256()
    digest.update(json.dumps({"options": options, "method": method_name, "seed": seed}, sort_keys=True).encode())
    for path in [instance_path, Path(__file__), ROOT / 'experiments/ieee_access_readiness_review/neutral_evaluation_archive.py', *sorted(ROOT.glob("*.py")), *sorted((ROOT / "src").rglob("*.py"))]:
        digest.update(str(path.relative_to(ROOT) if path.is_relative_to(ROOT) else path).encode())
        digest.update(path.read_bytes())
    return digest.hexdigest()


def load_existing_row(instance_path: Path, method_name: str, seed: int, args) -> dict | None:
    output_dir, output = output_paths(instance_path, method_name, seed)
    sidecar = output_dir / f"seed_{seed}_neutral_evaluated.json"
    if METHODS[method_name]['solver'] == 'factorial' and output.exists() != sidecar.exists():
        raise RuntimeError(f"Par incompleto: {output} / {sidecar}. Arquivos preservados; use outro diretorio ou inspecione manualmente.")
    if not output.exists():
        return None
    manifest = getattr(args, "integrity_manifest", None)
    manifest_hash = getattr(args, "integrity_manifest_sha256", None)
    if bool(manifest) != bool(manifest_hash):
        raise RuntimeError("Informe o manifesto e o SHA-256 confiavel juntos.")
    if manifest:
        required = [instance_path, Path(__file__), ROOT / 'experiments/ieee_access_readiness_review/neutral_evaluation_archive.py',
                    ROOT / 'experiments/ieee_access_readiness_review/resume_manifest_preflight.py',
                    ROOT / 'experiments/ieee_access_readiness_review/artifact_integrity_manifest.py',
                    *sorted(ROOT.glob('*.py')), *sorted((ROOT / 'src').rglob('*.py')), output]
        if METHODS[method_name]['solver'] == 'factorial':
            required.append(sidecar)
        verify_resume_preflight(ROOT, manifest, expected_manifest_sha256=manifest_hash, required_paths=required)
    try:
        result = json.loads(output.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise RuntimeError(f"Resultado existente invalido, preservado: {output}") from exc
    if not args.collect_only or manifest:
        metadata = result.get("metadata", {}).get("execution_metadata", {})
        if metadata.get("run_fingerprint") != run_fingerprint(instance_path, method_name, seed, args):
            raise RuntimeError(f"Resultado existente sem fingerprint compativel: {output}. Use outro diretorio; arquivo preservado.")
    if METHODS[method_name]['solver'] == 'factorial':
        try:
            neutral = json.loads(sidecar.read_text(encoding='utf-8'))
            metadata = result['metadata']['execution_metadata']
            if (neutral.get('run_fingerprint') != metadata.get('run_fingerprint') or
                not neutral.get('run_fingerprint') or
                neutral.get('definition') != ['distancia', 'tempo_total', 'tempo_espera'] or
                neutral.get('unique_feasible_points') != len(neutral['points'])):
                raise ValueError('sidecar incompatible')
        except (OSError, ValueError, KeyError, TypeError) as exc:
            raise RuntimeError(f"Sidecar invalido ou incompatível: {sidecar}; arquivos preservados") from exc
    return row_from_result(instance_path, method_name, seed, result)


def run_method(instance_path: Path, method_name: str, seed: int, args) -> dict:
    method = METHODS[method_name]
    if args.resume or args.collect_only:
        existing = load_existing_row(instance_path, method_name, seed, args)
        if existing is not None:
            print(f"[SKIP] {instance_path.name} method={method_name} seed={seed}")
            return existing
        if args.collect_only:
            print(f"[MISS] {instance_path.name} method={method_name} seed={seed}")
            return {}

    output_dir, output = output_paths(instance_path, method_name, seed)
    sidecar = output_dir / f"seed_{seed}_neutral_evaluated.json"
    if output.exists() or (method['solver'] == 'factorial' and sidecar.exists()):
        raise RuntimeError(f"Saida ja existe: {output} ou sidecar. Nenhum arquivo sera sobrescrito.")

    instance = read_cordeau_instance(instance_path)
    started_at = datetime.now(timezone.utc).isoformat()
    started = time.perf_counter()
    cpu_started = time.process_time()

    if method["solver"] in {"advanced", "advanced_2d", "factorial"}:
        solver_class = (FactorialNSGA2 if method["solver"] == "factorial" else
                        NSGA2Advanced2D if method["solver"] == "advanced_2d" else NSGA2Advanced)
        factorial_options = ({"objective_names": method["objective_names"],
                              "constraint_dominance": method["constraint_dominance"]}
                             if method["solver"] == "factorial" else {})
        solver = solver_class(
            instance,
            pop_size=args.pop_size,
            generations=args.generations,
            instance_path=str(instance_path),
            seed=seed,
            prob_local_search=method["local_search"],
            prob_alns=method["alns"],
            prob_ppdd=method.get("ppdd", 0.0),
            ppdd_attempts=args.ppdd_attempts,
            pd_pattern_max_k=method.get("pd_pattern_max_k", 2),
            local_search_attempts=args.local_search_attempts,
            max_archive_size=args.max_archive_size,
            max_evaluations=args.max_evaluations,
            decoder_mode=("route_schedule_optimizer" if method["solver"] == "factorial" else "legacy"),
            **factorial_options,
        )
    else:
        solver = NSGA2ConstraintSurrogate(
            instance,
            pop_size=args.pop_size,
            generations=args.generations,
            instance_path=str(instance_path),
            seed=seed,
            prob_local_search=method["local_search"],
            prob_alns=method["alns"],
            prob_ppdd=method.get("ppdd", 0.0),
            ppdd_attempts=args.ppdd_attempts,
            pd_pattern_max_k=method.get("pd_pattern_max_k", 2),
            local_search_attempts=args.local_search_attempts,
            max_archive_size=args.max_archive_size,
            max_evaluations=args.max_evaluations,
            surrogate_min_samples=max(10, args.pop_size // 2),
            surrogate_filter_rate=float(method["surrogate_filter"]),
            surrogate_random_audit=1.0 if float(method["surrogate_filter"]) == 0.0 else 0.20,
            surrogate_prefilter_refinement=not args.disable_surrogate_prefilter,
            surrogate_refinement_audit=method.get("surrogate_refinement_audit", args.surrogate_refinement_audit),
            surrogate_prefilter_min_confidence=method.get(
                "surrogate_prefilter_min_confidence", args.surrogate_prefilter_min_confidence
            ),
            surrogate_prefilter_distance_margin=method.get(
                "surrogate_prefilter_distance_margin", args.surrogate_prefilter_distance_margin
            ),
            surrogate_prefilter_violation_margin=method.get(
                "surrogate_prefilter_violation_margin", args.surrogate_prefilter_violation_margin
            ),
            surrogate_prefilter_start_ratio=method.get(
                "surrogate_prefilter_start_ratio", args.surrogate_prefilter_start_ratio
            ),
            surrogate_prefilter_max_skips_per_gen=method.get(
                "surrogate_prefilter_max_skips_per_gen", args.surrogate_prefilter_max_skips_per_gen
            ),
            surrogate_final_max_queries_per_gen=(
                method.get("surrogate_final_max_queries_per_gen")
                if "surrogate_final_max_queries_per_gen" in method
                else args.surrogate_final_max_queries_per_gen
            ),
            surrogate_activation_mode=method.get("surrogate_activation_mode", args.surrogate_activation_mode),
            surrogate_activation_warmup_ratio=method.get(
                "surrogate_activation_warmup_ratio", args.surrogate_activation_warmup_ratio
            ),
            surrogate_activation_patience=method.get(
                "surrogate_activation_patience", args.surrogate_activation_patience
            ),
            surrogate_activation_feasible_threshold=method.get(
                "surrogate_activation_feasible_threshold", args.surrogate_activation_feasible_threshold
            ),
            surrogate_activation_improvement_tolerance=method.get(
                "surrogate_activation_improvement_tolerance", args.surrogate_activation_improvement_tolerance
            ),
            surrogate_activation_diversity_threshold=method.get(
                "surrogate_activation_diversity_threshold", args.surrogate_activation_diversity_threshold
            ),
            surrogate_large_instance_requests=method.get(
                "surrogate_large_instance_requests", args.surrogate_large_instance_requests
            ),
            surrogate_large_filter_multiplier=method.get(
                "surrogate_large_filter_multiplier", args.surrogate_large_filter_multiplier
            ),
            surrogate_high_diversity_filter_multiplier=method.get(
                "surrogate_high_diversity_filter_multiplier", args.surrogate_high_diversity_filter_multiplier
            ),
            surrogate_low_diversity_filter_multiplier=method.get(
                "surrogate_low_diversity_filter_multiplier", args.surrogate_low_diversity_filter_multiplier
            ),
            local_search_activation_mode=method.get(
                "local_search_activation_mode", args.local_search_activation_mode
            ),
            local_search_activation_warmup_ratio=method.get(
                "local_search_activation_warmup_ratio", args.local_search_activation_warmup_ratio
            ),
            local_search_activation_patience=method.get(
                "local_search_activation_patience", args.local_search_activation_patience
            ),
            local_search_activation_diversity_threshold=method.get(
                "local_search_activation_diversity_threshold", args.local_search_activation_diversity_threshold
            ),
            local_search_activation_improvement_tolerance=method.get(
                "local_search_activation_improvement_tolerance", args.local_search_activation_improvement_tolerance
            ),
            local_search_min_requests=method.get(
                "local_search_min_requests", args.local_search_min_requests
            ),
            local_search_max_requests=method.get(
                "local_search_max_requests", args.local_search_max_requests
            ),
        )

    termination_reason = "configured_generations_completed"
    try:
        pareto = solver.evoluir()
    except EvaluationBudgetReached:
        # The external archive contains the validated non-dominated solutions
        # accumulated before the exact evaluation cap was reached.  Treating
        # this as a normal stopping condition keeps the same budget for every
        # method instead of losing an otherwise valid run.
        # Recover fully evaluated candidate phenotypes, including PPDD routes
        # outside the chromosome cache, without collapsing distinct routes.
        solver.atualizar_archive(solver.evaluated_candidates, preserve_routes=True)
        pareto = list(getattr(solver, "elite_archive", []))
        termination_reason = "evaluation_budget_reached"
        if not pareto:
            raise RuntimeError("Evaluation budget reached before a Pareto archive was created.")
    runtime = round(time.perf_counter() - started, 4)
    cpu_runtime = round(time.process_time() - cpu_started, 4)
    finished_at = datetime.now(timezone.utc).isoformat()
    output_dir, output = output_paths(instance_path, method_name, seed)
    generation_best_routes = []
    if args.save_generation_best_routes:
        for gen_log in getattr(solver, "execution_log", {}).get("generations", []):
            best = gen_log.get("best_individual") or {}
            generation_best_routes.append(
                {
                    "generation": gen_log.get("generation"),
                    "best_fitness": gen_log.get("best_fitness"),
                    "distance": (best.get("objectives") or {}).get("distance"),
                    "routes_count": (best.get("objectives") or {}).get("routes"),
                    "total_time": (best.get("objectives") or {}).get("time"),
                    "violations": (best.get("objectives") or {}).get("violations"),
                    "waiting": (best.get("objectives") or {}).get("waiting"),
                    "feasible": best.get("feasible"),
                    "routes": best.get("routes", []),
                    "route_metrics": best.get("route_metrics", []),
                }
            )
    result = salvar_results_advanced(
        pareto,
        solver.historico,
        instance,
        output_path=output,
        external_archive=solver.elite_archive,
        generation_best_routes=generation_best_routes,
        execution_metadata={
            "method": method_name,
            "description": method["description"],
            "objectives": method.get("objective_names"),
            "constraint_dominance": method.get("constraint_dominance"),
            "decoder_mode": solver.decoder_mode,
            "constraint_comparison_counts": getattr(solver, "constraint_comparison_counts", None),
            "seed": seed,
            "run_fingerprint": run_fingerprint(instance_path, method_name, seed, args),
            "evaluations": solver.avaliacoes,
            "max_evaluations": args.max_evaluations,
            "termination_reason": termination_reason,
            "runtime_seconds": runtime,
            "cpu_seconds": cpu_runtime,
            "run_started_utc": started_at,
            "run_finished_utc": finished_at,
            "runtime_environment": runtime_environment(),
            "surrogate": solver.surrogate.error_summary() if hasattr(solver, "surrogate") else {},
            "surrogate_filtered": getattr(solver, "surrogate_filtered", 0),
            "surrogate_refinement_filtered": getattr(solver, "surrogate_refinement_filtered", 0),
            "surrogate_final_filtered": getattr(solver, "surrogate_final_filtered", 0),
            "surrogate_refinements_skipped": getattr(solver, "surrogate_refinements_skipped", 0),
            "surrogate_final_queries_skipped": getattr(solver, "surrogate_final_queries_skipped", 0),
            "surrogate_cache_hits": getattr(solver, "surrogate_cache_hits", 0),
            "surrogate_cache_misses": getattr(solver, "surrogate_cache_misses", 0),
            "surrogate_active_generations": getattr(solver, "surrogate_active_generations", 0),
            "surrogate_inactive_generations": getattr(solver, "surrogate_inactive_generations", 0),
            "surrogate_calls_skipped_by_gate": getattr(solver, "surrogate_calls_skipped_by_gate", 0),
            "surrogate_last_diversity": getattr(solver, "_surrogate_last_diversity", 0.0),
            "surrogate_effective_filter_rate": getattr(solver, "_surrogate_effective_filter_rate", 0.0),
            "surrogate_audited": getattr(solver, "surrogate_audited", 0),
            "local_search_active_generations": getattr(solver, "local_search_active_generations", 0),
            "local_search_inactive_generations": getattr(solver, "local_search_inactive_generations", 0),
            "local_search_calls_skipped_by_gate": getattr(solver, "local_search_calls_skipped_by_gate", 0),
            "local_search_min_requests": getattr(solver, "local_search_min_requests", 0),
            "local_search_max_requests": getattr(solver, "local_search_max_requests", 0),
            "ppdd_attempted": getattr(solver, "ppdd_attempted", 0),
            "ppdd_evaluated_candidates": getattr(solver, "ppdd_evaluated_candidates", 0),
            "ppdd_feasible_candidates": getattr(solver, "ppdd_feasible_candidates", 0),
            "ppdd_improvements": getattr(solver, "ppdd_improvements", 0),
            "kpd_attempted_by_pattern": getattr(solver, "kpd_attempted_by_pattern", {}),
            "kpd_evaluated_by_pattern": getattr(solver, "kpd_evaluated_by_pattern", {}),
            "kpd_feasible_by_pattern": getattr(solver, "kpd_feasible_by_pattern", {}),
            "kpd_improvements_by_pattern": getattr(solver, "kpd_improvements_by_pattern", {}),
        },
    )
    if method['solver'] == 'factorial':
        write_evaluation_record(solver.evaluated_candidates, sidecar,
                                run_fingerprint=run_fingerprint(instance_path, method_name, seed, args))
    solver.salvar_execution_log(output_dir / f"seed_{seed}_execution_log.json")
    return row_from_result(instance_path, method_name, seed, result, runtime)


def sign_test_wins(a: list[float], b: list[float]) -> dict:
    wins = sum(1 for x, y in zip(a, b) if x < y)
    losses = sum(1 for x, y in zip(a, b) if x > y)
    ties = len(a) - wins - losses
    n = wins + losses
    if n == 0:
        p_value = 1.0
    else:
        k = min(wins, losses)
        p_value = min(1.0, 2 * sum(math.comb(n, i) * (0.5 ** n) for i in range(k + 1)))
    return {"wins": wins, "losses": losses, "ties": ties, "sign_test_p_value": p_value}


def cliffs_delta(a: list[float], b: list[float]) -> float:
    if not a or not b:
        return 0.0
    better = 0
    worse = 0
    for x in a:
        for y in b:
            if x < y:
                better += 1
            elif x > y:
                worse += 1
    return (better - worse) / (len(a) * len(b))


def summarize(rows: list[dict]) -> dict:
    grouped: dict[tuple[str, str], list[dict]] = {}
    for row in rows:
        grouped.setdefault((row["instance"], row["method"]), []).append(row)

    summary = {}
    for (instance, method), values in grouped.items():
        key = f"{instance}::{method}"
        summary[key] = {
            "instance": instance,
            "method": method,
            "runs": len(values),
            "feasible_rate": sum(1 for row in values if row["feasible"]) / len(values),
        }
        for metric in [
            "distance",
            "violations",
            "weighted_violations",
            "waiting",
            "total_time",
            "evaluations",
            "saved_evaluations",
            "surrogate_refinement_filtered",
            "surrogate_final_filtered",
            "surrogate_refinements_skipped",
            "surrogate_final_queries_skipped",
            "surrogate_cache_hits",
            "surrogate_cache_misses",
            "surrogate_active_generations",
            "surrogate_inactive_generations",
            "surrogate_calls_skipped_by_gate",
            "local_search_active_generations",
            "local_search_inactive_generations",
            "local_search_calls_skipped_by_gate",
            "surrogate_last_diversity",
            "surrogate_effective_filter_rate",
            "runtime_seconds",
            "cpu_seconds",
            "ppdd_attempted",
            "ppdd_evaluated_candidates",
            "ppdd_feasible_candidates",
            "ppdd_improvements",
        ]:
            series = [float(row[metric]) for row in values if math.isfinite(float(row[metric]))]
            if series:
                summary[key][metric] = {
                    "mean": statistics.fmean(series),
                    "stdev": statistics.pstdev(series) if len(series) > 1 else 0.0,
                    "median": statistics.median(series),
                    "min": min(series),
                    "max": max(series),
                }
    return summary


def statistical_report(rows: list[dict], reference: str = "full_surrogate") -> dict:
    report = {}
    instances = sorted({row["instance"] for row in rows})
    methods = sorted({row["method"] for row in rows if row["method"] != reference})
    for instance in instances:
        ref_rows = sorted(
            [row for row in rows if row["instance"] == instance and row["method"] == reference],
            key=lambda row: row["seed"],
        )
        ref_by_seed = {row["seed"]: row for row in ref_rows}
        for method in methods:
            candidate_rows = sorted(
                [row for row in rows if row["instance"] == instance and row["method"] == method],
                key=lambda row: row["seed"],
            )
            paired_ref = []
            paired_other = []
            for row in candidate_rows:
                if row["seed"] in ref_by_seed:
                    ref = ref_by_seed[row["seed"]]
                    paired_ref.append(float(ref["violations"]) * 1_000_000.0 + float(ref["distance"]))
                    paired_other.append(float(row["violations"]) * 1_000_000.0 + float(row["distance"]))
            if paired_ref:
                key = f"{instance}::{reference}_vs_{method}"
                report[key] = {
                    "metric": "lexicographic(violations, distance)",
                    "paired_runs": len(paired_ref),
                    "sign_test": sign_test_wins(paired_ref, paired_other),
                    "cliffs_delta": cliffs_delta(paired_ref, paired_other),
                    "interpretation": "valores positivos de cliffs_delta favorecem o metodo completo",
                }
    return report


def write_outputs(rows: list[dict]) -> None:
    RESULT_DIR.mkdir(parents=True, exist_ok=True)
    summary = summarize(rows)
    stats = statistical_report(rows)
    payload = {"runs": rows, "summary": summary, "statistics": stats, "methods": METHODS}
    (RESULT_DIR / "ablation_results.json").write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")

    with (RESULT_DIR / "ablation_runs.csv").open("w", newline="", encoding="utf-8") as handle:
        fieldnames = list(rows[0]) if rows else []
        writer = csv.DictWriter(handle, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)

    lines = [
        "# Estudo de Ablacao",
        "",
        "Este estudo compara componentes do metodo proposto para identificar o efeito de dominancia restrita, busca local/ALNS e surrogate.",
        "",
        "## Metodos",
        "",
    ]
    for name, method in METHODS.items():
        lines.append(f"- `{name}`: {method['description']}")
    lines.extend(["", "## Resumo", ""])
    for key in sorted(summary):
        item = summary[key]
        dist = item.get("distance", {})
        viol = item.get("violations", {})
        lines.extend([
            f"### {item['instance']} - {item['method']}",
            "",
            f"- Taxa de viabilidade: {item['feasible_rate']:.2%}",
            f"- Distancia media: {dist.get('mean', 0.0):.2f}",
            f"- Violacao media: {viol.get('mean', 0.0):.2f}",
            "",
        ])
    lines.extend(["## Estatistica Pareada Preliminar", ""])
    for key in sorted(stats):
        item = stats[key]
        sign = item["sign_test"]
        lines.append(
            f"- `{key}`: wins={sign['wins']}, losses={sign['losses']}, ties={sign['ties']}, "
            f"p={sign['sign_test_p_value']:.4f}, cliffs_delta={item['cliffs_delta']:.3f}"
        )
    (RESULT_DIR / "ABLATION_REPORT.md").write_text("\n".join(lines) + "\n", encoding="utf-8")


def default_instances() -> list[Path]:
    candidates = [
        EXP_DIR / "instances" / "v_article_50_easy_ufrpe.txt",
        EXP_DIR / "instances" / "v_article_50_medium_ufrpe.txt",
        EXP_DIR / "instances" / "v_article_50_hard_ufrpe.txt",
        ROOT / "results" / "a2-16_route480.txt",
    ]
    return [path for path in candidates if path.exists()]


def main() -> None:
    global RESULT_DIR
    parser = argparse.ArgumentParser(description="Executa estudo de ablação para o artigo VRPPDTW/DARP.")
    parser.add_argument("--instances", nargs="*", default=None)
    parser.add_argument("--methods", nargs="*", default=None)
    parser.add_argument("--seeds", nargs="+", type=int, default=[11, 23, 37])
    parser.add_argument("--pop-size", type=int, default=20)
    parser.add_argument("--generations", type=int, default=25)
    parser.add_argument(
        "--max-evaluations",
        type=int,
        default=None,
        help="Teto de avaliacoes completas por execucao; obrigatorio para comparacoes justas entre metodos.",
    )
    parser.add_argument("--local-search-attempts", type=int, default=3)
    parser.add_argument("--ppdd-attempts", type=int, default=8)
    parser.add_argument("--max-archive-size", type=int, default=100)
    parser.add_argument("--output-dir", default=str(RESULT_DIR))
    parser.add_argument("--resume", action="store_true", help="Reaproveita resultados JSON ja existentes.")
    parser.add_argument("--collect-only", action="store_true", help="Apenas consolida resultados existentes, sem executar faltantes.")
    parser.add_argument("--integrity-manifest", help="Manifesto de integridade para retomada/coleta estrita; requer SHA-256 confiavel.")
    parser.add_argument("--integrity-manifest-sha256", help="SHA-256 do manifesto registrado independentemente dos arquivos.")
    parser.add_argument("--protocol", help="Protocolo congelado para validacao antes de executar ou coletar.")
    parser.add_argument("--protocol-sha256", help="SHA-256 do protocolo guardado independentemente.")
    parser.add_argument("--save-generation-best-routes", action="store_true", help="Salva, no JSON principal, as rotas da melhor solucao de cada geracao.")
    parser.add_argument("--surrogate-rates", nargs="*", type=float, default=None, help="Cria variantes do metodo completo com taxas de filtro informadas.")
    parser.add_argument("--disable-surrogate-prefilter", action="store_true", help="Desliga o filtro surrogate antes da busca local/ALNS.")
    parser.add_argument("--surrogate-refinement-audit", type=float, default=0.10, help="Taxa de auditoria aleatoria do pre-filtro antes da busca local/ALNS.")
    parser.add_argument("--surrogate-prefilter-min-confidence", type=float, default=0.45, help="Confianca minima para pular busca local/ALNS no pre-filtro.")
    parser.add_argument("--surrogate-prefilter-distance-margin", type=float, default=1.04, help="Margem de distancia acima da referencia para considerar candidato claramente ruim.")
    parser.add_argument("--surrogate-prefilter-violation-margin", type=float, default=1.10, help="Margem de violacao acima da referencia para considerar candidato claramente ruim.")
    parser.add_argument("--surrogate-prefilter-start-ratio", type=float, default=0.50, help="Fração inicial das geracoes em que o pre-filtro de refinamento fica desligado.")
    parser.add_argument("--surrogate-prefilter-max-skips-per-gen", type=int, default=None, help="Limite de refinamentos pulados por geracao.")
    parser.add_argument("--surrogate-final-max-queries-per-gen", type=int, default=None, help="Limite de consultas ao filtro surrogate final por geracao.")
    parser.add_argument("--surrogate-activation-mode", choices=["always", "selective"], default="always", help="Define se o surrogate roda sempre ou apenas quando houver gatilho adaptativo.")
    parser.add_argument("--surrogate-activation-warmup-ratio", type=float, default=0.35, help="Fracao inicial das geracoes em que o modo seletivo fica desligado.")
    parser.add_argument("--surrogate-activation-patience", type=int, default=4, help="Geracoes sem melhora antes de ativar o surrogate seletivo.")
    parser.add_argument("--surrogate-activation-feasible-threshold", type=float, default=0.70, help="Taxa minima de viabilidade; abaixo dela o surrogate seletivo ativa.")
    parser.add_argument("--surrogate-activation-improvement-tolerance", type=float, default=1e-3, help="Melhora relativa minima para zerar a contagem de estagnacao.")
    parser.add_argument("--surrogate-activation-diversity-threshold", type=float, default=0.55, help="Diversidade fenotipica abaixo da qual a estagnacao e tratada como baixa diversidade.")
    parser.add_argument("--surrogate-large-instance-requests", type=int, default=48, help="Numero de requisicoes a partir do qual a instancia e tratada como grande.")
    parser.add_argument("--surrogate-large-filter-multiplier", type=float, default=0.70, help="Multiplicador da taxa de filtro surrogate em instancias grandes.")
    parser.add_argument("--surrogate-high-diversity-filter-multiplier", type=float, default=0.75, help="Multiplicador da taxa de filtro quando ha estagnacao com diversidade alta.")
    parser.add_argument("--surrogate-low-diversity-filter-multiplier", type=float, default=1.15, help="Multiplicador da taxa de filtro quando ha baixa diversidade.")
    parser.add_argument("--local-search-activation-mode", choices=["always", "adaptive"], default="always", help="Define se busca local/ALNS rodam sempre ou apenas sob gatilho adaptativo.")
    parser.add_argument("--local-search-activation-warmup-ratio", type=float, default=0.35, help="Fracao inicial das geracoes sem intensificacao adaptativa.")
    parser.add_argument("--local-search-activation-patience", type=int, default=3, help="Geracoes sem melhora antes de ativar intensificacao adaptativa.")
    parser.add_argument("--local-search-activation-diversity-threshold", type=float, default=0.60, help="Diversidade abaixo da qual a intensificacao adaptativa ativa.")
    parser.add_argument("--local-search-activation-improvement-tolerance", type=float, default=1e-3, help="Melhora relativa minima para zerar estagnacao da intensificacao adaptativa.")
    parser.add_argument("--local-search-min-requests", type=int, default=0, help="Numero minimo de requisicoes para permitir busca local/ALNS.")
    parser.add_argument("--local-search-max-requests", type=int, default=0, help="Numero maximo de requisicoes para permitir busca local/ALNS; 0 desliga o limite.")
    args = parser.parse_args()
    if bool(args.integrity_manifest) != bool(args.integrity_manifest_sha256):
        parser.error("--integrity-manifest e --integrity-manifest-sha256 devem ser informados juntos")
    if bool(args.protocol) != bool(args.protocol_sha256):
        parser.error("--protocol e --protocol-sha256 devem ser informados juntos")
    if args.integrity_manifest and not (args.resume or args.collect_only):
        parser.error("Manifesto aplica-se apenas a --resume ou --collect-only")
    RESULT_DIR = Path(args.output_dir)
    if args.surrogate_rates:
        register_surrogate_rate_methods(args.surrogate_rates)
    if args.methods is None:
        args.methods = list(METHODS)

    instances = [Path(path) for path in args.instances] if args.instances else default_instances()
    if not instances:
        raise SystemExit("Nenhuma instancia encontrada para o estudo de ablação.")

    if args.protocol:
        excluded = {'instances', 'methods', 'seeds', 'max_evaluations', 'resume', 'collect_only',
                    'integrity_manifest', 'integrity_manifest_sha256', 'protocol', 'protocol_sha256'}
        parameters = {k: v for k, v in vars(args).items() if k not in excluded}
        required = [Path(__file__), ROOT / 'experiments/ieee_access_readiness_review/protocol_freeze.py',
                    ROOT / 'experiments/ieee_access_readiness_review/neutral_evaluation_archive.py',
                    ROOT / 'experiments/ieee_access_readiness_review/resume_manifest_preflight.py',
                    ROOT / 'experiments/ieee_access_readiness_review/artifact_integrity_manifest.py',
                    *sorted(ROOT.glob('*.py')), *sorted((ROOT / 'src').rglob('*.py'))]
        enforce_protocol(ROOT, args.protocol, expected_sha256=args.protocol_sha256,
                         instance_paths=instances, seeds=args.seeds, methods=args.methods,
                         budget=args.max_evaluations, parameters=parameters, required_artifacts=required)
        print('[OK] Protocolo e arquivos listados verificados antes da execucao.')

    rows = []
    for instance_path in instances:
        for seed in args.seeds:
            for method in args.methods:
                print(f"[RUN] {instance_path.name} method={method} seed={seed}")
                row = run_method(instance_path, method, seed, args)
                if row:
                    rows.append(row)
    if not rows:
        raise SystemExit("Nenhum resultado disponivel para consolidar.")
    write_outputs(rows)
    print(f"[OK] Resultados salvos em {RESULT_DIR / 'ablation_results.json'}")


if __name__ == "__main__":
    main()
