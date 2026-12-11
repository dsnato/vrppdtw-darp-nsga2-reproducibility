from __future__ import annotations

from dataclasses import dataclass
from typing import Iterable, Sequence

from src.problem_instance import ProblemInstance


@dataclass(frozen=True)
class VehicleState:
    vehicle_id: int
    current_node: int
    current_time: float
    onboard_pickups: tuple[int, ...] = ()
    onboard_departure_times: tuple[tuple[int, float], ...] = ()


@dataclass(frozen=True)
class Opportunity:
    node_id: int
    kind: str
    arrival: float
    target_arrival: float
    detour: float
    detour_ratio: float
    slack_after: float


def eligible_nodes(
    instance: ProblemInstance,
    unserved_pickups: Iterable[int],
    onboard_pickups: Iterable[int],
) -> list[int]:
    """Return only legal next-stop types for a partially served DARP route."""
    nodes = set(unserved_pickups)
    nodes.update(instance.pares_coleta_entrega[pickup] for pickup in onboard_pickups)
    return sorted(nodes)


def arrival_time(
    instance: ProblemInstance,
    origin: int,
    destination: int,
    departure: float,
) -> float:
    travel = float(instance.time_matrix[origin][destination])
    earliest, _ = instance.janelas_tempo[destination]
    return max(float(earliest), departure + travel)


def urgency_key(
    instance: ProblemInstance,
    state: VehicleState,
    node_id: int,
) -> tuple[float, float, int]:
    """Rank by remaining slack, then deadline and node id."""
    arrival = arrival_time(
        instance, state.current_node, node_id, state.current_time
    )
    latest = effective_latest(instance, state, node_id)
    return latest - arrival, latest, node_id


def effective_latest(
    instance: ProblemInstance,
    state: VehicleState,
    node_id: int,
) -> float:
    _, latest = instance.janelas_tempo[node_id]
    if not instance.eh_entrega(node_id):
        return float(latest)
    pickup = instance.pares_entrega_coleta[node_id]
    departures = dict(state.onboard_departure_times)
    if pickup not in departures:
        return float(latest)
    return min(float(latest), departures[pickup] + float(instance.max_ride_time))


def most_urgent_nodes(
    instance: ProblemInstance,
    state: VehicleState,
    unserved_pickups: Iterable[int],
    limit: int,
) -> list[int]:
    candidates = eligible_nodes(
        instance, unserved_pickups, state.onboard_pickups
    )
    return sorted(candidates, key=lambda node: urgency_key(instance, state, node))[
        : max(0, limit)
    ]


def assign_discrete_voronoi(
    instance: ProblemInstance,
    vehicles: Sequence[VehicleState],
    urgent_nodes: Iterable[int],
) -> dict[int, int]:
    """Assign each urgent node to the vehicle with the earliest matrix arrival."""
    if not vehicles:
        return {}
    assignments: dict[int, int] = {}
    for node_id in urgent_nodes:
        selected = min(
            vehicles,
            key=lambda state: (
                arrival_time(
                    instance,
                    state.current_node,
                    node_id,
                    state.current_time,
                ),
                state.vehicle_id,
            ),
        )
        assignments[node_id] = selected.vehicle_id
    return assignments


def matrix_neighbor_graph(
    instance: ProblemInstance,
    node_ids: Iterable[int],
    neighbors: int = 3,
) -> dict[int, tuple[int, ...]]:
    """Build a matrix-aware alternative to geometric Delaunay adjacency."""
    selected = sorted(set(node_ids))
    width = max(0, min(neighbors, len(selected) - 1))
    graph: dict[int, tuple[int, ...]] = {}
    for origin in selected:
        ranked = sorted(
            (node for node in selected if node != origin),
            key=lambda node: (
                float(instance.distance_matrix[origin][node]), node
            ),
        )
        graph[origin] = tuple(ranked[:width])
    return graph


