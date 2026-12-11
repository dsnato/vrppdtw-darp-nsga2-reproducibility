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

from nsga2_strong_alns import NSGA2StrongALNS
from scripts.compare_strong_alns import (
    INSTANCES,
    TOLERANCE,
    find_feasible_start,
    validate_solution,
)
from src.instance_readers.cordeau_reader import read_cordeau_instance


def normalized_hypervolume(
    points: list[tuple[float, float]],
    bounds: list[tuple[float, float]],
) -> float:
    if not points or not bounds:
        return 0.0
    min_distance = min(point[0] for point in bounds)
    max_distance = max(point[0] for point in bounds)
    min_qos = min(point[1] for point in bounds)
    max_qos = max(point[1] for point in bounds)
    distance_range = max(max_distance - min_distance, abs(max_distance) * 0.05, 1e-9)
    qos_range = max(max_qos - min_qos, abs(max_qos) * 0.05, 1e-9)
    reference_distance = max_distance + 0.10 * distance_range
    reference_qos = max_qos + 0.10 * qos_range
    normalized = sorted(
        {
            (
                min(
                    1.0,
                    max(
                        0.0,
                        (distance - min_distance)
                        / max(reference_distance - min_distance, 1e-9),
                    ),
                ),
                min(
                    1.0,
                    max(
                        0.0,
                        (qos - min_qos)
                        / max(reference_qos - min_qos, 1e-9),
                    ),
                ),
            )
            for distance, qos in points
        }
    )
    hypervolume = 0.0
    best_qos = 1.0
    for distance, qos in normalized:
        if qos >= best_qos:
            continue
        hypervolume += (1.0 - distance) * (best_qos - qos)
        best_qos = qos
    return max(0.0, hypervolume)


def run_mode(
    instance,
    chromosome: list[int],
    seed: int,
    mode: str,
    budget: int,
) -> tuple[dict, dict]:
    random.seed(seed)
    solver = NSGA2StrongALNS(
        instance,
        pop_size=6,
        generations=1,
        seed=seed,
        alns_evaluation_budget=budget,
        alns_iterations=1,
        alns_destroy_fraction=0.20,
        alns_reward_mode=mode,
    )
    solver.avaliar_solucao(chromosome)
    before = solver.avaliacoes
    result = solver.refine_with_budget(chromosome, budget)
    used = solver.avaliacoes - before
    solution = solver.avaliar_solucao(result)
    archive = [
        (
            float(candidate.distancia),
            float(candidate.inconveniencia_passageiro),
        )
        for _, candidate in solver.last_refinement_archive
        if candidate.viavel
    ]
    row = {
        "instance": instance.name,
        "family": instance.metadata["instance_family"],
        "seed": seed,
        "reward_mode": mode,
        "evaluation_budget": budget,
        "evaluations_used": used,
        "distance": float(solution.distancia),
        "passenger_inconvenience": float(solution.inconveniencia_passageiro),
        "excess_ride_time": float(solution.excesso_viagem),
        "waiting": float(solution.tempo_espera),
        "feasible": validate_solution(instance, result),
        "archive_size": len(archive),
        "archive_points": json.dumps(archive, separators=(",", ":")),
    }
    return row, solver.operator_statistics()


def dominates(left: dict, right: dict) -> bool:
    return bool(
        left["distance"] <= right["distance"] + TOLERANCE
        and left["passenger_inconvenience"]
        <= right["passenger_inconvenience"] + TOLERANCE
        and (
            left["distance"] < right["distance"] - TOLERANCE
            or left["passenger_inconvenience"]
            < right["passenger_inconvenience"] - TOLERANCE
        )
    )


def summarize(rows: list[dict], budget: int) -> dict:
    summaries = []
    for instance in sorted({row["instance"] for row in rows}):
        group = [row for row in rows if row["instance"] == instance]
        scalar = {row["seed"]: row for row in group if row["reward_mode"] == "scalar"}
        pareto = {
            row["seed"]: row
            for row in group
            if row["reward_mode"] == "pareto_archive"
        }
        hv_scalar = []
        hv_pareto = []
        hv_wins = 0
        returned_dominance_wins = 0
        archive_dominance_wins = 0
        for seed in sorted(scalar):
            left = scalar[seed]
            right = pareto[seed]
            left_archive = [tuple(point) for point in json.loads(left["archive_points"])]
            right_archive = [tuple(point) for point in json.loads(right["archive_points"])]
            bounds = left_archive + right_archive
            left_hv = normalized_hypervolume(left_archive, bounds)
            right_hv = normalized_hypervolume(right_archive, bounds)
            hv_scalar.append(left_hv)
            hv_pareto.append(right_hv)
            hv_wins += right_hv > left_hv + 1e-12
            returned_dominance_wins += dominates(right, left)
            archive_dominance_wins += any(
                distance <= left["distance"] + TOLERANCE
                and qos <= left["passenger_inconvenience"] + TOLERANCE
                and (
                    distance < left["distance"] - TOLERANCE
                    or qos < left["passenger_inconvenience"] - TOLERANCE
                )
                for distance, qos in right_archive
            )

        scalar_rows = list(scalar.values())
        pareto_rows = list(pareto.values())
        scalar_distance = statistics.median(row["distance"] for row in scalar_rows)
        pareto_distance = statistics.median(row["distance"] for row in pareto_rows)
        scalar_qos = statistics.median(
            row["passenger_inconvenience"] for row in scalar_rows
        )
        pareto_qos = statistics.median(
            row["passenger_inconvenience"] for row in pareto_rows
        )
        hv_required = max(1, math.ceil(len(scalar_rows) / 2))
        summaries.append(
            {
                "instance": instance,
                "seeds": len(scalar_rows),
                "scalar_median_distance": scalar_distance,
                "pareto_median_distance": pareto_distance,
                "scalar_median_qos": scalar_qos,
                "pareto_median_qos": pareto_qos,
                "scalar_median_hv": statistics.median(hv_scalar),
                "pareto_median_hv": statistics.median(hv_pareto),
                "hv_wins": hv_wins,
                "returned_dominance_wins": returned_dominance_wins,
                "archive_dominance_wins": archive_dominance_wins,
                "all_feasible": all(row["feasible"] for row in group),
                "equal_budget": all(row["evaluations_used"] == budget for row in group),
                "success": bool(
                    hv_wins >= hv_required
                    or archive_dominance_wins >= hv_required
                ),
            }
        )
    return {
        "status": (
            "PROMISSOR"
            if sum(item["success"] for item in summaries) >= math.ceil(len(summaries) / 2)
            and all(item["all_feasible"] and item["equal_budget"] for item in summaries)
            else "REVISAR"
        ),
        "evaluation_budget_per_mode": budget,
        "summary": summaries,
    }


