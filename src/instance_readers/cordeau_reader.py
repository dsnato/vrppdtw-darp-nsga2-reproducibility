from __future__ import annotations

import json
import math
from pathlib import Path
from typing import Dict, Iterable, List

from src.problem_instance import Node, ProblemInstance, Request, build_distance_matrix


def _load_campus_distance_matrix():
    try:
        from matriz_campus_ufrpe_real import DADOS_CAMPUS
    except Exception:
        return None

    distance = [list(row) for row in DADOS_CAMPUS.get("distancia", [])]
    if not distance:
        return None

    # A matriz OSRM original e direcional. O restante do projeto trabalha com
    # matriz simetrica, entao usamos a media entre ida e volta.
    for i in range(len(distance)):
        for j in range(i + 1, len(distance)):
            avg = round((float(distance[i][j]) + float(distance[j][i])) / 2.0, 6)
            distance[i][j] = avg
            distance[j][i] = avg
    return distance


def _build_campus_matrix_if_applicable(nodes: Dict[int, Node]):
    campus_distance = _load_campus_distance_matrix()
    if campus_distance is None:
        return None, {}

    ordered_nodes = [nodes[node_id] for node_id in sorted(nodes)]
    unique_coords: list[tuple[float, float]] = []
    coord_to_center: dict[tuple[float, float], int] = {}

    for node in ordered_nodes:
        coord = (round(node.x, 6), round(node.y, 6))
        if coord not in coord_to_center:
            center_idx = len(unique_coords)
            if center_idx >= len(campus_distance):
                return None, {}
            unique_coords.append(coord)
            coord_to_center[coord] = center_idx

    max_id = max(nodes) if nodes else 0
    matrix = build_distance_matrix(nodes)
    node_to_center = {}
    for i, node_i in nodes.items():
        coord_i = (round(node_i.x, 6), round(node_i.y, 6))
        center_i = coord_to_center[coord_i]
        node_to_center[i] = center_i
        for j, node_j in nodes.items():
            coord_j = (round(node_j.x, 6), round(node_j.y, 6))
            center_j = coord_to_center[coord_j]
            matrix[i, j] = float(campus_distance[center_i][center_j])

    return matrix, {
        "matrix_source": "matriz_campus_ufrpe_real.py",
        "distance_metric": "OSRM campus matrix expanded by physical center",
        "distance_model": "campus_matrix",
        "fallback_used": False,
        "requires_matrix_review": False,
        "unique_physical_centers": len(unique_coords),
        "node_to_campus_center": node_to_center,
    }


def _infer_instance_family(path: Path) -> str:
    stem = path.stem.lower()
    parts = {part.lower() for part in path.parts}

    # O nome da pasta-raiz do projeto contem "UFRPE". Por isso a familia
    # deve ser inferida pelos componentes que identificam o dataset, e nao
    # por uma busca textual no caminho absoluto inteiro.
    if "benchmarks" in parts or "cordeau_darp" in parts or "cordeau" in parts:
        return "cordeau"
    if "ufrpe" in stem or stem.startswith("v_") or "instances" in parts:
        return "ufrpe"
    return "unknown"


def _haversine_meters(node_i: Node, node_j: Node) -> float:
    lat1, lon1 = math.radians(node_i.x), math.radians(node_i.y)
    lat2, lon2 = math.radians(node_j.x), math.radians(node_j.y)
    dlat = lat2 - lat1
    dlon = lon2 - lon1
    a = (
        math.sin(dlat / 2.0) ** 2
        + math.cos(lat1) * math.cos(lat2) * math.sin(dlon / 2.0) ** 2
    )
    return 6371000.0 * 2.0 * math.asin(math.sqrt(a))


def _build_haversine_matrix(nodes: Dict[int, Node]):
    max_id = max(nodes) if nodes else 0
    matrix = build_distance_matrix(nodes)
    for i, node_i in nodes.items():
        for j, node_j in nodes.items():
            matrix[i, j] = _haversine_meters(node_i, node_j)
    return matrix, {
        "matrix_source": "haversine_fallback",
        "distance_metric": "Haversine distance from geographic coordinates",
        "distance_model": "haversine_fallback",
        "fallback_used": True,
        "fallback_metric": "haversine",
        "requires_matrix_review": True,
        "review_note": "UFRPE matrix was unavailable; review campus matrix before using as final evidence.",
    }