def opportunity_candidates(
    instance: ProblemInstance,
    state: VehicleState,
    target_node: int,
    unserved_pickups: Iterable[int],
    detour_ratio_limit: float = 0.25,
) -> list[Opportunity]:
    """Find one-stop detours that preserve the target's time window.

    This is a lower-cost lookahead, not a complete DARP feasibility proof. A
    selected candidate must still be validated by the route scheduler.
    """
    direct_arrival = arrival_time(
        instance, state.current_node, target_node, state.current_time
    )
    target_latest = effective_latest(instance, state, target_node)
    direct_distance = float(
        instance.distance_matrix[state.current_node][target_node]
    )
    onboard = set(state.onboard_pickups)
    current_load = sum(
        abs(int(instance.demandas[pickup])) for pickup in onboard
    )
    candidates = eligible_nodes(instance, unserved_pickups, onboard)
    opportunities: list[Opportunity] = []

    for node_id in candidates:
        if node_id == target_node:
            continue
        kind = "delivery" if instance.eh_entrega(node_id) else "pickup"
        if kind == "pickup":
            added_load = abs(int(instance.demandas[node_id]))
            if current_load + added_load > instance.capacidade:
                continue

        stop_arrival = arrival_time(
            instance, state.current_node, node_id, state.current_time
        )
        _, stop_latest = instance.janelas_tempo[node_id]
        if stop_arrival > stop_latest + 1e-9:
            continue
        departure = stop_arrival + instance.service_time_for(node_id)
        target_arrival = arrival_time(
            instance, node_id, target_node, departure
        )
        if target_arrival > target_latest + 1e-9:
            continue

        remaining_onboard = set(onboard)
        departures = dict(state.onboard_departure_times)
        if kind == "delivery":
            remaining_onboard.discard(instance.pares_entrega_coleta[node_id])
        else:
            remaining_onboard.add(node_id)
            departures[node_id] = departure
        protects_onboard = True
        for pickup in remaining_onboard:
            delivery = instance.pares_coleta_entrega[pickup]
            _, delivery_latest = instance.janelas_tempo[delivery]
            ride_latest = departures.get(pickup, departure) + float(
                instance.max_ride_time
            )
            deadline = min(float(delivery_latest), ride_latest)
            earliest_delivery = arrival_time(
                instance, node_id, delivery, departure
            )
            if earliest_delivery > deadline + 1e-9:
                protects_onboard = False
                break
        if not protects_onboard:
            continue

        via_distance = (
            float(instance.distance_matrix[state.current_node][node_id])
            + float(instance.distance_matrix[node_id][target_node])
        )
        detour = max(0.0, via_distance - direct_distance)
        scale = max(direct_distance, 1e-9)
        detour_ratio = detour / scale
        if detour_ratio > detour_ratio_limit + 1e-9:
            continue

        opportunities.append(
            Opportunity(
                node_id=node_id,
                kind=kind,
                arrival=stop_arrival,
                target_arrival=target_arrival,
                detour=detour,
                detour_ratio=detour_ratio,
                slack_after=float(target_latest) - target_arrival,
            )
        )

    return sorted(
        opportunities,
        key=lambda item: (
            item.detour_ratio,
            -item.slack_after,
            0 if item.kind == "delivery" else 1,
            item.node_id,
        ),
    )


def choose_next_stop(
    instance: ProblemInstance,
    state: VehicleState,
    target_node: int,
    unserved_pickups: Iterable[int],
    detour_ratio_limit: float = 0.25,
) -> int:
    opportunities = opportunity_candidates(
        instance,
        state,
        target_node,
        unserved_pickups,
        detour_ratio_limit=detour_ratio_limit,
    )
    return opportunities[0].node_id if opportunities else target_node


def construct_urgency_route(
    instance: ProblemInstance,
    assigned_pickups: Iterable[int],
    detour_ratio_limit: float = 0.25,
) -> tuple[list[int], dict[str, int]]:
    """Construct one precedence-safe route using urgency and one-stop detours."""
    unserved = set(assigned_pickups)
    onboard: set[int] = set()
    onboard_departures: dict[int, float] = {}
    sequence: list[int] = []
    current_node = instance.start_depot_id
    current_time = 0.0
    stats = {"direct": 0, "opportunistic_pickup": 0, "opportunistic_delivery": 0}

    while unserved or onboard:
        state = VehicleState(
            vehicle_id=0,
            current_node=current_node,
            current_time=current_time,
            onboard_pickups=tuple(sorted(onboard)),
            onboard_departure_times=tuple(sorted(onboard_departures.items())),
        )
        legal = eligible_nodes(instance, unserved, onboard)
        current_load = sum(
            abs(int(instance.demandas[pickup])) for pickup in onboard
        )
        legal = [
            node
            for node in legal
            if instance.eh_entrega(node)
            or current_load + abs(int(instance.demandas[node]))
            <= instance.capacidade
        ]
        if not legal:
            break
        target = min(legal, key=lambda node: urgency_key(instance, state, node))
        selected = choose_next_stop(
            instance,
            state,
            target,
            unserved,
            detour_ratio_limit=detour_ratio_limit,
        )
        if selected == target:
            stats["direct"] += 1
        elif instance.eh_coleta(selected):
            stats["opportunistic_pickup"] += 1
        else:
            stats["opportunistic_delivery"] += 1

        current_time = arrival_time(
            instance, current_node, selected, current_time
        ) + instance.service_time_for(selected)
        current_node = selected
        sequence.append(selected)
        if instance.eh_coleta(selected):
            unserved.remove(selected)
            onboard.add(selected)
            onboard_departures[selected] = current_time
        else:
            pickup = instance.pares_entrega_coleta[selected]
            onboard.remove(pickup)
            onboard_departures.pop(pickup, None)

    return sequence, stats
