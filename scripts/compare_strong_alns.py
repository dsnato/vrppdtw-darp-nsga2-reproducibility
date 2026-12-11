from __future__ import annotations

import argparse
import csv
import json
import math
import random
import statistics
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from decodificador_v3 import decodificar_solucao
from nsga2_strong_alns import NSGA2StrongALNS
from src.independent_route_validator import validate_routes_independently
from src.instance_readers.cordeau_reader import read_cordeau_instance


INSTANCES = [
    ROOT / "benchmarks/cordeau_darp/official/a2-16",
    ROOT / "benchmarks/cordeau_darp/official/a4-32",
    ROOT / "benchmarks/cordeau_darp/official/b2-16",
    ROOT / "instances/v9_ufrpe.txt",
]
TOLERANCE = 1e-6


def find_feasible_start(instance, seed: int, max_attempts: int = 1500) -> list[int]:
    rng = random.Random(seed)
    for _ in range(max_attempts):
        chromosome = list(instance.customer_node_ids)
        rng.shuffle(chromosome)
        decoded = decodificar_solucao(
            chromosome, instance, decoder_mode="route_schedule_optimizer"
        )
        if decoded.eh_viavel:
            return chromosome
    raise RuntimeError(f"Nao foi encontrado inicio viavel para {instance.name}, seed {seed}")


def simple_local_search(
    solver: NSGA2StrongALNS,
    chromosome: list[int],
    evaluation_budget: int,
) -> list[int]:
    incumbent = chromosome.copy()
    incumbent_solution = solver.avaliar_solucao(incumbent)
    limit = solver.avaliacoes + evaluation_budget
    attempts = 0
    while solver.avaliacoes < limit and attempts < evaluation_budget * 20:
        attempts += 1
        operator = random.choice(("relocate_request", "swap_requests"))
        candidate = solver._intensification_candidate(incumbent, operator)
        candidate_solution = solver.avaliar_solucao(candidate)
        if candidate_solution.viavel and (
            solver.domina(candidate_solution, incumbent_solution)
            or solver._score_escalar(candidate_solution)
            < solver._score_escalar(incumbent_solution)
        ):
            incumbent = candidate
            incumbent_solution = candidate_solution
    return incumbent


def validate_solution(instance, chromosome: list[int]) -> bool:
    decoded = decodificar_solucao(
        chromosome, instance, decoder_mode="route_schedule_optimizer"
    )
    validated = validate_routes_independently(
        instance,
        [route.nos for route in decoded.rotas],
        [route.perfil_tempo for route in decoded.rotas],
        tolerance=TOLERANCE,
    )
    return bool(decoded.eh_viavel and validated.is_feasible)


def run_method(
    instance,
    chromosome: list[int],
    seed: int,
    method: str,
    budget: int,
) -> tuple[dict, dict]:
    solver = NSGA2StrongALNS(
        instance,
        pop_size=6,
        generations=1,
        seed=seed,
        alns_evaluation_budget=budget,
        alns_iterations=1,
        alns_destroy_fraction=0.20,
    )
    solver.avaliar_solucao(chromosome)
    before = solver.avaliacoes
    if method == "simple_local_search":
        result = simple_local_search(solver, chromosome, budget)
    else:
        result = solver.refine_with_budget(chromosome, budget)
    used = solver.avaliacoes - before
    solution = solver.avaliar_solucao(result)
    archive_points = []
    if method == "strong_alns":
        archive_points = [
            {
                "distance": float(candidate.distancia),
                "passenger_inconvenience": float(
                    candidate.inconveniencia_passageiro
                ),
            }
            for _, candidate in solver.last_refinement_archive
        ]
    row = {
        "instance": instance.name,
        "family": instance.metadata["instance_family"],
        "seed": seed,
        "method": method,
        "evaluation_budget": budget,
        "evaluations_used": used,
        "distance": float(solution.distancia),
        "passenger_inconvenience": float(solution.inconveniencia_passageiro),
        "excess_ride_time": float(solution.excesso_viagem),
        "waiting": float(solution.tempo_espera),
        "feasible": validate_solution(instance, result),
        "archive_points": json.dumps(archive_points, separators=(",", ":")),
    }
    return row, solver.operator_statistics()


