from __future__ import annotations

import argparse
import csv
import json
import math
import shutil
import statistics
import sys
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Iterable

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from decodificador_v3 import _construir_rota
from nsga2_constraint_surrogate import NSGA2ConstraintSurrogate
from nsga2_v6_advanced import NSGA2Advanced, salvar_results_advanced
from src.instance_readers.cordeau_reader import read_cordeau_instance


METHODS = {
    "baseline_nsga2": {
        "solver": "advanced",
        "description": "NSGA-II multiobjective baseline without local search, ALNS, or surrogate.",
        "local_search": 0.0,
        "alns": 0.0,
        "ppdd": 0.0,
        "pd_pattern_max_k": 2,
        "surrogate_filter": None,
    },
    "constraint_only": {
        "solver": "constraint",
        "description": "Two-objective constraint-domination NSGA-II without local search, ALNS, or surrogate filtering.",
        "local_search": 0.0,
        "alns": 0.0,
        "ppdd": 0.0,
        "pd_pattern_max_k": 2,
        "surrogate_filter": 0.0,
    },
    "constraint_lite_search": {
        "solver": "constraint",
        "description": "Constraint-domination NSGA-II with light local search and ALNS intensification.",
        "local_search": 0.05,
        "alns": 0.02,
        "ppdd": 0.0,
        "pd_pattern_max_k": 2,
        "surrogate_filter": 0.0,
    },
    "constraint_ppdd_search": {
        "solver": "constraint",
        "description": "Constraint-domination NSGA-II with official PPDD route-rearrangement intensification.",
        "local_search": 0.05,
        "alns": 0.02,
        "ppdd": 0.25,
        "pd_pattern_max_k": 2,
        "surrogate_filter": 0.0,
    },
    "constraint_kpd3_search": {
        "solver": "constraint",
        "description": "Constraint-domination NSGA-II with official k-PD route-rearrangement intensification up to PPPDDD.",
        "local_search": 0.05,
        "alns": 0.02,
        "ppdd": 0.25,
        "pd_pattern_max_k": 3,
        "surrogate_filter": 0.0,
    },
    "constraint_kpd4_search": {
        "solver": "constraint",
        "description": "Constraint-domination NSGA-II with official k-PD route-rearrangement intensification up to PPPPDDDD.",
        "local_search": 0.05,
        "alns": 0.02,
        "ppdd": 0.25,
        "pd_pattern_max_k": 4,
        "surrogate_filter": 0.0,
    },
    "surrogate_r250": {
        "solver": "constraint",
        "description": "Constraint-domination NSGA-II with local search, ALNS, and surrogate filtering rate 0.25.",
        "local_search": 0.12,
        "alns": 0.06,
        "ppdd": 0.0,
        "pd_pattern_max_k": 2,
        "surrogate_filter": 0.25,
    },
}

COLORS = [
    "#1f77b4",
    "#d62728",
    "#2ca02c",
    "#9467bd",
    "#ff7f0e",
    "#17becf",
    "#8c564b",
    "#e377c2",
]


@dataclass(frozen=True)
class Budget:
    name: str
    pop_size: int
    generations: int


def parse_budget(raw: str) -> Budget:
    parts = raw.split(":")
    if len(parts) != 3:
        raise argparse.ArgumentTypeError("Use name:pop_size:generations, e.g. small:20:30")
    name, pop_size, generations = parts
    return Budget(name=name, pop_size=int(pop_size), generations=int(generations))


def ensure_dir(path: Path) -> None:
    path.mkdir(parents=True, exist_ok=True)