def _load_sidecar_matrix(path: Path, nodes: Dict[int, Node]):
    matrix_path = path.with_name(f"{path.stem}_matrix.json")
    if not matrix_path.exists():
        return None, None, {}

    data = json.loads(matrix_path.read_text(encoding="utf-8"))
    distance_matrix = data.get("distance_km")
    time_matrix = data.get("time_min")
    if distance_matrix is None or time_matrix is None:
        raise ValueError(
            f"Matriz auxiliar incompleta em {matrix_path}: esperados distance_km e time_min"
        )

    expected_size = max(nodes) + 1 if nodes else 0
    if len(distance_matrix) < expected_size or len(time_matrix) < expected_size:
        raise ValueError(
            f"Matriz auxiliar {matrix_path} menor que os ids de nos da instancia"
        )

    return distance_matrix, time_matrix, {
        "matrix_source": str(matrix_path),
        "distance_metric": data.get(
            "distance_metric",
            "UFRPE campus matrix expanded by physical center",
        ),
        "distance_model": data.get("distance_model", "ufrpe_sidecar_matrix"),
        "time_model": data.get("time_model", "ufrpe_sidecar_time_matrix"),
        "distance_unit": data.get("distance_unit", "km"),
        "time_unit": data.get("time_unit", "minutes"),
        "fallback_used": bool(data.get("fallback_used", False)),
        "requires_matrix_review": bool(data.get("requires_matrix_review", False)),
        "node_to_campus_center": data.get("node_to_campus_center", {}),
        "campus_centers": data.get("campus_centers", []),
    }


def _clean_lines(lines: Iterable[str]) -> List[str]:
    cleaned = []
    for raw in lines:
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        cleaned.append(line)
    return cleaned


def read_cordeau_instance(path: str | Path) -> ProblemInstance:
    path = Path(path)
    instance_family = _infer_instance_family(path)
    lines = _clean_lines(path.read_text(encoding="utf-8").splitlines())
    if not lines:
        raise ValueError(f"Arquivo de instancia vazio: {path}")

    header = lines[0].split()
    if len(header) < 5:
        raise ValueError("Primeira linha deve conter: m n T Q L")

    num_vehicles = int(float(header[0]))
    num_requests = int(float(header[1]))
    planning_horizon = float(header[2])
    vehicle_capacity = int(float(header[3]))
    max_route_duration = planning_horizon
    max_ride_time = float(header[4])

    nodes: Dict[int, Node] = {}
    for line in lines[1:]:
        parts = line.split()
        if len(parts) < 7:
            raise ValueError(f"Linha de no invalida em {path}: {line}")
        node_id = int(float(parts[0]))
        nodes[node_id] = Node(
            id=node_id,
            x=float(parts[1]),
            y=float(parts[2]),
            service_time=float(parts[3]),
            demand=int(float(parts[4])),
            earliest=float(parts[5]),
            latest=float(parts[6]),
        )

    if not nodes:
        raise ValueError(f"Nenhum no encontrado em {path}")

    start_depot_id = min(nodes)
    ordered_ids = sorted(nodes)
    end_depot_id = ordered_ids[-1] if nodes[ordered_ids[-1]].demand == 0 and ordered_ids[-1] != start_depot_id else start_depot_id

    pickups = [node_id for node_id in ordered_ids if nodes[node_id].demand > 0]
    deliveries = [node_id for node_id in ordered_ids if nodes[node_id].demand < 0]

    if len(pickups) != len(deliveries):
        raise ValueError(
            f"Quantidade de pickups ({len(pickups)}) difere de deliveries ({len(deliveries)}) em {path}"
        )

    if num_requests != len(pickups):
        num_requests = len(pickups)

    requests = [
        Request(pickup_id=pickup_id, delivery_id=delivery_id)
        for pickup_id, delivery_id in zip(pickups[:num_requests], deliveries[:num_requests])
    ]

    time_matrix = None
    if instance_family == "ufrpe":
        distance_matrix, time_matrix, matrix_metadata = _load_sidecar_matrix(path, nodes)
        if distance_matrix is None:
            distance_matrix, matrix_metadata = _build_campus_matrix_if_applicable(nodes)
            if distance_matrix is None:
                distance_matrix, matrix_metadata = _build_haversine_matrix(nodes)
            matrix_metadata = {
                **matrix_metadata,
                "time_model": "operational_speed_kmh",
                "default_speed_kmh": 40.0,
                "time_unit": "minutes",
            }
    else:
        distance_matrix = build_distance_matrix(nodes)
        matrix_metadata = {
            "matrix_source": "euclidean_coordinates",
            "distance_metric": "Euclidean distance from instance coordinates",
            "distance_model": "euclidean_benchmark",
            "fallback_used": False,
            "requires_matrix_review": False,
            "time_model": "benchmark_distance_units",
            "time_unit": "benchmark_units",
        }

    instance = ProblemInstance(
        nodes=nodes,
        requests=requests,
        vehicle_capacity=vehicle_capacity,
        num_vehicles=num_vehicles,
        planning_horizon=planning_horizon,
        max_route_duration=max_route_duration,
        max_ride_time=max_ride_time,
        distance_matrix=distance_matrix,
        time_matrix=time_matrix,
        name=path.stem,
        start_depot_id=start_depot_id,
        end_depot_id=end_depot_id,
        source_path=str(path),
        metadata={
            "format": "cordeau",
            "instance_family": instance_family,
            "declared_requests": int(float(header[1])),
            "header_semantics": "m n T Q L; T=max_route_duration/planning_horizon, L=max_ride_time",
            "max_ride_time": max_ride_time,
            **matrix_metadata,
        },
    )
    return instance