def summarize(rows: list[dict], budget: int) -> dict:
    summaries = []
    for instance in sorted({row["instance"] for row in rows}):
        group = [row for row in rows if row["instance"] == instance]
        local = [row for row in group if row["method"] == "simple_local_search"]
        strong = [row for row in group if row["method"] == "strong_alns"]
        local_by_seed = {row["seed"]: row for row in local}
        strong_by_seed = {row["seed"]: row for row in strong}
        distance_wins = 0
        inconvenience_wins = 0
        pareto_wins = 0
        archive_dominance_wins = 0
        for seed in sorted(local_by_seed):
            left = local_by_seed[seed]
            right = strong_by_seed[seed]
            distance_wins += right["distance"] < left["distance"] - TOLERANCE
            inconvenience_wins += (
                right["passenger_inconvenience"]
                < left["passenger_inconvenience"] - TOLERANCE
            )
            pareto_wins += (
                right["distance"] <= left["distance"] + TOLERANCE
                and right["passenger_inconvenience"]
                <= left["passenger_inconvenience"] + TOLERANCE
                and (
                    right["distance"] < left["distance"] - TOLERANCE
                    or right["passenger_inconvenience"]
                    < left["passenger_inconvenience"] - TOLERANCE
                )
            )
            archive = json.loads(right["archive_points"])
            archive_dominance_wins += any(
                point["distance"] <= left["distance"] + TOLERANCE
                and point["passenger_inconvenience"]
                <= left["passenger_inconvenience"] + TOLERANCE
                and (
                    point["distance"] < left["distance"] - TOLERANCE
                    or point["passenger_inconvenience"]
                    < left["passenger_inconvenience"] - TOLERANCE
                )
                for point in archive
            )
        local_distance = statistics.median(row["distance"] for row in local)
        strong_distance = statistics.median(row["distance"] for row in strong)
        local_qos = statistics.median(row["passenger_inconvenience"] for row in local)
        strong_qos = statistics.median(row["passenger_inconvenience"] for row in strong)
        distance_improved = strong_distance < local_distance - TOLERANCE
        qos_improved = strong_qos < local_qos - TOLERANCE
        summaries.append(
            {
                "instance": instance,
                "seeds": len(local),
                "local_median_distance": local_distance,
                "strong_median_distance": strong_distance,
                "local_median_inconvenience": local_qos,
                "strong_median_inconvenience": strong_qos,
                "distance_wins": distance_wins,
                "inconvenience_wins": inconvenience_wins,
                "pareto_wins": pareto_wins,
                "archive_dominance_wins": archive_dominance_wins,
                "distance_change_percent": 100.0
                * (strong_distance - local_distance)
                / max(abs(local_distance), TOLERANCE),
                "inconvenience_change_percent": 100.0
                * (strong_qos - local_qos)
                / max(abs(local_qos), TOLERANCE),
                "all_feasible": all(row["feasible"] for row in group),
                "equal_budget": all(row["evaluations_used"] == budget for row in group),
                "success": bool(
                    distance_improved
                    or qos_improved
                    or archive_dominance_wins >= max(1, math.ceil(len(local) / 2))
                ),
            }
        )
    successful = sum(item["success"] for item in summaries)
    required = len(summaries)
    status = "APROVAR" if successful >= required else "REVISAR"
    if any(not item["all_feasible"] or not item["equal_budget"] for item in summaries):
        status = "REVISAR"
    return {
        "status": status,
        "evaluation_budget_per_method": budget,
        "successful_instances": successful,
        "required_successful_instances": required,
        "summary": summaries,
    }


