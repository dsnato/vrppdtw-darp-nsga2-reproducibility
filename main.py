from __future__ import annotations

import argparse

from nsga2_v6_advanced import NSGA2Advanced, salvar_results_advanced
from src.instance_readers.cordeau_reader import read_cordeau_instance


def main() -> None:
    parser = argparse.ArgumentParser(description="Executa NSGA-II Advanced com instancia UFRPE em formato PDPTW.")
    parser.add_argument("--instance", required=True, help="Arquivo de instancia UFRPE.")
    parser.add_argument("--pop-size", type=int, default=50, help="Tamanho da populacao.")
    parser.add_argument("--generations", type=int, default=100, help="Numero de geracoes.")
    parser.add_argument("--seed", type=int, default=None, help="Semente aleatoria para reproducibilidade.")
    parser.add_argument("--prob-local-search", type=float, default=0.25, help="Probabilidade de busca local por filho.")
    parser.add_argument("--prob-alns", type=float, default=0.20, help="Probabilidade de ALNS por filho.")
    parser.add_argument("--local-search-attempts", type=int, default=8, help="Tentativas de busca local por aplicacao.")
    parser.add_argument("--max-archive-size", type=int, default=None, help="Tamanho maximo do arquivo externo Pareto.")
    args = parser.parse_args()

    instance = read_cordeau_instance(args.instance)
    solver = NSGA2Advanced(
        instance,
        pop_size=args.pop_size,
        generations=args.generations,
        instance_path=args.instance,
        seed=args.seed,
        prob_local_search=args.prob_local_search,
        prob_alns=args.prob_alns,
        local_search_attempts=args.local_search_attempts,
        max_archive_size=args.max_archive_size,
    )
    pareto_front = solver.evoluir()
    salvar_results_advanced(
        pareto_front,
        solver.historico,
        instance,
        external_archive=solver.elite_archive,
        execution_metadata={
            "evaluations": solver.avaliacoes,
            "local_search_improvements": solver.local_search_improvements,
            "alns_improvements": solver.alns_improvements,
        },
    )

    print("[OK] Execucao concluida.")
    print("[OK] Log completo: results/execution_log.json")
    print("[OK] Resultados: results/results_advanced.json")


if __name__ == "__main__":
    main()
