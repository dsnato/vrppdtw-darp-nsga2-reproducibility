from __future__ import annotations

from dataclasses import dataclass

from nsga2_constraint_surrogate import NSGA2ConstraintSurrogate


@dataclass(frozen=True)
class FrozenCandidateConfig:
    population_size: int = 6
    generations: int = 100
    max_evaluations: int = 50
    max_archive_size: int = 50


def _build_candidate(
    instance,
    *,
    seed: int,
    instance_path: str | None = None,
    config: FrozenCandidateConfig | None = None,
    selection_pressure_mode: str,
    environmental_selection_mode: str = "crowding",
) -> NSGA2ConstraintSurrogate:
    active = config or FrozenCandidateConfig()
    solver = NSGA2ConstraintSurrogate(
        instance,
        pop_size=active.population_size,
        generations=active.generations,
        max_evaluations=active.max_evaluations,
        max_archive_size=active.max_archive_size,
        instance_path=instance_path,
        seed=seed,
        decoder_mode="route_schedule_optimizer",
        objective_mode="distance_inconvenience",
        prob_local_search=0.0,
        prob_alns=0.0,
        surrogate_filter_rate=0.0,
        surrogate_random_audit=1.0,
        surrogate_prefilter_refinement=False,
        surrogate_min_samples=10**9,
        selection_pressure_mode=selection_pressure_mode,
        environmental_selection_mode=environmental_selection_mode,
    )
    return solver


def build_frozen_candidate(
    instance,
    *,
    seed: int,
    instance_path: str | None = None,
    config: FrozenCandidateConfig | None = None,
) -> NSGA2ConstraintSurrogate:
    """Constroi a configuracao 2D auditada usada na validacao final."""
    solver = _build_candidate(
        instance,
        seed=seed,
        instance_path=instance_path,
        config=config,
        selection_pressure_mode="uniform",
    )
    solver.execution_log["parameters"]["algorithm"] = (
        "Frozen NSGA-II 2D Constraint-Dominance"
    )
    solver.execution_log["parameters"]["frozen_candidate"] = True
    return solver


def build_prefix_accelerated_candidate(
    instance,
    *,
    seed: int,
    instance_path: str | None = None,
    config: FrozenCandidateConfig | None = None,
) -> NSGA2ConstraintSurrogate:
    """Constroi a variante opt-in que troca apenas o decoder por prefixos exatos."""
    solver = _build_candidate(
        instance,
        seed=seed,
        instance_path=instance_path,
        config=config,
        selection_pressure_mode="uniform",
    )
    solver.decoder_mode = "prefix_reuse_schedule_optimizer"
    solver.execution_log["parameters"].update(
        {
            "algorithm": "Experimental Prefix-Accelerated NSGA-II 2D",
            "decoder_mode": solver.decoder_mode,
            "frozen_candidate": False,
            "experimental_decoder_only": True,
        }
    )
    return solver


def build_adaptive_candidate(
    instance,
    *,
    seed: int,
    instance_path: str | None = None,
    config: FrozenCandidateConfig | None = None,
) -> NSGA2ConstraintSurrogate:
    """Constroi a variante opt-in com pressao adaptativa de crowding."""
    solver = _build_candidate(
        instance,
        seed=seed,
        instance_path=instance_path,
        config=config,
        selection_pressure_mode="adaptive",
    )
    solver.execution_log["parameters"]["algorithm"] = (
        "Experimental Adaptive-Pressure NSGA-II 2D"
    )
    solver.execution_log["parameters"]["frozen_candidate"] = False
    return solver


def build_hypervolume_candidate(
    instance,
    *,
    seed: int,
    instance_path: str | None = None,
    config: FrozenCandidateConfig | None = None,
) -> NSGA2ConstraintSurrogate:
    """Constroi a variante opt-in de selecao ambiental por hipervolume."""
    solver = _build_candidate(
        instance,
        seed=seed,
        instance_path=instance_path,
        config=config,
        selection_pressure_mode="uniform",
        environmental_selection_mode="hypervolume",
    )
    solver.execution_log["parameters"]["algorithm"] = (
        "Experimental Hypervolume-Selection NSGA-II 2D"
    )
    solver.execution_log["parameters"]["frozen_candidate"] = False
    return solver


def build_extreme_preserving_hypervolume_candidate(
    instance,
    *,
    seed: int,
    instance_path: str | None = None,
    config: FrozenCandidateConfig | None = None,
) -> NSGA2ConstraintSurrogate:
    """Constroi a selecao HV que preserva os dois extremos objetivos."""
    solver = _build_candidate(
        instance,
        seed=seed,
        instance_path=instance_path,
        config=config,
        selection_pressure_mode="uniform",
        environmental_selection_mode="hypervolume_extremes",
    )
    solver.execution_log["parameters"]["algorithm"] = (
        "Experimental Extreme-Preserving HV NSGA-II 2D"
    )
    solver.execution_log["parameters"]["frozen_candidate"] = False
    return solver


def build_online_credit_candidate(
    instance,
    *,
    seed: int,
    instance_path: str | None = None,
    config: FrozenCandidateConfig | None = None,
) -> NSGA2ConstraintSurrogate:
    """Constroi o seletor online UCB entre crowding e hipervolume."""
    solver = _build_candidate(
        instance,
        seed=seed,
        instance_path=instance_path,
        config=config,
        selection_pressure_mode="uniform",
        environmental_selection_mode="online_credit",
    )
    solver.execution_log["parameters"]["algorithm"] = (
        "Experimental Online-Credit Environmental NSGA-II 2D"
    )
    solver.execution_log["parameters"]["frozen_candidate"] = False
    return solver