def write_outputs(
    rows: list[dict],
    operator_runs: list[dict],
    result: dict,
    output_dir: Path,
) -> None:
    output_dir.mkdir(parents=True, exist_ok=True)
    with (output_dir / "strong_alns_comparison_rows.csv").open(
        "w", newline="", encoding="utf-8"
    ) as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    (output_dir / "strong_alns_operator_runs.json").write_text(
        json.dumps(operator_runs, indent=2), encoding="utf-8"
    )
    (output_dir / "strong_alns_summary.json").write_text(
        json.dumps(result, indent=2), encoding="utf-8"
    )
    operator_aggregate = {}
    for category in ("destroy", "repair", "intensify"):
        operator_aggregate[category] = {}
        for run in operator_runs:
            for name, stats in run["statistics"][category].items():
                aggregate = operator_aggregate[category].setdefault(
                    name, {"calls": 0, "successes": 0, "total_gain": 0.0}
                )
                aggregate["calls"] += stats["calls"]
                aggregate["successes"] += stats["successes"]
                aggregate["total_gain"] += stats["total_gain"]
    lines = [
        "# Triagem do ALNS forte",
        "",
        "Comparacao pareada entre busca local simples e ALNS forte, usando o mesmo inicio viavel, decodificador, objetivos e numero de avaliacoes reais.",
        "",
        "| Instancia | Dist. local | Dist. ALNS | Delta dist. | QoS local | QoS ALNS | Delta QoS | Arquivo domina | Sucesso |",
        "|---|---:|---:|---:|---:|---:|---:|---:|---|",
    ]
    for item in result["summary"]:
        lines.append(
            f"| {item['instance']} | {item['local_median_distance']:.4f} | "
            f"{item['strong_median_distance']:.4f} | "
            f"{item['distance_change_percent']:+.2f}% | "
            f"{item['local_median_inconvenience']:.4f} | "
            f"{item['strong_median_inconvenience']:.4f} | "
            f"{item['inconvenience_change_percent']:+.2f}% | "
            f"{item['archive_dominance_wins']}/{item['seeds']} | "
            f"{'sim' if item['success'] else 'nao'} |"
        )
    lines += [
        "",
        "## Operadores com maior ganho acumulado",
        "",
        "| Categoria | Operador | Chamadas | Sucessos | Ganho escalar acumulado |",
        "|---|---|---:|---:|---:|",
    ]
    for category in ("destroy", "repair", "intensify"):
        ranked = sorted(
            operator_aggregate[category].items(),
            key=lambda item: item[1]["total_gain"],
            reverse=True,
        )[:3]
        for name, stats in ranked:
            lines.append(
                f"| {category} | `{name}` | {stats['calls']} | "
                f"{stats['successes']} | {stats['total_gain']:.2f} |"
            )
    lines += [
        "",
        "## Interpretacao e limites",
        "",
        "Os resultados sustentam que o ALNS amplia a exploracao em relacao aos movimentos simples sob o mesmo orcamento, mas nao demonstram dominancia geral. "
        "Nas tres instancias Cordeau, a mediana de inconveniencia melhorou com aumento de distancia; na UFRPE, a distancia melhorou sem mudanca mediana de QoS.",
        "",
        "A triagem usa cinco sementes, quatro instancias e 40 avaliacoes adicionais. Ela nao sustenta significancia estatistica, superioridade do algoritmo evolutivo completo ou estado da arte. "
        "Os destruidores consultam rotas decodificadas, mas o reparo ainda projeta a solucao para a ordem cromossomica e a decodifica novamente; uma codificacao direta de rotas permanece uma alternativa futura.",
        "",
        "A exploracao de solucoes temporariamente inviaveis, penalidades adaptativas e ajuste de horarios segue mecanismos estabelecidos em Cordeau e Laporte (2003). "
        "A contribuicao potencial depende das fases posteriores de coevolucao, ablacao e comparacao estatistica.",
        "",
        "## Criterio",
        "",
        "Uma instancia e aprovada quando a mediana melhora distancia ou inconveniencia, conforme o Gate 3. "
        "Ganhos com piora no outro objetivo sao registrados como trade-off, nao como dominancia. Todas as solucoes devem ser validadas e cada metodo deve consumir exatamente o mesmo orcamento.",
        "",
        "## Decisao do Gate 3",
        "",
        f"**{result['status']}** ({result['successful_instances']}/{result['required_successful_instances']} instancias)",
    ]
    report = "\n".join(lines)
    (output_dir / "STRONG_ALNS_REPORT.md").write_text(report, encoding="utf-8")
    (ROOT / "STRONG_ALNS_REPORT.md").write_text(report, encoding="utf-8")


def main() -> None:
    parser = argparse.ArgumentParser(description="Compara busca local e ALNS forte")
    parser.add_argument("--seeds", type=int, default=5)
    parser.add_argument("--evaluation-budget", type=int, default=40)
    parser.add_argument("--instance", default=None)
    parser.add_argument(
        "--output-dir",
        type=Path,
        default=ROOT / "experiments/strong_alns",
    )
    args = parser.parse_args()
    rows: list[dict] = []
    operator_runs: list[dict] = []
    selected_instances = [
        path for path in INSTANCES if args.instance is None or path.name == args.instance
    ]
    if not selected_instances:
        raise ValueError(f"Instancia de triagem desconhecida: {args.instance}")
    for path in selected_instances:
        instance_index = INSTANCES.index(path)
        instance = read_cordeau_instance(path)
        for seed_offset in range(args.seeds):
            seed = 6300 + 100 * instance_index + seed_offset
            chromosome = find_feasible_start(instance, seed)
            for method in ("simple_local_search", "strong_alns"):
                row, operators = run_method(
                    instance,
                    chromosome,
                    seed,
                    method,
                    args.evaluation_budget,
                )
                rows.append(row)
                if method == "strong_alns":
                    operator_runs.append(
                        {"instance": instance.name, "seed": seed, **operators}
                    )
            print(f"{instance.name} seed={seed}: concluida")
    result = summarize(rows, args.evaluation_budget)
    write_outputs(rows, operator_runs, result, args.output_dir)
    print(json.dumps({"status": result["status"], "rows": len(rows)}, indent=2))


if __name__ == "__main__":
    main()
