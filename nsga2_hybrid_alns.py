"""NSGA-II de dois objetivos com decodificacao capacity-aware e ALNS."""

from __future__ import annotations

import argparse

from nsga2_constraint_surrogate import NSGA2ConstraintSurrogate
from nsga2_v6_advanced import SolucaoAvancada, salvar_results_advanced
from src.instance_readers.cordeau_reader import read_cordeau_instance


class NSGA2HybridALNS(NSGA2ConstraintSurrogate):
    """Variante proposta: constraint-domination, ocupacao e ALNS adaptativo."""

    def __init__(self, *args, **kwargs):
        kwargs.setdefault("decoder_mode", "hybrid_capacity")
        kwargs.setdefault("prob_local_search", 0.20)
        kwargs.setdefault("prob_alns", 0.25)
        kwargs.setdefault("local_search_attempts", 6)
        kwargs.setdefault("alns_iterations", 2)
        kwargs.setdefault("alns_destroy_fraction", 0.20)
        # O surrogate fica fora desta ablação para medir somente decoder + ALNS.
        kwargs.setdefault("surrogate_filter_rate", 0.0)
        kwargs.setdefault("surrogate_min_samples", 10**9)
        super().__init__(*args, **kwargs)
        self.execution_log["parameters"]["algorithm"] = "NSGA-II Hybrid ALNS 2-objective"

    def _score_escalar(self, sol: SolucaoAvancada) -> float:
        loaded_distance = sum(
            float(route.get("loaded_distance", 0.0)) for route in sol.route_metrics
        )
        average_load = sum(
            float(route.get("average_load", 0.0)) for route in sol.route_metrics
        )
        return (
            sol.violacoes_ponderado * 100000.0
            + sol.distancia
            + sol.tempo_espera * 0.10
            + sol.tempo_total * 0.05
            - loaded_distance * 0.05
            - average_load * 0.10
        )


def main() -> None:
    parser = argparse.ArgumentParser(description="NSGA-II hibrido capacity-aware + ALNS.")
    parser.add_argument("--instance", required=True)
    parser.add_argument("--pop-size", type=int, default=50)
    parser.add_argument("--generations", type=int, default=100)
    parser.add_argument("--seed", type=int, default=None)
    parser.add_argument("--prob-local-search", type=float, default=0.20)
    parser.add_argument("--prob-alns", type=float, default=0.25)
    parser.add_argument("--local-search-attempts", type=int, default=6)
    parser.add_argument("--alns-iterations", type=int, default=2)
    parser.add_argument("--alns-destroy-fraction", type=float, default=0.20)
    parser.add_argument("--output", default="results/nsga2_hybrid_alns.json")
    args = parser.parse_args()

    instance = read_cordeau_instance(args.instance)
    solver = NSGA2HybridALNS(
        instance,
        pop_size=args.pop_size,
        generations=args.generations,
        instance_path=args.instance,
        seed=args.seed,
        prob_local_search=args.prob_local_search,
        prob_alns=args.prob_alns,
        local_search_attempts=args.local_search_attempts,
        alns_iterations=args.alns_iterations,
        alns_destroy_fraction=args.alns_destroy_fraction,
    )
    pareto = solver.evoluir()
    salvar_results_advanced(
        pareto,
        solver.historico,
        instance,
        output_path=args.output,
        external_archive=solver.elite_archive,
        execution_metadata={
            "algorithm": "NSGA-II Hybrid ALNS 2-objective",
            "evaluations": solver.avaliacoes,
            "decoder_mode": solver.decoder_mode,
            "alns_improvements": solver.alns_improvements,
            "alns_destroy_weights": solver.alns_operator_weights,
            "alns_repair_weights": solver.alns_repair_weights,
        },
    )
    print(f"[OK] Resultado salvo em {args.output}")


if __name__ == "__main__":
    main()