def load_json(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def write_json(path: Path, payload: dict) -> None:
    ensure_dir(path.parent)
    path.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")


def finite(value: float, default: float = 0.0) -> float:
    try:
        value = float(value)
    except (TypeError, ValueError):
        return default
    return value if math.isfinite(value) else default


def best_solution(result: dict) -> dict:
    pareto = list(result.get("pareto_front", []))
    feasible = [item for item in pareto if item.get("viavel")]
    candidates = feasible or pareto
    if not candidates:
        return {}
    return min(candidates, key=lambda item: (finite(item.get("violacoes"), math.inf), finite(item.get("distancia"), math.inf)))


def run_output_paths(output_dir: Path, instance_stem: str, method: str, budget: Budget, seed: int) -> tuple[Path, Path, Path]:
    run_dir = output_dir / "runs" / instance_stem / budget.name / method
    return run_dir, run_dir / f"seed_{seed}_results.json", run_dir / f"seed_{seed}_execution_log.json"


def build_solver(instance, instance_path: Path, method_name: str, budget: Budget, seed: int, args):
    method = METHODS[method_name]
    common = {
        "pop_size": budget.pop_size,
        "generations": budget.generations,
        "instance_path": str(instance_path),
        "seed": seed,
        "prob_local_search": method["local_search"],
        "prob_alns": method["alns"],
        "prob_ppdd": method.get("ppdd", 0.0),
        "ppdd_attempts": args.ppdd_attempts,
        "pd_pattern_max_k": method.get("pd_pattern_max_k", 2),
        "local_search_attempts": args.local_search_attempts,
        "max_archive_size": args.max_archive_size,
    }
    if method["solver"] == "advanced":
        return NSGA2Advanced(instance, **common)

    return NSGA2ConstraintSurrogate(
        instance,
        **common,
        surrogate_min_samples=max(10, budget.pop_size // 2),
        surrogate_filter_rate=float(method["surrogate_filter"] or 0.0),
        surrogate_random_audit=1.0 if float(method["surrogate_filter"] or 0.0) == 0.0 else 0.20,
        surrogate_prefilter_refinement=True,
        surrogate_refinement_audit=0.10,
        surrogate_prefilter_min_confidence=0.45,
        surrogate_prefilter_start_ratio=0.50,
        surrogate_prefilter_max_skips_per_gen=max(1, budget.pop_size // 5),
    )


def row_from_result(instance_path: Path, method: str, budget: Budget, seed: int, result: dict, runtime_seconds: float = 0.0) -> dict:
    best = best_solution(result)
    metadata = result.get("metadata", {})
    execution = metadata.get("execution_metadata", {})
    instance_meta = metadata.get("instance_metadata", {})
    surrogate = execution.get("surrogate", {}) if isinstance(execution, dict) else {}
    return {
        "instance": instance_path.stem,
        "method": method,
        "budget": budget.name,
        "pop_size": budget.pop_size,
        "generations": budget.generations,
        "seed": seed,
        "feasible": bool(best.get("viavel", False)),
        "distance_km": finite(best.get("distancia"), math.inf),
        "total_time_min": finite(best.get("tempo_total"), math.inf),
        "waiting_time_min": finite(best.get("tempo_espera"), math.inf),
        "routes": int(best.get("num_rotas", 0) or 0),
        "violations": finite(best.get("violacoes"), math.inf),
        "weighted_violations": finite(best.get("violacoes_ponderadas"), math.inf),
        "pareto_size": len(result.get("pareto_front", [])),
        "feasible_pareto": int(metadata.get("viaveis_count", 0) or 0),
        "evaluations": int(execution.get("evaluations", 0) or 0),
        "ppdd_attempted": int(execution.get("ppdd_attempted", 0) or 0),
        "ppdd_evaluated_candidates": int(execution.get("ppdd_evaluated_candidates", 0) or 0),
        "ppdd_feasible_candidates": int(execution.get("ppdd_feasible_candidates", 0) or 0),
        "ppdd_improvements": int(execution.get("ppdd_improvements", 0) or 0),
        "kpd_attempted_by_pattern": json.dumps(execution.get("kpd_attempted_by_pattern", {}), sort_keys=True),
        "kpd_evaluated_by_pattern": json.dumps(execution.get("kpd_evaluated_by_pattern", {}), sort_keys=True),
        "kpd_feasible_by_pattern": json.dumps(execution.get("kpd_feasible_by_pattern", {}), sort_keys=True),
        "kpd_improvements_by_pattern": json.dumps(execution.get("kpd_improvements_by_pattern", {}), sort_keys=True),
        "saved_evaluations": int(surrogate.get("saved_evaluations", 0) or 0),
        "runtime_seconds": finite(execution.get("runtime_seconds", runtime_seconds), runtime_seconds),
        "fallback_used": bool(instance_meta.get("fallback_used", False)),
        "result_path": "",
        "log_path": "",
    }


def run_once(instance_path: Path, method: str, budget: Budget, seed: int, output_dir: Path, args) -> dict:
    run_dir, result_path, log_path = run_output_paths(output_dir, instance_path.stem, method, budget, seed)
    if args.resume and result_path.exists() and log_path.exists():
        result = load_json(result_path)
        row = row_from_result(instance_path, method, budget, seed, result)
        row["result_path"] = str(result_path)
        row["log_path"] = str(log_path)
        print(f"[SKIP] {budget.name} {method} seed={seed}")
        return row
    if args.collect_only:
        if not result_path.exists() or not log_path.exists():
            print(f"[MISS] {budget.name} {method} seed={seed}")
            return {}
        result = load_json(result_path)
        row = row_from_result(instance_path, method, budget, seed, result)
        row["result_path"] = str(result_path)
        row["log_path"] = str(log_path)
        return row

    instance = read_cordeau_instance(instance_path)
    if instance.metadata.get("fallback_used"):
        print("[WARN] Matrix fallback was used; review matrix before using article evidence.")
    started = time.perf_counter()
    solver = build_solver(instance, instance_path, method, budget, seed, args)
    pareto = solver.evoluir()
    runtime = round(time.perf_counter() - started, 4)
    ensure_dir(run_dir)
    result = salvar_results_advanced(
        pareto,
        solver.historico,
        instance,
        output_path=result_path,
        external_archive=solver.elite_archive,
        execution_metadata={
            "method": method,
            "budget": budget.name,
            "description": METHODS[method]["description"],
            "seed": seed,
            "evaluations": solver.avaliacoes,
            "runtime_seconds": runtime,
            "surrogate": solver.surrogate.error_summary() if hasattr(solver, "surrogate") else {},
            "surrogate_filtered": getattr(solver, "surrogate_filtered", 0),
            "surrogate_refinement_filtered": getattr(solver, "surrogate_refinement_filtered", 0),
            "surrogate_final_filtered": getattr(solver, "surrogate_final_filtered", 0),
            "surrogate_refinements_skipped": getattr(solver, "surrogate_refinements_skipped", 0),
            "local_search_improvements": getattr(solver, "local_search_improvements", 0),
            "alns_improvements": getattr(solver, "alns_improvements", 0),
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
    solver.salvar_execution_log(log_path)
    row = row_from_result(instance_path, method, budget, seed, result, runtime)
    row["result_path"] = str(result_path)
    row["log_path"] = str(log_path)
    return row


def write_csv(path: Path, rows: list[dict]) -> None:
    ensure_dir(path.parent)
    if not rows:
        path.write_text("", encoding="utf-8")
        return
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def summarize(rows: list[dict]) -> list[dict]:
    grouped: dict[tuple[str, str], list[dict]] = {}
    for row in rows:
        grouped.setdefault((row["method"], row["budget"]), []).append(row)
    summary = []
    for (method, budget), items in sorted(grouped.items()):
        line = {
            "method": method,
            "budget": budget,
            "runs": len(items),
            "feasible_rate": sum(1 for row in items if row["feasible"]) / len(items),
        }
        for metric in ["distance_km", "total_time_min", "waiting_time_min", "violations", "runtime_seconds", "evaluations", "pareto_size"]:
            values = [finite(row[metric]) for row in items if math.isfinite(finite(row[metric]))]
            if values:
                line[f"{metric}_mean"] = statistics.fmean(values)
                line[f"{metric}_median"] = statistics.median(values)
                line[f"{metric}_min"] = min(values)
                line[f"{metric}_max"] = max(values)
                line[f"{metric}_stdev"] = statistics.pstdev(values) if len(values) > 1 else 0.0
        summary.append(line)
    return summary


def svg_document(width: int, height: int, body: str) -> str:
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}">\n'
        '<rect width="100%" height="100%" fill="#ffffff"/>\n'
        '<style>'
        'text{font-family:Arial,Helvetica,sans-serif;font-size:17px;fill:#1f2933}'
        '.title{font-size:26px;font-weight:700}.subtitle{font-size:17px;fill:#52606d}'
        '.axis{stroke:#1f2933;stroke-width:1.6}.grid{stroke:#d9e2ec;stroke-width:1}'
        '.label{font-size:16px;fill:#52606d}.small{font-size:14px;fill:#616e7c}'
        '.legend{font-size:15px;fill:#1f2933}.note{font-size:15px;fill:#52606d}'
        '</style>\n'
        f"{body}\n</svg>\n"
    )


def write_svg(path: Path, width: int, height: int, body: str) -> None:
    ensure_dir(path.parent)
    path.write_text(svg_document(width, height, body), encoding="utf-8")


def scale(value: float, src_min: float, src_max: float, dst_min: float, dst_max: float) -> float:
    if abs(src_max - src_min) < 1e-12:
        return (dst_min + dst_max) / 2
    return dst_min + (value - src_min) * (dst_max - dst_min) / (src_max - src_min)


def ticks(min_value: float, max_value: float, count: int = 5) -> Iterable[float]:
    if abs(max_value - min_value) < 1e-12:
        yield min_value
        return
    for idx in range(count):
        yield min_value + (max_value - min_value) * idx / (count - 1)


def draw_axes(x0: int, y0: int, x1: int, y1: int, x_label: str, y_label: str, x_min: float, x_max: float, y_min: float, y_max: float) -> list[str]:
    parts = [
        f'<line class="axis" x1="{x0}" y1="{y1}" x2="{x1}" y2="{y1}"/>',
        f'<line class="axis" x1="{x0}" y1="{y1}" x2="{x0}" y2="{y0}"/>',
        f'<text x="{(x0+x1)/2}" y="{y1+44}" text-anchor="middle">{x_label}</text>',
        f'<text x="{x0-54}" y="{(y0+y1)/2}" text-anchor="middle" transform="rotate(-90 {x0-54} {(y0+y1)/2})">{y_label}</text>',
    ]
    for value in ticks(x_min, x_max):
        x = scale(value, x_min, x_max, x0, x1)
        parts.append(f'<line class="grid" x1="{x}" y1="{y0}" x2="{x}" y2="{y1}"/>')
        parts.append(f'<text class="small" x="{x}" y="{y1+22}" text-anchor="middle">{value:.1f}</text>')
    for value in ticks(y_min, y_max):
        y = scale(value, y_min, y_max, y1, y0)
        parts.append(f'<line class="grid" x1="{x0}" y1="{y}" x2="{x1}" y2="{y}"/>')
        parts.append(f'<text class="small" x="{x0-10}" y="{y+5}" text-anchor="end">{value:.1f}</text>')
    return parts


def result_rows(rows: list[dict]) -> list[dict]:
    return [row for row in rows if row.get("result_path") and Path(row["result_path"]).exists()]


def select_global_best(rows: list[dict]) -> tuple[dict, dict]:
    candidates = [row for row in result_rows(rows) if row["feasible"]]
    candidates = candidates or result_rows(rows)
    if not candidates:
        return {}, {}
    row = min(candidates, key=lambda item: (finite(item["violations"]), finite(item["distance_km"])))
    return row, best_solution(load_json(Path(row["result_path"])))


def center_name_lookup(instance_path: Path) -> dict[int, str]:
    metadata_path = instance_path.with_name(f"{instance_path.stem}_metadata.json")
    if not metadata_path.exists():
        return {}
    metadata = load_json(metadata_path)
    lookup = {}
    for node_id, item in metadata.get("node_to_campus_center", {}).items():
        if isinstance(item, dict):
            lookup[int(node_id)] = item.get("name", f"Node {node_id}")
    return lookup


def graph_routes(instance_path: Path, rows: list[dict], output: Path) -> None:
    inst = read_cordeau_instance(instance_path)
    best_row, best = select_global_best(rows)
    width, height = 1200, 820
    body = [
        f'<text class="title" x="40" y="42">Melhor rota encontrada - {instance_path.stem}</text>',
        f'<text class="subtitle" x="40" y="64">Metodo={best_row.get("method", "-")} | orcamento={best_row.get("budget", "-")} | seed={best_row.get("seed", "-")} | distancia={best_row.get("distance_km", 0):.4f} km | tempo={best_row.get("total_time_min", 0):.2f} min</text>',
    ]
    if not best:
        write_svg(output, width, height, "\n".join(body))
        return
    nodes = inst.nodes
    names = center_name_lookup(instance_path)
    xs = [node.x for node in nodes.values()]
    ys = [node.y for node in nodes.values()]
    x_min, x_max = min(xs), max(xs)
    y_min, y_max = min(ys), max(ys)
    px = lambda x: scale(x, x_min, x_max, 90, 860)
    py = lambda y: scale(y, y_min, y_max, 640, 100)

    for idx, route in enumerate(best.get("rotas", [])):
        coords = []
        for node_id in route:
            node = nodes[int(node_id)]
            coords.append(f"{px(node.x)},{py(node.y)}")
        color = COLORS[idx % len(COLORS)]
        body.append(f'<polyline points="{" ".join(coords)}" fill="none" stroke="{color}" stroke-width="4" stroke-opacity="0.78"/>')
        body.append(f'<text class="legend" x="910" y="{120+idx*28}" fill="{color}">Veículo {idx+1}: {len(route)} nós</text>')

    for node_id, node in nodes.items():
        if inst.eh_depot(node_id):
            color, radius = "#111827", 9
        elif inst.eh_coleta(node_id):
            color, radius = "#16a34a", 6
        else:
            color, radius = "#dc2626", 6
        x, y = px(node.x), py(node.y)
        body.append(f'<circle cx="{x}" cy="{y}" r="{radius+1}" fill="{color}" stroke="#ffffff" stroke-width="2"/>')
        body.append(f'<text class="small" x="{x+10}" y="{y-10}">{node_id}</text>')
    body.append('<text class="note" x="90" y="710">Preto: depósito | Verde: coleta | Vermelho: entrega | Coordenadas UFRPE; custo usa matriz real em km/min.</text>')
    body.append('<text class="note" x="90" y="736">Rótulos numéricos reduzem sobreposição; nomes completos dos pontos ficam no metadado da instância.</text>')
    write_svg(output, width, height, "\n".join(body))


def grouped_values(rows: list[dict], metric: str) -> dict[tuple[str, str], list[float]]:
    grouped: dict[tuple[str, str], list[float]] = {}
    for row in rows:
        if math.isfinite(finite(row.get(metric), math.inf)):
            grouped.setdefault((row["method"], row["budget"]), []).append(finite(row[metric]))
    return grouped


def graph_box_metric(rows: list[dict], metric: str, title: str, y_label: str, output: Path) -> None:
    grouped = grouped_values(rows, metric)
    labels = sorted(grouped)
    width, height = 1180, 720
    x0, y0, x1, y1 = 90, 80, 1080, 570
    all_vals = [value for values in grouped.values() for value in values]
    if not all_vals:
        write_svg(output, width, height, f'<text class="title" x="40" y="42">{title}</text>')
        return
    v_min, v_max = min(all_vals), max(all_vals)
    if v_min == v_max:
        v_min -= 1
        v_max += 1
    body = [f'<text class="title" x="40" y="42">{title}</text>']
    body.extend(draw_axes(x0, y0, x1, y1, "Método / orçamento", y_label, 0, len(labels) + 1, v_min, v_max))
    for idx, label in enumerate(labels, start=1):
        values = sorted(grouped[label])
        q2 = statistics.median(values)
        mid = len(values) // 2
        q1 = statistics.median(values[:mid] or values)
        q3 = statistics.median(values[-mid:] if mid else values)
        mn, mx = min(values), max(values)
        x = scale(idx, 0, len(labels) + 1, x0, x1)
        y_mn, y_q1, y_q2, y_q3, y_mx = [scale(v, v_min, v_max, y1, y0) for v in (mn, q1, q2, q3, mx)]
        color = COLORS[(idx - 1) % len(COLORS)]
        body.extend([
            f'<line x1="{x}" y1="{y_mn}" x2="{x}" y2="{y_mx}" stroke="#475569" stroke-width="2"/>',
            f'<rect x="{x-28}" y="{min(y_q1,y_q3)}" width="56" height="{max(2, abs(y_q3-y_q1))}" fill="{color}" fill-opacity="0.28" stroke="{color}" stroke-width="2"/>',
            f'<line x1="{x-28}" y1="{y_q2}" x2="{x+28}" y2="{y_q2}" stroke="#111827" stroke-width="2"/>',
            f'<text class="small" x="{x}" y="{y1+32}" text-anchor="middle" transform="rotate(35 {x} {y1+32})">{label[0]}</text>',
            f'<text class="small" x="{x}" y="{y1+48}" text-anchor="middle" transform="rotate(35 {x} {y1+48})">{label[1]}</text>',
        ])
    write_svg(output, width, height, "\n".join(body))


def graph_feasibility(rows: list[dict], output: Path) -> None:
    grouped: dict[tuple[str, str], list[dict]] = {}
    for row in rows:
        grouped.setdefault((row["method"], row["budget"]), []).append(row)
    labels = sorted(grouped)
    width, height = 1160, 650
    x0, y0, x1, y1 = 90, 80, 1070, 510
    body = ['<text class="title" x="40" y="42">Taxa de viabilidade por método e orçamento</text>']
    body.extend(draw_axes(x0, y0, x1, y1, "Método / orçamento", "Viabilidade (%)", 0, len(labels) + 1, 0, 100))
    for idx, label in enumerate(labels, start=1):
        items = grouped[label]
        pct = 100 * sum(1 for row in items if row["feasible"]) / len(items)
        x = scale(idx, 0, len(labels) + 1, x0, x1)
        y = scale(pct, 0, 100, y1, y0)
        color = COLORS[(idx - 1) % len(COLORS)]
        body.append(f'<rect x="{x-24}" y="{y}" width="48" height="{y1-y}" fill="{color}" fill-opacity="0.78"/>')
        body.append(f'<text class="small" x="{x}" y="{y-8}" text-anchor="middle">{pct:.0f}%</text>')
        body.append(f'<text class="small" x="{x}" y="{y1+30}" text-anchor="middle" transform="rotate(35 {x} {y1+30})">{label[0]}</text>')
        body.append(f'<text class="small" x="{x}" y="{y1+46}" text-anchor="middle" transform="rotate(35 {x} {y1+46})">{label[1]}</text>')
    write_svg(output, width, height, "\n".join(body))


def log_series(rows: list[dict], objective: str) -> dict[tuple[str, str], list[list[float]]]:
    series: dict[tuple[str, str], list[list[float]]] = {}
    for row in result_rows(rows):
        log_path = Path(row["log_path"])
        if not log_path.exists():
            continue
        log = load_json(log_path)
        values = []
        for gen in log.get("generations", []):
            best = gen.get("best_individual", {}).get("objectives", {})
            values.append(finite(best.get(objective), math.inf))
        if values:
            series.setdefault((row["method"], row["budget"]), []).append(values)
    return series


def graph_convergence(rows: list[dict], objective: str, title: str, y_label: str, output: Path) -> None:
    series = log_series(rows, objective)
    width, height = 1050, 690
    x0, y0, x1, y1 = 90, 80, 830, 560
    all_values = [value for runs in series.values() for run in runs for value in run if math.isfinite(value)]
    max_len = max((len(run) for runs in series.values() for run in runs), default=0)
    if not all_values or max_len == 0:
        write_svg(output, width, height, f'<text class="title" x="40" y="42">{title}</text>')
        return
    y_min, y_max = min(all_values), max(all_values)
    if y_min == y_max:
        y_min -= 1
        y_max += 1
    body = [f'<text class="title" x="40" y="42">{title}</text>']
    body.extend(draw_axes(x0, y0, x1, y1, "Geração", y_label, 0, max_len - 1, y_min, y_max))
    for idx, (label, runs) in enumerate(sorted(series.items())):
        color = COLORS[idx % len(COLORS)]
        means = []
        mins = []
        maxs = []
        for gen_idx in range(max_len):
            vals = [run[gen_idx] for run in runs if gen_idx < len(run) and math.isfinite(run[gen_idx])]
            if vals:
                means.append((gen_idx, statistics.fmean(vals)))
                mins.append((gen_idx, min(vals)))
                maxs.append((gen_idx, max(vals)))
        if not means:
            continue
        coords = [f'{scale(g,0,max_len-1,x0,x1)},{scale(v,y_min,y_max,y1,y0)}' for g, v in means]
        body.append(f'<polyline points="{" ".join(coords)}" fill="none" stroke="{color}" stroke-width="2.5"/>')
        body.append(f'<text class="legend" x="860" y="{105+idx*24}" fill="{color}">{label[0]} / {label[1]}</text>')
    write_svg(output, width, height, "\n".join(body))


def graph_pareto(rows: list[dict], x_key: str, y_key: str, title: str, x_label: str, y_label: str, output: Path, feasible_only: bool = False) -> None:
    points = []
    for row in result_rows(rows):
        result = load_json(Path(row["result_path"]))
        for p in result.get("pareto_front", []):
            if feasible_only and not p.get("viavel"):
                continue
            points.append((finite(p.get(x_key)), finite(p.get(y_key)), row["method"], row["budget"], bool(p.get("viavel"))))
    width, height = 1000, 660
    x0, y0, x1, y1 = 90, 80, 800, 540
    if not points:
        write_svg(output, width, height, f'<text class="title" x="40" y="42">{title}</text>')
        return
    xs = [p[0] for p in points]
    ys = [p[1] for p in points]
    x_min, x_max = min(xs), max(xs)
    y_min, y_max = min(ys), max(ys)
    if x_min == x_max:
        x_min -= 1
        x_max += 1
    if y_min == y_max:
        y_min -= 1
        y_max += 1
    body = [f'<text class="title" x="40" y="42">{title}</text>']
    body.extend(draw_axes(x0, y0, x1, y1, x_label, y_label, x_min, x_max, y_min, y_max))
    method_colors = {method: COLORS[idx % len(COLORS)] for idx, method in enumerate(sorted({p[2] for p in points}))}
    for x_val, y_val, method, budget, feasible in points:
        x = scale(x_val, x_min, x_max, x0, x1)
        y = scale(y_val, y_min, y_max, y1, y0)
        color = method_colors[method] if feasible else "#ef4444"
        opacity = "0.82" if feasible else "0.45"
        body.append(f'<circle cx="{x}" cy="{y}" r="5" fill="{color}" fill-opacity="{opacity}"/>')
    for idx, (method, color) in enumerate(method_colors.items()):
        body.append(f'<circle cx="830" cy="{110+idx*20}" r="5" fill="{color}"/><text x="845" y="{114+idx*20}">{method}</text>')
    write_svg(output, width, height, "\n".join(body))


def graph_heatmaps(rows: list[dict], output_dir: Path) -> None:
    methods = sorted({row["method"] for row in rows})
    budgets = sorted({row["budget"] for row in rows})
    seeds = sorted({int(row["seed"]) for row in rows})
    for method in methods:
        subset = [row for row in rows if row["method"] == method and math.isfinite(finite(row["distance_km"], math.inf))]
        if not subset:
            continue
        values = [row["distance_km"] for row in subset]
        v_min, v_max = min(values), max(values)
        width, height = 980, 220 + 44 * len(budgets)
        body = [f'<text class="title" x="40" y="42">Heatmap semente x orcamento - {method}</text>']
        cell_w, cell_h = 60, 34
        x0, y0 = 160, 90
        for s_idx, seed in enumerate(seeds):
            body.append(f'<text class="small" x="{x0+s_idx*cell_w+cell_w/2}" y="{y0-14}" text-anchor="middle">S{seed}</text>')
        for b_idx, budget in enumerate(budgets):
            body.append(f'<text x="40" y="{y0+b_idx*cell_h+22}">{budget}</text>')
            for s_idx, seed in enumerate(seeds):
                match = [row for row in subset if row["budget"] == budget and int(row["seed"]) == seed]
                if not match:
                    fill = "#e5e7eb"
                    text = "-"
                else:
                    value = match[0]["distance_km"]
                    intensity = scale(value, v_min, v_max, 0.15, 0.95)
                    fill = f"rgb({int(30+180*intensity)},{int(144-80*intensity)},{int(255-160*intensity)})"
                    text = f"{value:.1f}"
                x = x0 + s_idx * cell_w
                y = y0 + b_idx * cell_h
                body.append(f'<rect x="{x}" y="{y}" width="{cell_w-2}" height="{cell_h-2}" fill="{fill}" stroke="#ffffff"/>')
                body.append(f'<text class="small" x="{x+cell_w/2}" y="{y+22}" text-anchor="middle">{text}</text>')
        write_svg(output_dir / f"heatmap_distance_{method}.svg", width, height, "\n".join(body))


def graph_tradeoff(rows: list[dict], output: Path) -> None:
    points = [row for row in rows if math.isfinite(finite(row["distance_km"], math.inf)) and math.isfinite(finite(row["runtime_seconds"], math.inf))]
    width, height = 980, 640
    if not points:
        write_svg(output, width, height, '<text class="title" x="40" y="42">Distancia vs tempo computacional</text>')
        return
    x0, y0, x1, y1 = 90, 80, 780, 520
    xs = [row["runtime_seconds"] for row in points]
    ys = [row["distance_km"] for row in points]
    log_xs = [math.log10(max(0.001, value)) for value in xs]
    body = ['<text class="title" x="40" y="42">Trade-off: distância vs tempo computacional</text>']
    body.extend(draw_axes(x0, y0, x1, y1, "log10(Runtime em s)", "Distância (km)", min(log_xs), max(log_xs), min(ys), max(ys)))
    method_colors = {method: COLORS[idx % len(COLORS)] for idx, method in enumerate(sorted({row["method"] for row in points}))}
    for row in points:
        x = scale(math.log10(max(0.001, row["runtime_seconds"])), min(log_xs), max(log_xs), x0, x1)
        y = scale(row["distance_km"], min(ys), max(ys), y1, y0)
        body.append(f'<circle cx="{x}" cy="{y}" r="6" fill="{method_colors[row["method"]]}" fill-opacity="0.7"/>')
    for idx, (method, color) in enumerate(method_colors.items()):
        body.append(f'<circle cx="810" cy="{110+idx*24}" r="6" fill="{color}"/><text class="legend" x="828" y="{115+idx*24}">{method}</text>')
    write_svg(output, width, height, "\n".join(body))


def graph_spatial_route_distribution(instance_path: Path, rows: list[dict], output: Path) -> None:
    """Generate the legacy Figure 10 slot as a spatial route/point map.

    Earlier drafts used ``10_tradeoff_distance_runtime`` for a runtime-distance
    scatter plot. The article now reserves this slot for a spatial visualization
    consistent with the route maps used in the UFRPE section.
    """
    graph_routes(instance_path, rows, output)


def edge_key(a: int, b: int) -> tuple[int, int]:
    return (a, b) if a <= b else (b, a)


def graph_edge_frequency(instance_path: Path, rows: list[dict], output: Path) -> None:
    inst = read_cordeau_instance(instance_path)
    edge_counts: dict[tuple[int, int], int] = {}
    for row in result_rows(rows):
        result = load_json(Path(row["result_path"]))
        best = best_solution(result)
        if not best:
            continue
        for route in best.get("rotas", []):
            for a, b in zip(route, route[1:]):
                edge_counts[edge_key(int(a), int(b))] = edge_counts.get(edge_key(int(a), int(b)), 0) + 1
    width, height = 1000, 740
    body = ['<text class="title" x="40" y="42">Frequencia de arestas nas melhores rotas</text>']
    if not edge_counts:
        write_svg(output, width, height, "\n".join(body))
        return
    nodes = inst.nodes
    xs = [node.x for node in nodes.values()]
    ys = [node.y for node in nodes.values()]
    px = lambda x: scale(x, min(xs), max(xs), 90, 820)
    py = lambda y: scale(y, min(ys), max(ys), 620, 100)
    max_count = max(edge_counts.values())
    for (a, b), count in edge_counts.items():
        na, nb = nodes[a], nodes[b]
        width_line = 1 + 7 * count / max_count
        body.append(f'<line x1="{px(na.x)}" y1="{py(na.y)}" x2="{px(nb.x)}" y2="{py(nb.y)}" stroke="#2563eb" stroke-width="{width_line:.2f}" stroke-opacity="0.32"/>')
    for node_id, node in nodes.items():
        color = "#111827" if inst.eh_depot(node_id) else ("#16a34a" if inst.eh_coleta(node_id) else "#dc2626")
        body.append(f'<circle cx="{px(node.x)}" cy="{py(node.y)}" r="6" fill="{color}" stroke="#ffffff"/>')
        body.append(f'<text class="small" x="{px(node.x)+8}" y="{py(node.y)-8}">{node_id}</text>')
    body.append(f'<text x="90" y="690">Linha mais grossa = aresta mais recorrente entre melhores solucoes ({len(result_rows(rows))} execucoes).</text>')
    write_svg(output, width, height, "\n".join(body))


def graph_gantt(instance_path: Path, rows: list[dict], output: Path) -> None:
    inst = read_cordeau_instance(instance_path)
    best_row, best = select_global_best(rows)
    width, height = 1120, 520
    body = [
        f'<text class="title" x="40" y="42">Linha do tempo da melhor rota - {instance_path.stem}</text>',
        f'<text class="subtitle" x="40" y="64">Metodo={best_row.get("method", "-")} | orcamento={best_row.get("budget", "-")} | seed={best_row.get("seed", "-")}</text>',
    ]
    if not best:
        write_svg(output, width, height, "\n".join(body))
        return
    route_infos = []
    for route in best.get("rotas", []):
        seq = [int(n) for n in route]
        stripped = seq[1:-1] if seq and inst.eh_depot(seq[0]) else seq
        info = _construir_rota(stripped, inst, {}, debug=False)
        route_infos.append(info)
    x0, x1 = 110, 1040
    route_end = max((max([finite(t) for t in info.perfil_tempo] or [0.0]) for info in route_infos), default=0.0)
    t_max = max(60.0, route_end * 1.08)
    for tick in ticks(0, t_max, 7):
        x = scale(tick, 0, t_max, x0, x1)
        body.append(f'<line class="grid" x1="{x}" y1="95" x2="{x}" y2="440"/>')
        body.append(f'<text class="small" x="{x}" y="460" text-anchor="middle">{tick:.0f}</text>')
    body.append('<text x="575" y="492" text-anchor="middle">Minutos da rota</text>')
    body.append(f'<text class="note" x="110" y="505">Eixo visual usa o maior término de rota; tempo total agregado = {finite(best.get("tempo_total"), 0):.2f} min.</text>')
    for ridx, info in enumerate(route_infos, start=1):
        y = 115 + (ridx - 1) * 150
        body.append(f'<text x="30" y="{y+24}">Veículo {ridx}</text>')
        for pos, node_id in enumerate(info.nos):
            arr = finite(info.perfil_tempo[pos])
            service = finite(info.tempos_servico[pos])
            x = scale(arr, 0, t_max, x0, x1)
            color = "#111827" if inst.eh_depot(node_id) else ("#16a34a" if inst.eh_coleta(node_id) else "#dc2626")
            body.append(f'<circle cx="{x}" cy="{y}" r="5" fill="{color}"/>')
            body.append(f'<text class="small" x="{x}" y="{y-10}" text-anchor="middle">{node_id}</text>')
            if service > 0:
                x2 = scale(arr + service, 0, t_max, x0, x1)
                body.append(f'<rect x="{x}" y="{y+8}" width="{max(2, x2-x)}" height="12" fill="{color}" fill-opacity="0.45"/>')
        coords = [f'{scale(finite(t),0,t_max,x0,x1)},{y}' for t in info.perfil_tempo]
        body.append(f'<polyline points="{" ".join(coords)}" fill="none" stroke="{COLORS[(ridx-1)%len(COLORS)]}" stroke-width="2"/>')
    write_svg(output, width, height, "\n".join(body))


def export_pngs(figures_dir: Path) -> None:
    try:
        import cairosvg  # type: ignore
    except Exception:
        print("[WARN] cairosvg not available; PNG export skipped.")
        return
    for svg_path in figures_dir.rglob("*.svg"):
        png_path = svg_path.with_suffix(".png")
        cairosvg.svg2png(url=str(svg_path), write_to=str(png_path), output_width=1800)


def generate_figures(instance_path: Path, rows: list[dict], output_dir: Path, export_png: bool) -> None:
    figures = output_dir / "figures"
    ensure_dir(figures)
    graph_routes(instance_path, rows, figures / "01_best_route_map.svg")
    graph_box_metric(rows, "distance_km", "Distribuição da melhor distância por método/orçamento", "Distância (km)", figures / "02_distance_boxplot.svg")
    graph_feasibility(rows, figures / "03_feasibility_rate.svg")
    graph_box_metric(rows, "runtime_seconds", "Tempo computacional por método/orçamento", "Runtime (s)", figures / "04_runtime_boxplot.svg")
    graph_convergence(rows, "distance", "Convergência da melhor distância", "Distância (km)", figures / "05_convergence_distance.svg")
    graph_convergence(rows, "violations", "Evolução das violações", "Violação total", figures / "06_convergence_violations.svg")
    graph_pareto(rows, "distancia", "violacoes", "Pareto 2D: distância vs violação", "Distância (km)", "Violação total", figures / "07_pareto_distance_violations.svg")
    graph_pareto(rows, "distancia", "tempo_espera", "Pareto viável: distância vs espera", "Distância (km)", "Espera (min)", figures / "08_pareto_distance_waiting_feasible.svg", feasible_only=True)
    graph_heatmaps(rows, figures / "09_heatmaps")
    graph_spatial_route_distribution(instance_path, rows, figures / "10_tradeoff_distance_runtime.svg")
    graph_edge_frequency(instance_path, rows, figures / "11_edge_frequency.svg")
    graph_gantt(instance_path, rows, figures / "12_best_route_gantt.svg")
    if export_png:
        export_pngs(figures)


def write_report(instance_path: Path, known_solution_path: Path | None, rows: list[dict], summary: list[dict], output_dir: Path) -> None:
    best_row, _ = select_global_best(rows)
    known = load_json(known_solution_path) if known_solution_path and known_solution_path.exists() else {}
    lines = [
        "# V9 UFRPE Visual Study",
        "",
        f"Instance: `{instance_path}`",
        "",
        "## Modeling rule",
        "",
        "The UFRPE v9 instance uses `v9_ufrpe_matrix.json`: distance in kilometers and travel time in minutes. Cordeau benchmark instances remain Euclidean and are not mixed with this campus matrix.",
        "",
        "## Best observed run",
        "",
    ]
    if best_row:
        lines.extend([
            f"- Method: `{best_row['method']}`",
            f"- Budget: `{best_row['budget']}` (`pop_size={best_row['pop_size']}`, `generations={best_row['generations']}`)",
            f"- Seed: `{best_row['seed']}`",
            f"- Distance: `{best_row['distance_km']:.4f}` km",
            f"- Total time: `{best_row['total_time_min']:.4f}` min",
            f"- Waiting time: `{best_row['waiting_time_min']:.4f}` min",
            f"- Violations: `{best_row['violations']:.6f}`",
            f"- Feasible: `{best_row['feasible']}`",
            "",
        ])
    if known:
        ksum = known.get("summary", {})
        lines.extend([
            "## Constructive reference solution",
            "",
            f"- Distance: `{ksum.get('total_distance_km', 0):.4f}` km",
            f"- Total duration: `{ksum.get('total_duration_min', 0):.4f}` min",
            f"- Constraint violation: `{ksum.get('total_constraint_violation', 0):.6f}`",
            f"- Feasible: `{ksum.get('is_feasible', False)}`",
            "",
        ])
    lines.extend(["## Summary by method and budget", ""])
    for item in summary:
        lines.extend([
            f"### {item['method']} / {item['budget']}",
            "",
            f"- Runs: `{item['runs']}`",
            f"- Feasible rate: `{item['feasible_rate']:.2%}`",
            f"- Mean distance: `{item.get('distance_km_mean', 0):.4f}` km",
            f"- Mean runtime: `{item.get('runtime_seconds_mean', 0):.4f}` s",
            "",
        ])
    lines.extend([
        "## Figures",
        "",
        "- `figures/01_best_route_map.svg`",
        "- `figures/02_distance_boxplot.svg`",
        "- `figures/03_feasibility_rate.svg`",
        "- `figures/04_runtime_boxplot.svg`",
        "- `figures/05_convergence_distance.svg`",
        "- `figures/06_convergence_violations.svg`",
        "- `figures/07_pareto_distance_violations.svg`",
        "- `figures/08_pareto_distance_waiting_feasible.svg`",
        "- `figures/09_heatmaps/*.svg`",
        "- `figures/10_tradeoff_distance_runtime.svg` (spatial route/point map kept under the legacy file name)",
        "- `figures/11_edge_frequency.svg`",
        "- `figures/12_best_route_gantt.svg`",
        "",
    ])
    (output_dir / "V9_UFRPE_VISUAL_STUDY_REPORT.md").write_text("\n".join(lines), encoding="utf-8")


def main() -> None:
    parser = argparse.ArgumentParser(description="Run and plot a detailed visual study for instances/v9_ufrpe.txt.")
    parser.add_argument("--instance", default="instances/v9_ufrpe.txt")
    parser.add_argument("--known-solution", default="instances/v9_ufrpe_known_solution.json")
    parser.add_argument("--methods", nargs="+", default=["baseline_nsga2", "constraint_only", "constraint_lite_search", "surrogate_r250"], choices=sorted(METHODS))
    parser.add_argument("--seeds", nargs="+", type=int, default=list(range(1, 11)))
    parser.add_argument("--budgets", nargs="+", type=parse_budget, default=[Budget("small", 20, 30), Budget("medium", 40, 60), Budget("large", 80, 100)])
    parser.add_argument("--output-dir", default="experiments/article_vrppdtw/v9_ufrpe_visual_study")
    parser.add_argument("--local-search-attempts", type=int, default=3)
    parser.add_argument("--ppdd-attempts", type=int, default=8)
    parser.add_argument("--max-archive-size", type=int, default=100)
    parser.add_argument("--make-figures", action="store_true")
    parser.add_argument("--export-png", action="store_true")
    parser.add_argument("--resume", action="store_true")
    parser.add_argument("--collect-only", action="store_true")
    parser.add_argument("--max-runs", type=int, default=0, help="Optional cap for quick incremental runs.")
    args = parser.parse_args()

    instance_path = Path(args.instance)
    known_solution_path = Path(args.known_solution) if args.known_solution else None
    output_dir = Path(args.output_dir)
    ensure_dir(output_dir)

    rows = []
    executed = 0
    for budget in args.budgets:
        for method in args.methods:
            for seed in args.seeds:
                if args.max_runs and executed >= args.max_runs:
                    break
                print(f"[RUN] budget={budget.name} method={method} seed={seed}")
                row = run_once(instance_path, method, budget, seed, output_dir, args)
                if row:
                    rows.append(row)
                executed += 1
            if args.max_runs and executed >= args.max_runs:
                break
        if args.max_runs and executed >= args.max_runs:
            break

    summary = summarize(rows)
    write_json(output_dir / "v9_ufrpe_results.json", {"runs": rows, "summary": summary, "methods": METHODS})
    write_csv(output_dir / "v9_ufrpe_runs.csv", rows)
    write_csv(output_dir / "v9_ufrpe_summary.csv", summary)
    if args.make_figures and rows:
        generate_figures(instance_path, rows, output_dir, args.export_png)
    write_report(instance_path, known_solution_path, rows, summary, output_dir)
    print(f"[OK] Visual study saved in {output_dir}")


if __name__ == "__main__":
    main()
