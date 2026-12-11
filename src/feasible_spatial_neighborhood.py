from __future__ import annotations

from dataclasses import dataclass
from typing import Iterable

from decodificador_v3 import _construir_rota, _violacoes_rota
from src.passenger_service_metrics import calculate_passenger_service_metrics
from src.problem_instance import ProblemInstance
from src.urgency_spatial_routing import matrix_neighbor_graph


@dataclass(frozen=True)
class RouteQuality:
    distance: float
    qos: float
    waiting: float
    violations: float


@dataclass(frozen=True)
class SpatialImprovementResult:
    sequence: tuple[int, ...]
    quality: RouteQuality
    evaluations: int
    feasible_candidates: int
    accepted_moves: int


def evaluate_route(
    instance: ProblemInstance,
    sequence: Iterable[int],
):
    route = _construir_rota(
        list(sequence),
        instance,
        {},
        optimize_departure=True,
        use_route_schedule_optimizer=True,
    )
    if route is None:
        return None, RouteQuality(float("inf"), float("inf"), float("inf"), float("inf"))
    service = calculate_passenger_service_metrics(instance, [route])
    return route, RouteQuality(
        distance=float(route.distancia),
        qos=float(service.total_passenger_inconvenience),
        waiting=float(route.tempo_espera_total),
        violations=float(_violacoes_rota(route)),
    )


def _undirected_neighbors(graph: dict[int, tuple[int, ...]]) -> dict[int, set[int]]:
    result = {node: set(neighbors) for node, neighbors in graph.items()}
    for node, neighbors in graph.items():
        for neighbor in neighbors:
            result.setdefault(neighbor, set()).add(node)
    return result


def _near_insertion(
    node: int,
    sequence: list[int],
    position: int,
    neighbors: dict[int, set[int]],
    depot: int,
) -> bool:
    adjacent = neighbors.get(node, set())
    previous = sequence[position - 1] if position > 0 else depot
    following = sequence[position] if position < len(sequence) else depot
    return previous in adjacent or following in adjacent


def pair_relocation_candidates(
    instance: ProblemInstance,
    sequence: Iterable[int],
    neighbors: int = 4,
    temporal_priority: bool = False,
):
    original = list(sequence)
    graph = matrix_neighbor_graph(
        instance,
        [instance.start_depot_id, *original],
        neighbors=neighbors,
    )
    adjacency = _undirected_neighbors(graph)
    emitted: set[tuple[int, ...]] = set()

    pickups = [node for node in original if instance.eh_coleta(node)]
    if temporal_priority:
        pickups.sort(
            key=lambda pickup: (
                min(
                    instance.janelas_tempo[pickup][1],
                    instance.janelas_tempo[instance.pares_coleta_entrega[pickup]][1],
                ),
                instance.janelas_tempo[pickup][1]
                - instance.janelas_tempo[pickup][0],
                pickup,
            )
        )

    for pickup in pickups:
        delivery = instance.pares_coleta_entrega[pickup]
        reduced = [node for node in original if node not in {pickup, delivery}]
        pickup_positions = [
            position
            for position in range(len(reduced) + 1)
            if _near_insertion(
                pickup,
                reduced,
                position,
                adjacency,
                instance.start_depot_id,
            )
        ]
        if temporal_priority:
            pickup_midpoint = sum(instance.janelas_tempo[pickup]) / 2.0
            pickup_positions.sort(
                key=lambda position: _temporal_position_cost(
                    instance, pickup_midpoint, reduced, position
                )
            )
        for pickup_position in pickup_positions:
            with_pickup = (
                reduced[:pickup_position]
                + [pickup]
                + reduced[pickup_position:]
            )
            delivery_positions = list(
                range(pickup_position + 1, len(with_pickup) + 1)
            )
            if temporal_priority:
                delivery_midpoint = sum(instance.janelas_tempo[delivery]) / 2.0
                delivery_positions.sort(
                    key=lambda position: _temporal_position_cost(
                        instance, delivery_midpoint, with_pickup, position
                    )
                )
            for delivery_position in delivery_positions:
                if not _near_insertion(
                    delivery,
                    with_pickup,
                    delivery_position,
                    adjacency,
                    instance.start_depot_id,
                ):
                    continue
                candidate = tuple(
                    with_pickup[:delivery_position]
                    + [delivery]
                    + with_pickup[delivery_position:]
                )
                if candidate == tuple(original) or candidate in emitted:
                    continue
                emitted.add(candidate)
                yield candidate


def _temporal_position_cost(
    instance: ProblemInstance,
    node_midpoint: float,
    sequence: list[int],
    position: int,
) -> float:
    neighbors = []
    if position > 0:
        neighbors.append(sequence[position - 1])
    if position < len(sequence):
        neighbors.append(sequence[position])
    if not neighbors:
        return 0.0
    return sum(
        abs(node_midpoint - sum(instance.janelas_tempo[node]) / 2.0)
        for node in neighbors
    ) / len(neighbors)


def _dominates(candidate: RouteQuality, reference: RouteQuality, tolerance: float) -> bool:
    distance_limit = reference.distance * (1.0 + tolerance)
    qos_limit = reference.qos * (1.0 + tolerance)
    no_worse = candidate.distance <= distance_limit and candidate.qos <= qos_limit
    strictly_better = (
        candidate.distance < reference.distance - 1e-9
        or candidate.qos < reference.qos - 1e-9
    )
    return no_worse and strictly_better


def improve_route_with_feasible_spatial_moves(
    instance: ProblemInstance,
    sequence: Iterable[int],
    evaluation_budget: int = 200,
    neighbors: int = 4,
    tradeoff_tolerance: float = 0.0,
    temporal_priority: bool = False,
) -> SpatialImprovementResult:
    current = tuple(sequence)
    _, current_quality = evaluate_route(instance, current)
    if current_quality.violations > 1e-9:
        raise ValueError("Spatial improvement requires a feasible starting route")

    evaluations = 0
    feasible_candidates = 0
    accepted_moves = 0
    while evaluations < evaluation_budget:
        best = None
        distance_scale = max(current_quality.distance, 1e-9)
        qos_scale = max(current_quality.qos, 1.0)
        for candidate in pair_relocation_candidates(
            instance,
            current,
            neighbors=neighbors,
            temporal_priority=temporal_priority,
        ):
            if evaluations >= evaluation_budget:
                break
            evaluations += 1
            _, quality = evaluate_route(instance, candidate)
            if quality.violations > 1e-9:
                continue
            feasible_candidates += 1
            if not _dominates(quality, current_quality, tradeoff_tolerance):
                continue
            normalized_score = (
                quality.distance / distance_scale + quality.qos / qos_scale
            )
            if best is None or normalized_score < best[0]:
                best = normalized_score, candidate, quality
        if best is None:
            break
        _, current, current_quality = best
        accepted_moves += 1

    return SpatialImprovementResult(
        sequence=current,
        quality=current_quality,
        evaluations=evaluations,
        feasible_candidates=feasible_candidates,
        accepted_moves=accepted_moves,
    )
