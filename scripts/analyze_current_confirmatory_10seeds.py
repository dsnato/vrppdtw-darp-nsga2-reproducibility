from __future__ import annotations

import csv
import json
import statistics
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from scripts.analyze_objective_reduction_validation import (
    exact_wilcoxon,
    holm_adjust,
    quartiles,
)
from scripts.compare_alns_reward_modes import normalized_hypervolume


BASE = ROOT / "experiments/final_candidate"
SOURCES = (
    BASE / "current_budget_ladder/combined_3seed_analysis/runs.csv",
    BASE / "current_confirmatory_10seeds/additional_7seeds/runs.csv",
)
OUTPUT = BASE / "current_confirmatory_10seeds/combined_analysis"
INSTANCES = ("a2-16", "a3-24", "a4-32", "b2-16", "b3-24", "b4-32")
METHODS = ("baseline_5obj", "constraint_2obj")
SEEDS = tuple(range(15101, 15111))
BKS = {
    "a2-16": 294.25,
    "a3-24": 344.83,
    "a4-32": 485.50,
    "b2-16": 309.41,
    "b3-24": 394.51,
    "b4-32": 494.82,
}


def load_rows() -> list[dict]:
    rows = []
    for source in SOURCES:
        with source.open(encoding="utf-8", newline="") as handle:
            rows.extend(csv.DictReader(handle))
    return rows


def main() -> None:
    rows = load_rows()
    expected = {
        (instance, method, seed)
        for instance in INSTANCES
        for method in METHODS
        for seed in SEEDS
    }
    keys = [(row["instance"], row["method"], int(row["seed"])) for row in rows]
    if len(keys) != len(set(keys)) or set(keys) != expected:
        raise RuntimeError("Dados nao formam o fatorial 6 x 2 x 10")
    if not all(
        row["feasible"].lower() == "true"
        and int(row["evaluations"]) == int(row["evaluation_budget"]) == 100
        for row in rows
    ):
        raise RuntimeError("Viabilidade ou orcamento inconsistente")

    analyses = []
    bks_rows = []
    for instance in INSTANCES:
        group = [row for row in rows if row["instance"] == instance]
        paired = {
            method: {int(row["seed"]): row for row in group if row["method"] == method}
            for method in METHODS
        }
        hv = {method: {} for method in METHODS}
        for seed in SEEDS:
            points = {}
            bounds = []
            for method in METHODS:
                points[method] = [
                    tuple(map(float, point))
                    for point in json.loads(
                        paired[method][seed]["feasible_archive_points"]
                    )
                ]
                bounds.extend(points[method])
            for method in METHODS:
                hv[method][seed] = normalized_hypervolume(points[method], bounds)

        metric_values = {
            "distance": {
                method: [
                    float(paired[method][seed]["best_distance"])
                    for seed in SEEDS
                ]
                for method in METHODS
            },
            "qos": {
                method: [
                    float(
                        paired[method][seed]["best_passenger_inconvenience"]
                    )
                    for seed in SEEDS
                ]
                for method in METHODS
            },
            "runtime": {
                method: [
                    float(paired[method][seed]["runtime_seconds"])
                    for seed in SEEDS
                ]
                for method in METHODS
            },
            "hypervolume": {
                method: [hv[method][seed] for seed in SEEDS]
                for method in METHODS
            },
        }
        for metric, values in metric_values.items():
            baseline = values[METHODS[0]]
            candidate = values[METHODS[1]]
            differences = (
                [right - left for left, right in zip(baseline, candidate)]
                if metric == "hypervolume"
                else [left - right for left, right in zip(baseline, candidate)]
            )
            test = exact_wilcoxon(differences)
            bq1, bq3 = quartiles(baseline)
            cq1, cq3 = quartiles(candidate)
            analyses.append(
                {
                    "instance": instance,
                    "metric": metric,
                    "pairs": len(SEEDS),
                    "baseline_median": statistics.median(baseline),
                    "baseline_q1": bq1,
                    "baseline_q3": bq3,
                    "candidate_median": statistics.median(candidate),
                    "candidate_q1": cq1,
                    "candidate_q3": cq3,
                    "wins": sum(value > 1e-12 for value in differences),
                    "ties": sum(abs(value) <= 1e-12 for value in differences),
                    "losses": sum(value < -1e-12 for value in differences),
                    **test,
                }
            )
        baseline_best = min(metric_values["distance"][METHODS[0]])
        candidate_best = min(metric_values["distance"][METHODS[1]])
        bks_rows.append(
            {
                "instance": instance,
                "bks": BKS[instance],
                "baseline_best": baseline_best,
                "baseline_gap": 100 * (baseline_best - BKS[instance]) / BKS[instance],
                "candidate_best": candidate_best,
                "candidate_gap": 100 * (candidate_best - BKS[instance]) / BKS[instance],
            }
        )

    holm_adjust(analyses)
    OUTPUT.mkdir(parents=True, exist_ok=True)
    with (OUTPUT / "runs.csv").open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    with (OUTPUT / "statistics.csv").open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(analyses[0]))
        writer.writeheader()
        writer.writerows(analyses)
    (OUTPUT / "statistics.json").write_text(
        json.dumps({"analyses": analyses, "bks": bks_rows}, indent=2),
        encoding="utf-8",
    )
    lines = [
        f"# Analise confirmatoria: {len(SEEDS)} sementes",
        "",
        f"Todas as {len(rows)} execucoes foram viaveis e consumiram exatamente 100 avaliacoes.",
        "",
        "| Instancia | Metrica | Baseline mediana | Candidato mediana | V/E/D | p | p-Holm | Efeito |",
        "|---|---|---:|---:|---:|---:|---:|---:|",
    ]
    for item in analyses:
        lines.append(
            f"| {item['instance']} | {item['metric']} | "
            f"{item['baseline_median']:.4f} | {item['candidate_median']:.4f} | "
            f"{item['wins']}/{item['ties']}/{item['losses']} | "
            f"{item['p_value']:.3e} | {item['p_holm']:.3e} | "
            f"{item['rank_biserial']:+.3f} |"
        )
    lines += [
        "",
        "## Comparacao com BKS",
        "",
        "| Instancia | BKS | Melhor baseline | Gap baseline | Melhor candidato | Gap candidato |",
        "|---|---:|---:|---:|---:|---:|",
    ]
    for item in bks_rows:
        lines.append(
            f"| {item['instance']} | {item['bks']:.2f} | "
            f"{item['baseline_best']:.2f} | {item['baseline_gap']:.2f}% | "
            f"{item['candidate_best']:.2f} | {item['candidate_gap']:.2f}% |"
        )
    significant = [
        item for item in analyses if item["p_holm"] < 0.05
    ]
    lines += [
        "",
        "## Leitura",
        "",
        f"Comparacoes significativas apos Holm: {len(significant)}/{len(analyses)}.",
        (
            "Esta e a bateria confirmatoria final pre-registrada."
            if len(SEEDS) == 30
            else "Esta e uma analise intermediaria pre-registrada; a bateria de 30 sementes permanece necessaria."
        ),
    ]
    (OUTPUT / "STATISTICAL_REPORT.md").write_text("\n".join(lines), encoding="utf-8")
    print(json.dumps({"rows": len(rows), "significant": len(significant)}, indent=2))


if __name__ == "__main__":
    main()
