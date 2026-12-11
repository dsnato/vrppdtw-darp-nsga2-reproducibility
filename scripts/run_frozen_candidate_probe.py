from __future__ import annotations

import argparse
import csv
import json
import statistics
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from nsga2_strong_alns import NSGA2StrongALNS
from nsga2_v6_advanced import EvaluationBudgetReached, NSGA2Advanced
from src.frozen_candidate import (
    FrozenCandidateConfig,
    build_adaptive_candidate,
    build_frozen_candidate,
    build_extreme_preserving_hypervolume_candidate,
    build_online_credit_candidate,
    build_hypervolume_candidate,
)
from src.instance_readers.cordeau_reader import read_cordeau_instance


METHODS = (
    "baseline_5obj",
    "constraint_2obj",
    "adaptive_pressure_2obj",
    "hypervolume_selection_2obj",
    "hypervolume_extremes_2obj",
    "online_credit_2obj",
    "strong_alns_2obj",
)
DEFAULT_INSTANCES = ("a2-16", "b2-16")


def build_solver(method: str, instance, path: Path, args, seed: int):
    shared = dict(
        instancia=instance,
        pop_size=args.pop_size,
        generations=args.generations,
        instance_path=str(path),
        seed=seed,
        decoder_mode="route_schedule_optimizer",
        max_archive_size=args.max_archive_size,
        max_evaluations=args.max_evaluations,
    )
    if method == "baseline_5obj":
        return NSGA2Advanced(
            **shared,
            prob_local_search=0.0,
            prob_alns=0.0,
        )
    if method == "constraint_2obj":
        return build_frozen_candidate(
            instance,
            seed=seed,
            instance_path=str(path),
            config=FrozenCandidateConfig(
                population_size=args.pop_size,
                generations=args.generations,
                max_evaluations=args.max_evaluations,
                max_archive_size=args.max_archive_size,
            ),
        )
    if method == "adaptive_pressure_2obj":
        return build_adaptive_candidate(
            instance,
            seed=seed,
            instance_path=str(path),
            config=FrozenCandidateConfig(
                population_size=args.pop_size,
                generations=args.generations,
                max_evaluations=args.max_evaluations,
                max_archive_size=args.max_archive_size,
            ),
        )
    if method == "hypervolume_selection_2obj":
        return build_hypervolume_candidate(
            instance,
            seed=seed,
            instance_path=str(path),
            config=FrozenCandidateConfig(
                population_size=args.pop_size,
                generations=args.generations,
                max_evaluations=args.max_evaluations,
                max_archive_size=args.max_archive_size,
            ),
        )
    if method == "hypervolume_extremes_2obj":
        return build_extreme_preserving_hypervolume_candidate(
            instance,
            seed=seed,
            instance_path=str(path),
            config=FrozenCandidateConfig(
                population_size=args.pop_size,
                generations=args.generations,
                max_evaluations=args.max_evaluations,
                max_archive_size=args.max_archive_size,
            ),
        )
    if method == "online_credit_2obj":
        return build_online_credit_candidate(
            instance,
            seed=seed,
            instance_path=str(path),
            config=FrozenCandidateConfig(
                population_size=args.pop_size,
                generations=args.generations,
                max_evaluations=args.max_evaluations,
                max_archive_size=args.max_archive_size,
            ),
        )
    return NSGA2StrongALNS(
        **shared,
        alns_evaluation_budget=args.alns_evaluation_budget,
        alns_warmup_fraction=args.alns_warmup_fraction,
        alns_stagnation_patience=args.alns_stagnation_patience,
        alns_intensification_trials=args.alns_intensification_trials,
        prob_alns=args.prob_alns,
        surrogate_filter_rate=0.0,
        surrogate_min_samples=10**9,
    )


def run_one(method: str, path: Path, args, seed: int) -> dict:
    instance = read_cordeau_instance(path)
    solver = build_solver(method, instance, path, args, seed)
    started = time.perf_counter()
    budget_reached = False
    try:
        front = solver.evoluir()
    except EvaluationBudgetReached:
        budget_reached = True
        front = list(solver.elite_archive)
    runtime = time.perf_counter() - started
    feasible = [solution for solution in front if solution.viavel]
    archive = list(solver.elite_archive)
    feasible_archive = [solution for solution in archive if solution.viavel]
    archive_points = [
        [float(solution.distancia), float(solution.inconveniencia_passageiro)]
        for solution in feasible_archive
    ]
    operator_stats = (
        solver.operator_statistics()
        if isinstance(solver, NSGA2StrongALNS)
        else {}
    )
    alns_stats = operator_stats.get("evolution", {})
    stagnation_stats = operator_stats.get("stagnation", {})
    pressure_log = getattr(solver, "selection_pressure_log", [])
    distance_weights = [row["distance_weight"] for row in pressure_log]
    second_weights = [row["second_weight"] for row in pressure_log]
    best_distance = min(
        (float(solution.distancia) for solution in feasible), default=float("inf")
    )
    best_qos = min(
        (float(solution.inconveniencia_passageiro) for solution in feasible),
        default=float("inf"),
    )
    return {
        "instance": path.name,
        "method": method,
        "seed": seed,
        "population": args.pop_size,
        "generations": args.generations,
        "evaluations": solver.avaliacoes,
        "evaluation_budget": args.max_evaluations,
        "budget_reached": budget_reached,
        "runtime_seconds": runtime,
        "front_size": len(front),
        "feasible_front_size": len(feasible),
        "archive_size": len(archive),
        "feasible_archive_size": len(feasible_archive),
        "feasible_archive_points": json.dumps(
            archive_points, separators=(",", ":")
        ),
        "completed_generations": len(solver.historico),
        "feasible": bool(feasible),
        "best_distance": best_distance,
        "best_passenger_inconvenience": best_qos,
        "alns_calls": int(alns_stats.get("calls", 0)),
        "alns_evaluations": int(alns_stats.get("evaluations", 0)),
        "alns_changed_outputs": int(alns_stats.get("changed_outputs", 0)),
        "alns_evaluated_candidates": int(
            alns_stats.get("evaluated_candidates", 0)
        ),
        "alns_environmental_survivors": int(
            alns_stats.get("environmental_survivors", 0)
        ),
        "alns_archive_survivors": int(alns_stats.get("archive_survivors", 0)),
        "alns_stagnation_stops": int(stagnation_stats.get("stops", 0)),
        "selection_pressure_mode": getattr(
            solver, "selection_pressure_mode", "not_applicable"
        ),
        "selection_pressure_updates": len(pressure_log),
        "distance_weight_min": min(distance_weights, default=1.0),
        "distance_weight_max": max(distance_weights, default=1.0),
        "second_weight_min": min(second_weights, default=1.0),
        "second_weight_max": max(second_weights, default=1.0),
        "environmental_selection_mode": getattr(
            solver, "environmental_selection_mode", "not_applicable"
        ),
        "hypervolume_selection_events": int(
            getattr(solver, "hypervolume_selection_events", 0)
        ),
        "environmental_credit_crowding": float(
            getattr(solver, "environmental_credit", {}).get("crowding", 0.0)
        ),
        "environmental_credit_hypervolume": float(
            getattr(solver, "environmental_credit", {}).get("hypervolume", 0.0)
        ),
        "environmental_credit_events": len(
            getattr(solver, "environmental_credit_log", [])
        ),
    }