def build_fleet_minimization_candidate(
    instance,
    *,
    seed: int,
    instance_path: str | None = None,
    config: FrozenCandidateConfig | None = None,
) -> NSGA2ConstraintSurrogate:
    """Constroi variante opt-in para estudar reducao de veiculos.

    Esta configuracao e deliberadamente separada do candidato congelado do
    artigo. Ela troca apenas o modo de objetivos para priorizar numero de
    veiculos usados e distancia total; operadores especificos de fusao de rotas
    devem ser adicionados em uma etapa experimental propria.
    """
    solver = _build_candidate(
        instance,
        seed=seed,
        instance_path=instance_path,
        config=config,
        selection_pressure_mode="uniform",
    )
    solver.objective_mode = "vehicles_distance"
    solver.fleet_reduction_rate = 0.20
    solver.fleet_reduction_max_sources = 2
    solver.fleet_reduction_position_limit = 3
    solver.execution_log["parameters"].update(
        {
            "algorithm": "Experimental Fleet-Minimization NSGA-II 2D",
            "objective_mode": solver.objective_mode,
            "objectives": ["vehicles_used", "distance"],
            "fleet_reduction_rate": solver.fleet_reduction_rate,
            "fleet_reduction_max_sources": solver.fleet_reduction_max_sources,
            "fleet_reduction_position_limit": solver.fleet_reduction_position_limit,
            "frozen_candidate": False,
            "experimental_fleet_minimization": True,
            "article_scope": "out_of_scope_until_confirmed_positive_results",
        }
    )
    return solver


def audit_frozen_candidate(solver: NSGA2ConstraintSurrogate) -> dict[str, bool]:
    checks = {
        "decoder_route_schedule": solver.decoder_mode == "route_schedule_optimizer",
        "objectives_distance_qos": solver.objective_mode == "distance_inconvenience",
        "local_search_disabled": solver.prob_busca_local == 0.0,
        "alns_disabled": solver.prob_alns == 0.0,
        "surrogate_filter_disabled": solver.surrogate_filter_rate == 0.0,
        "surrogate_prefilter_disabled": not solver.surrogate_prefilter_refinement,
        "strict_evaluation_budget": solver.max_evaluations is not None,
        "uniform_selection_pressure": solver.selection_pressure_mode == "uniform",
        "crowding_environmental_selection": (
            solver.environmental_selection_mode == "crowding"
        ),
    }
    if not all(checks.values()):
        failed = ", ".join(name for name, passed in checks.items() if not passed)
        raise RuntimeError(f"Candidato congelado inconsistente: {failed}")
    return checks


def audit_prefix_accelerated_candidate(
    solver: NSGA2ConstraintSurrogate,
) -> dict[str, bool]:
    checks = {
        "decoder_prefix_reuse": solver.decoder_mode
        == "prefix_reuse_schedule_optimizer",
        "objectives_distance_qos": solver.objective_mode == "distance_inconvenience",
        "local_search_disabled": solver.prob_busca_local == 0.0,
        "alns_disabled": solver.prob_alns == 0.0,
        "surrogate_filter_disabled": solver.surrogate_filter_rate == 0.0,
        "surrogate_prefilter_disabled": not solver.surrogate_prefilter_refinement,
        "strict_evaluation_budget": solver.max_evaluations is not None,
        "uniform_selection_pressure": solver.selection_pressure_mode == "uniform",
        "crowding_environmental_selection": solver.environmental_selection_mode
        == "crowding",
        "marked_experimental": (
            solver.execution_log["parameters"].get("frozen_candidate") is False
            and solver.execution_log["parameters"].get("experimental_decoder_only")
            is True
        ),
    }
    if not all(checks.values()):
        failed = ", ".join(name for name, passed in checks.items() if not passed)
        raise RuntimeError(f"Candidato acelerado inconsistente: {failed}")
    return checks


def audit_fleet_minimization_candidate(
    solver: NSGA2ConstraintSurrogate,
) -> dict[str, bool]:
    checks = {
        "objectives_vehicles_distance": solver.objective_mode
        == "vehicles_distance",
        "decoder_route_schedule": solver.decoder_mode == "route_schedule_optimizer",
        "local_search_disabled": solver.prob_busca_local == 0.0,
        "alns_disabled": solver.prob_alns == 0.0,
        "surrogate_filter_disabled": solver.surrogate_filter_rate == 0.0,
        "surrogate_prefilter_disabled": not solver.surrogate_prefilter_refinement,
        "strict_evaluation_budget": solver.max_evaluations is not None,
        "fleet_reduction_enabled": solver.fleet_reduction_rate > 0.0,
        "marked_experimental": (
            solver.execution_log["parameters"].get("frozen_candidate") is False
            and solver.execution_log["parameters"].get(
                "experimental_fleet_minimization"
            )
            is True
            and solver.execution_log["parameters"].get("article_scope")
            == "out_of_scope_until_confirmed_positive_results"
        ),
    }
    if not all(checks.values()):
        failed = ", ".join(name for name, passed in checks.items() if not passed)
        raise RuntimeError(
            f"Candidato de minimizacao de frota inconsistente: {failed}"
        )
    return checks
