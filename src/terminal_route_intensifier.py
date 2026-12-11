from __future__ import annotations

from dataclasses import dataclass
from time import perf_counter
from typing import Iterable

from src.route_genome import (
    RouteGenome,
    RouteGenomeEvaluation,
    RouteRelocationCandidate,
    constraint_dominates_route,
    evaluate_route_genome,
    pareto_pair_relocations,
)


@dataclass(frozen=True)
class TerminalIntensificationResult:
    original_genome: RouteGenome
    original_evaluation: RouteGenomeEvaluation
    refined_genome: RouteGenome
    refined_evaluation: RouteGenomeEvaluation
    improved: bool
    requests_examined: int
    positions_considered: int
    detailed_evaluations: int
    feasible_evaluations: int
    elapsed_seconds: float


@dataclass(frozen=True)
class TerminalActivationDecision:
    active: bool
    reason: str
    observations: int
    relative_improvement: float
    final_diversity: float


@dataclass(frozen=True)
class StructuralOpportunityDecision:
    active: bool
    reason: str
    requests_examined: int
    sampled_evaluations: int
    feasible_samples: int
    promising_samples: int
    best_distance_ratio: float
    best_inconvenience_ratio: float


def route_genome_from_solution(solution) -> RouteGenome:
    routes = [
        metrics["nodes"]
        for metrics in solution.route_metrics
        if len(metrics.get("nodes", [])) >= 2
    ]
    if not routes:
        raise ValueError("A solucao nao possui rotas decodificadas")
    return RouteGenome.from_routes(routes)


def _priority_requests(instance, request_limit: int) -> Iterable:
    return sorted(
        instance.requests,
        key=lambda request: float(
            instance.distance_matrix[request.pickup_id][request.delivery_id]
        ),
        reverse=True,
    )[: max(1, int(request_limit))]


def decide_terminal_activation(
    history: list[dict],
    *,
    patience: int = 3,
    improvement_tolerance: float = 0.002,
    diversity_threshold: float = 0.50,
) -> TerminalActivationDecision:
    """Ativa a busca terminal apenas sob estagnacao e baixa diversidade."""
    if len(history) < patience:
        return TerminalActivationDecision(
            active=False,
            reason="insufficient_history",
            observations=len(history),
            relative_improvement=0.0,
            final_diversity=float(history[-1]["diversidade_fenotipi"]) if history else 1.0,
        )
    recent = history[-patience:]
    initial = float(recent[0]["melhor_distancia"])
    final = float(recent[-1]["melhor_distancia"])
    relative_improvement = max(0.0, (initial - final) / max(abs(initial), 1e-9))
    diversity = float(recent[-1]["diversidade_fenotipi"])
    stagnant = relative_improvement <= improvement_tolerance
    low_diversity = diversity <= diversity_threshold
    if stagnant and low_diversity:
        reason = "stagnation_low_diversity"
    elif not stagnant:
        reason = "recent_progress"
    else:
        reason = "diversity_available"
    return TerminalActivationDecision(
        active=stagnant and low_diversity,
        reason=reason,
        observations=len(recent),
        relative_improvement=relative_improvement,
        final_diversity=diversity,
    )


def probe_structural_opportunity(
    instance,
    solution,
    *,
    request_limit: int = 4,
    candidate_limit: int = 8,
    tradeoff_tolerance: float = 0.03,
) -> StructuralOpportunityDecision:
    """Usa uma amostra barata de insercoes para decidir pela busca completa."""
    genome = route_genome_from_solution(solution)
    base = evaluate_route_genome(instance, genome)
    if not base.feasible:
        return StructuralOpportunityDecision(
            active=False,
            reason="infeasible_base",
            requests_examined=0,
            sampled_evaluations=0,
            feasible_samples=0,
            promising_samples=0,
            best_distance_ratio=1.0,
            best_inconvenience_ratio=1.0,
        )
    audit: dict[str, int] = {}
    sampled: list[RouteRelocationCandidate] = []
    requests = list(_priority_requests(instance, request_limit))
    for request in requests:
        sampled.extend(
            pareto_pair_relocations(
                instance,
                genome,
                request.pickup_id,
                request.delivery_id,
                feasible_only=True,
                candidate_limit=candidate_limit,
                audit=audit,
            )
        )
    distance_scale = max(abs(base.distance), 1e-9)
    qos_scale = max(abs(base.inconvenience), 1e-9)
    promising = [
        candidate
        for candidate in sampled
        if (
            candidate.evaluation.distance < base.distance - 1e-9
            and candidate.evaluation.inconvenience
            <= base.inconvenience + tradeoff_tolerance * qos_scale
        )
        or (
            candidate.evaluation.inconvenience < base.inconvenience - 1e-9
            and candidate.evaluation.distance
            <= base.distance + tradeoff_tolerance * distance_scale
        )
    ]
    best_distance_ratio = min(
        (candidate.evaluation.distance / distance_scale for candidate in sampled),
        default=1.0,
    )
    best_qos_ratio = min(
        (
            candidate.evaluation.inconvenience / qos_scale
            for candidate in sampled
        ),
        default=1.0,
    )
    return StructuralOpportunityDecision(
        active=bool(promising),
        reason="promising_sample" if promising else "no_promising_sample",
        requests_examined=len(requests),
        sampled_evaluations=audit.get("detailed_evaluations", 0),
        feasible_samples=audit.get("feasible_evaluations", 0),
        promising_samples=len(promising),
        best_distance_ratio=best_distance_ratio,
        best_inconvenience_ratio=best_qos_ratio,
    )


def intensify_terminal_solution(
    instance,
    solution,
    *,
    request_limit: int = 4,
    candidate_limit: int | None = None,
) -> TerminalIntensificationResult:
    """Refina uma elite uma unica vez e aceita somente dominancia Pareto viavel."""
    started = perf_counter()
    original_genome = route_genome_from_solution(solution)
    original = evaluate_route_genome(instance, original_genome)
    if not original.feasible:
        raise ValueError("A intensificacao terminal exige uma solucao-base viavel")
    audit: dict[str, int] = {}
    improving: list[RouteRelocationCandidate] = []
    requests = list(_priority_requests(instance, request_limit))
    for request in requests:
        improving.extend(
            candidate
            for candidate in pareto_pair_relocations(
                instance,
                original_genome,
                request.pickup_id,
                request.delivery_id,
                feasible_only=True,
                candidate_limit=candidate_limit,
                audit=audit,
            )
            if constraint_dominates_route(candidate.evaluation, original)
        )
    if improving:
        best = min(
            improving,
            key=lambda candidate: (
                candidate.evaluation.distance,
                candidate.evaluation.inconvenience,
            ),
        )
        refined_genome = best.genome
        refined = best.evaluation
    else:
        refined_genome = original_genome
        refined = original
    return TerminalIntensificationResult(
        original_genome=original_genome,
        original_evaluation=original,
        refined_genome=refined_genome,
        refined_evaluation=refined,
        improved=bool(improving),
        requests_examined=len(requests),
        positions_considered=audit.get("positions_considered", 0),
        detailed_evaluations=audit.get("detailed_evaluations", 0),
        feasible_evaluations=audit.get("feasible_evaluations", 0),
        elapsed_seconds=perf_counter() - started,
    )
