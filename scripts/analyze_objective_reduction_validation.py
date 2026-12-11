from __future__ import annotations

import csv
import itertools
import json
import math
import statistics
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
EXP = ROOT / "experiments/final_candidate"

SOURCES = {
    "a4-32": {
        "baseline": [
            EXP / "objective_reduction_validation/a4-32_baseline/runs.csv",
            EXP / "objective_reduction_validation/a4-32_additional_7seeds/runs.csv",
        ],
        "constraint": [
            EXP / "lean_reserved_validation_3seeds/a4-32/runs.csv",
            EXP / "objective_reduction_validation/a4-32_additional_7seeds/runs.csv",
        ],
    },
    "b4-32": {
        "baseline": [
            EXP / "objective_reduction_validation/b4-32_baseline/runs.csv",
            EXP / "objective_reduction_validation/b4-32_additional_7seeds/runs.csv",
        ],
        "constraint": [
            EXP / "lean_reserved_validation_3seeds/b4-32/runs.csv",
            EXP / "objective_reduction_validation/b4-32_additional_7seeds/runs.csv",
        ],
    },
}


def load_method(paths: list[Path], method: str) -> dict[int, dict]:
    rows = {}
    for path in paths:
        with path.open(newline="", encoding="utf-8") as handle:
            for row in csv.DictReader(handle):
                if row["method"] == method:
                    rows[int(row["seed"])] = row
    return rows


def average_ranks(values: list[float]) -> list[float]:
    order = sorted(range(len(values)), key=values.__getitem__)
    ranks = [0.0] * len(values)
    start = 0
    while start < len(order):
        end = start + 1
        while end < len(order) and math.isclose(
            values[order[end]], values[order[start]], rel_tol=0.0, abs_tol=1e-12
        ):
            end += 1
        rank = ((start + 1) + end) / 2.0
        for position in range(start, end):
            ranks[order[position]] = rank
        start = end
    return ranks


def exact_wilcoxon(differences: list[float]) -> dict:
    nonzero = [value for value in differences if not math.isclose(value, 0.0, abs_tol=1e-12)]
    if not nonzero:
        return {"n": 0, "w_plus": 0.0, "w_minus": 0.0, "p_value": 1.0, "rank_biserial": 0.0}
    ranks = average_ranks([abs(value) for value in nonzero])
    w_plus = sum(rank for rank, value in zip(ranks, nonzero) if value > 0)
    total = sum(ranks)
    # Average ranks are integer or half-integer. Scaling by two permits an
    # exact subset-sum distribution without enumerating all 2**n assignments.
    scaled_ranks = [int(round(2.0 * rank)) for rank in ranks]
    scaled_total = sum(scaled_ranks)
    scaled_observed = abs(int(round(2.0 * w_plus)) * 2 - scaled_total)
    distribution = {0: 1}
    for rank in scaled_ranks:
        updated = dict(distribution)
        for subtotal, count in distribution.items():
            updated[subtotal + rank] = updated.get(subtotal + rank, 0) + count
        distribution = updated
    extreme = sum(
        count
        for subtotal, count in distribution.items()
        if abs(2 * subtotal - scaled_total) >= scaled_observed
    )
    assignments = 2 ** len(ranks)
    w_minus = total - w_plus
    return {
        "n": len(nonzero),
        "w_plus": w_plus,
        "w_minus": w_minus,
        "p_value": extreme / assignments,
        "rank_biserial": (w_plus - w_minus) / total,
    }


def quartiles(values: list[float]) -> tuple[float, float]:
    cuts = statistics.quantiles(values, n=4, method="inclusive")
    return cuts[0], cuts[2]


def holm_adjust(results: list[dict]) -> None:
    ordered = sorted(enumerate(results), key=lambda item: item[1]["p_value"])
    running = 0.0
    count = len(ordered)
    for rank, (index, result) in enumerate(ordered):
        adjusted = min(1.0, (count - rank) * result["p_value"])
        running = max(running, adjusted)
        results[index]["p_holm"] = running


def main() -> None:
    output = EXP / "objective_reduction_validation/combined_10seeds"
    output.mkdir(parents=True, exist_ok=True)
    analyses = []
    combined_rows = []
    for instance, source in SOURCES.items():
        baseline = load_method(source["baseline"], "baseline_5obj")
        constraint = load_method(source["constraint"], "constraint_2obj")
        seeds = sorted(set(baseline) & set(constraint))
        if len(seeds) != 10:
            raise ValueError(f"{instance}: esperadas 10 sementes pareadas, obtidas {len(seeds)}")
        for metric, column in (
            ("distance", "best_distance"),
            ("qos", "best_passenger_inconvenience"),
        ):
            left = [float(baseline[seed][column]) for seed in seeds]
            right = [float(constraint[seed][column]) for seed in seeds]
            # Positive difference means the 2D method is smaller/better.
            differences = [a - b for a, b in zip(left, right)]
            test = exact_wilcoxon(differences)
            bq1, bq3 = quartiles(left)
            cq1, cq3 = quartiles(right)
            analyses.append(
                {
                    "instance": instance,
                    "metric": metric,
                    "pairs": len(seeds),
                    "baseline_median": statistics.median(left),
                    "baseline_q1": bq1,
                    "baseline_q3": bq3,
                    "constraint_median": statistics.median(right),
                    "constraint_q1": cq1,
                    "constraint_q3": cq3,
                    "wins": sum(value > 1e-12 for value in differences),
                    "ties": sum(abs(value) <= 1e-12 for value in differences),
                    "losses": sum(value < -1e-12 for value in differences),
                    **test,
                }
            )
        for seed in seeds:
            combined_rows.extend((baseline[seed], constraint[seed]))

    holm_adjust(analyses)
    with (output / "combined_runs.csv").open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(combined_rows[0]))
        writer.writeheader()
        writer.writerows(combined_rows)
    (output / "statistics.json").write_text(
        json.dumps(analyses, indent=2), encoding="utf-8"
    )
    lines = [
        "# Validacao da reducao objetiva com 10 sementes",
        "",
        "Teste de Wilcoxon pareado exato, bicaudal, com postos medios para empates e correcao de Holm em quatro testes.",
        "",
        "| Instancia | Metrica | Baseline mediana [Q1; Q3] | 2D mediana [Q1; Q3] | V/E/D | p | p-Holm | r bisserial |",
        "|---|---|---:|---:|---:|---:|---:|---:|",
    ]
    for row in analyses:
        lines.append(
            f"| {row['instance']} | {row['metric']} | "
            f"{row['baseline_median']:.4f} [{row['baseline_q1']:.4f}; {row['baseline_q3']:.4f}] | "
            f"{row['constraint_median']:.4f} [{row['constraint_q1']:.4f}; {row['constraint_q3']:.4f}] | "
            f"{row['wins']}/{row['ties']}/{row['losses']} | {row['p_value']:.6f} | "
            f"{row['p_holm']:.6f} | {row['rank_biserial']:+.3f} |"
        )
    lines += [
        "",
        "V/E/D = vitorias, empates e derrotas da formulacao 2D. Valor positivo de r favorece a formulacao 2D.",
    ]
    report = "\n".join(lines)
    (output / "STATISTICAL_REPORT.md").write_text(report, encoding="utf-8")
    print(report)


if __name__ == "__main__":
    main()