def write_outputs(
    rows: list[dict], operator_runs: list[dict], result: dict, output_dir: Path
) -> None:
    output_dir.mkdir(parents=True, exist_ok=True)
    with (output_dir / "alns_reward_rows.csv").open(
        "w", newline="", encoding="utf-8"
    ) as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    (output_dir / "alns_reward_operator_runs.json").write_text(
        json.dumps(operator_runs, indent=2), encoding="utf-8"
    )
    (output_dir / "alns_reward_summary.json").write_text(
        json.dumps(result, indent=2), encoding="utf-8"
    )
    lines = [
        "# Recompensa multiobjetivo do ALNS",
        "",
        "Comparação pareada entre a recompensa escalar legada e a recompensa baseada em dominância, entrada no arquivo e ganho de hipervolume. Os demais componentes e o orçamento de decodificações são idênticos.",
        "",
        "| Instância | Sementes | HV escalar | HV Pareto | Vitórias HV | Dist. escalar | Dist. Pareto | QoS escalar | QoS Pareto | Arquivo domina | Resultado |",
        "|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|",
    ]
    for item in result["summary"]:
        lines.append(
            f"| {item['instance']} | {item['seeds']} | "
            f"{item['scalar_median_hv']:.4f} | {item['pareto_median_hv']:.4f} | "
            f"{item['hv_wins']}/{item['seeds']} | "
            f"{item['scalar_median_distance']:.4f} | {item['pareto_median_distance']:.4f} | "
            f"{item['scalar_median_qos']:.4f} | {item['pareto_median_qos']:.4f} | "
            f"{item['archive_dominance_wins']}/{item['seeds']} | "
            f"{'promissor' if item['success'] else 'revisar'} |"
        )
    lines += [
        "",
        "## Interpretação",
        "",
        "Esta é uma triagem de mecanismo. `PROMISSOR` autoriza ampliar sementes; não significa superioridade estatística nem estado da arte. O HV é normalizado por par de execuções usando limites comuns às duas frentes.",
        "",
        f"**Decisão:** {result['status']}",
    ]
    (output_dir / "ALNS_REWARD_REPORT.md").write_text(
        "\n".join(lines), encoding="utf-8"
    )


def main() -> None:
    parser = argparse.ArgumentParser(description="Compara recompensas do ALNS")
    parser.add_argument("--seeds", type=int, default=2)
    parser.add_argument("--evaluation-budget", type=int, default=24)
    parser.add_argument("--instance", default=None)
    parser.add_argument(
        "--output-dir",
        type=Path,
        default=ROOT / "experiments/alns_multiobjective_reward_smoke",
    )
    args = parser.parse_args()
    selected_instances = [
        path for path in INSTANCES if args.instance is None or path.name == args.instance
    ]
    if not selected_instances:
        raise ValueError(f"Instância desconhecida: {args.instance}")

    rows = []
    operator_runs = []
    for path in selected_instances:
        instance_index = INSTANCES.index(path)
        instance = read_cordeau_instance(path)
        for seed_offset in range(args.seeds):
            seed = 7300 + 100 * instance_index + seed_offset
            chromosome = find_feasible_start(instance, seed)
            for mode in ("scalar", "pareto_archive"):
                row, operators = run_mode(instance, chromosome, seed, mode, args.evaluation_budget)
                rows.append(row)
                operator_runs.append(
                    {
                        "instance": instance.name,
                        "seed": seed,
                        "reward_mode": mode,
                        **operators,
                    }
                )
            print(f"{instance.name} seed={seed}: concluída")
    result = summarize(rows, args.evaluation_budget)
    write_outputs(rows, operator_runs, result, args.output_dir)
    print(json.dumps({"status": result["status"], "rows": len(rows)}, indent=2))


if __name__ == "__main__":
    main()