def summarize(rows: list[dict]) -> list[dict]:
    result = []
    for instance in sorted({row["instance"] for row in rows}):
        for method in METHODS:
            group = [
                row
                for row in rows
                if row["instance"] == instance and row["method"] == method
            ]
            if not group:
                continue
            result.append(
                {
                    "instance": instance,
                    "method": method,
                    "runs": len(group),
                    "feasible_runs": sum(row["feasible"] for row in group),
                    "median_distance": statistics.median(
                        row["best_distance"] for row in group
                    ),
                    "median_qos": statistics.median(
                        row["best_passenger_inconvenience"] for row in group
                    ),
                    "median_evaluations": statistics.median(
                        row["evaluations"] for row in group
                    ),
                    "median_runtime_seconds": statistics.median(
                        row["runtime_seconds"] for row in group
                    ),
                }
            )
    return result


def write_outputs(rows: list[dict], summary: list[dict], output_dir: Path) -> None:
    output_dir.mkdir(parents=True, exist_ok=True)
    with (output_dir / "runs.csv").open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    (output_dir / "summary.json").write_text(
        json.dumps(summary, indent=2), encoding="utf-8"
    )
    lines = [
        "# Sonda de custo do candidato congelado",
        "",
        "Esta sonda mede custo e sanidade. Tres sementes nao sustentam inferencia estatistica.",
        "",
        "| Instancia | Metodo | Viaveis | Distancia mediana | QoS mediana | Avaliacoes medianas | Tempo mediano (s) |",
        "|---|---|---:|---:|---:|---:|---:|",
    ]
    for row in summary:
        lines.append(
            f"| {row['instance']} | `{row['method']}` | "
            f"{row['feasible_runs']}/{row['runs']} | {row['median_distance']:.4f} | "
            f"{row['median_qos']:.4f} | {row['median_evaluations']:.1f} | "
            f"{row['median_runtime_seconds']:.2f} |"
        )
    (output_dir / "PROBE_REPORT.md").write_text("\n".join(lines), encoding="utf-8")


def main() -> None:
    parser = argparse.ArgumentParser(description="Sonda do candidato congelado")
    parser.add_argument("--instances", nargs="+", default=list(DEFAULT_INSTANCES))
    parser.add_argument("--methods", nargs="+", choices=METHODS, default=list(METHODS))
    parser.add_argument("--seeds", nargs="+", type=int, default=[9101, 9102, 9103])
    parser.add_argument("--pop-size", type=int, default=10)
    parser.add_argument("--generations", type=int, default=10)
    parser.add_argument("--max-evaluations", type=int, default=50)
    parser.add_argument("--max-archive-size", type=int, default=50)
    parser.add_argument("--alns-evaluation-budget", type=int, default=12)
    parser.add_argument("--prob-alns", type=float, default=0.12)
    parser.add_argument("--alns-warmup-fraction", type=float, default=0.0)
    parser.add_argument("--alns-stagnation-patience", type=int, default=0)
    parser.add_argument("--alns-intensification-trials", type=int, default=4)
    parser.add_argument(
        "--output-dir",
        type=Path,
        default=ROOT / "experiments/final_candidate/cost_probe_3seeds",
    )
    args = parser.parse_args()
    rows = []
    for instance_name in args.instances:
        path = ROOT / "benchmarks/cordeau_darp/official" / instance_name
        if not path.exists():
            raise FileNotFoundError(path)
        for seed in args.seeds:
            for method in args.methods:
                row = run_one(method, path, args, seed)
                rows.append(row)
                print(
                    f"{instance_name} seed={seed} method={method} "
                    f"runtime={row['runtime_seconds']:.2f}s"
                )
    summary = summarize(rows)
    write_outputs(rows, summary, args.output_dir)
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
