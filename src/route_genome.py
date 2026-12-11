from __future__ import annotations

from dataclasses import dataclass
from typing import Iterable

from src.incremental_route_feasibility import evaluate_pair_insertion
from src.route_schedule_optimizer import RouteScheduleResult, optimize_route_schedule


@dataclass(frozen=True)
class RouteGenome:
    """Cromossomo que preserva explicitamente a rota de cada veiculo."""

    routes: tuple[tuple[int, ...], ...]

    @classmethod
    def from_routes(cls, routes: Iterable[Iterable[int]]) -> "RouteGenome":
        return cls(tuple(tuple(int(node) for node in route) for route in routes))

    def relocate_pair(
        self,
        pickup: int,
        delivery: int,
        target_route: int,
        pickup_position: int,
        delivery_position: int,
    ) -> "RouteGenome":
        """Move um par mantendo pickup antes de delivery e os depositos fixos."""
        routes = [list(route) for route in self.routes]
        if not 0 <= target_route < len(routes):
            raise IndexError("Rota de destino inexistente")
        occurrences = sum(
            route.count(pickup) + route.count(delivery) for route in routes
        )
        if occurrences != 2:
            raise ValueError("O genoma deve conter exatamente um pickup e um delivery")
        for route in routes:
            route[:] = [node for node in route if node not in {pickup, delivery}]
        destination = routes[target_route]
        if not 1 <= pickup_position < len(destination):
            raise ValueError("Pickup deve ficar entre os depositos")
        if not pickup_position < delivery_position <= len(destination):
            raise ValueError("Delivery deve ficar apos pickup e antes do deposito final")
        destination.insert(pickup_position, pickup)
        destination.insert(delivery_position, delivery)
        return RouteGenome.from_routes(routes)


@dataclass(frozen=True)
class RouteGenomeEvaluation:
    distance: float
    inconvenience: float
    total_violation: float
    capacity_violation: float
    precedence_violation: float
    coverage_violation: float
    fleet_violation: float
    schedules: tuple[RouteScheduleResult, ...]

    @property
    def feasible(self) -> bool:
        return self.total_violation <= 1e-9

    @property
    def objectives(self) -> tuple[float, float]:
        return self.distance, self.inconvenience


def _route_distance(instance, route: tuple[int, ...]) -> float:
    return sum(
        float(instance.distance_matrix[left][right])
        for left, right in zip(route, route[1:])
    )


def evaluate_route_genome(instance, genome: RouteGenome) -> RouteGenomeEvaluation:
    """Avalia rotas explicitas sem projeta-las para o cromossomo linear."""
    expected_pickups = set(instance.pickup_ids)
    expected_deliveries = set(instance.delivery_ids)
    pickup_counts = {node: 0 for node in expected_pickups}
    delivery_counts = {node: 0 for node in expected_deliveries}
    capacity_violation = 0.0
    precedence_violation = 0.0
    schedules: list[RouteScheduleResult] = []
    distance = 0.0
    inconvenience = 0.0

    for route in genome.routes:
        if len(route) < 2:
            raise ValueError("Cada rota deve conter os depositos inicial e final")
        if route[0] != instance.start_depot_id or route[-1] != instance.end_depot_id:
            raise ValueError("Depositos inicial ou final invalidos")
        load = 0.0
        seen_pickups: set[int] = set()
        for node in route[1:-1]:
            load += float(instance.demandas.get(node, 0.0))
            capacity_violation += max(0.0, load - float(instance.capacidade))
            capacity_violation += max(0.0, -load)
            if node in pickup_counts:
                pickup_counts[node] += 1
                seen_pickups.add(node)
            elif node in delivery_counts:
                delivery_counts[node] += 1
                pickup = instance.pares_entrega_coleta[node]
                if pickup not in seen_pickups:
                    precedence_violation += 1.0
        schedule = optimize_route_schedule(instance, list(route))
        schedules.append(schedule)
        distance += _route_distance(instance, route)
        inconvenience += schedule.metrics.total_passenger_inconvenience

    coverage_violation = float(
        sum(abs(count - 1) for count in pickup_counts.values())
        + sum(abs(count - 1) for count in delivery_counts.values())
    )
    fleet_violation = float(max(0, len(genome.routes) - int(instance.num_veiculos)))
    temporal_violation = sum(
        schedule.metrics.time_window_violation
        + schedule.metrics.ride_time_violation
        + schedule.metrics.route_duration_violation
        for schedule in schedules
    )
    total_violation = (
        capacity_violation
        + precedence_violation
        + coverage_violation
        + fleet_violation
        + temporal_violation
    )
    return RouteGenomeEvaluation(
        distance=distance,
        inconvenience=inconvenience,
        total_violation=total_violation,
        capacity_violation=capacity_violation,
        precedence_violation=precedence_violation,
        coverage_violation=coverage_violation,
        fleet_violation=fleet_violation,
        schedules=tuple(schedules),
    )


def constraint_dominates_route(
    left: RouteGenomeEvaluation, right: RouteGenomeEvaluation
) -> bool:
    if left.feasible != right.feasible:
        return left.feasible
    if not left.feasible and abs(left.total_violation - right.total_violation) > 1e-9:
        return left.total_violation < right.total_violation
    return all(a <= b for a, b in zip(left.objectives, right.objectives)) and any(
        a < b for a, b in zip(left.objectives, right.objectives)
    )


@dataclass(frozen=True)
class RouteRelocationCandidate:
    genome: RouteGenome
    evaluation: RouteGenomeEvaluation
    target_route: int
    pickup_position: int
    delivery_position: int


def pareto_pair_relocations(
    instance,
    genome: RouteGenome,
    pickup: int,
    delivery: int,
    feasible_only: bool = True,
    candidate_limit: int | None = None,
    audit: dict[str, int] | None = None,
) -> list[RouteRelocationCandidate]:
    """Retorna a frente local de realocacoes sem perder fronteiras de rota."""
    reduced_routes = [
        [node for node in route if node not in {pickup, delivery}]
        for route in genome.routes
    ]
    insertion_positions = _prefilter_insertion_positions(
        instance,
        reduced_routes,
        pickup,
        delivery,
        candidate_limit,
    )
    if audit is not None:
        audit["positions_considered"] = audit.get("positions_considered", 0) + len(
            insertion_positions
        )
    candidates: list[RouteRelocationCandidate] = []
    for route_index, pickup_position, delivery_position in insertion_positions:
        result = evaluate_pair_insertion(
            instance,
            reduced_routes[route_index],
            pickup,
            delivery,
            pickup_position,
            delivery_position,
        )
        routes = [route.copy() for route in reduced_routes]
        routes[route_index] = result.route_nodes
        candidate_genome = RouteGenome.from_routes(routes)
        if candidate_genome == genome:
            continue
        evaluation = evaluate_route_genome(instance, candidate_genome)
        if audit is not None:
            audit["detailed_evaluations"] = audit.get("detailed_evaluations", 0) + 1
            audit["feasible_evaluations"] = audit.get("feasible_evaluations", 0) + int(
                evaluation.feasible
            )
        if feasible_only and not evaluation.feasible:
            continue
        candidates.append(
            RouteRelocationCandidate(
                genome=candidate_genome,
                evaluation=evaluation,
                target_route=route_index,
                pickup_position=pickup_position,
                delivery_position=delivery_position,
            )
        )
    return [
        candidate
        for candidate in candidates
        if not any(
            other is not candidate
            and constraint_dominates_route(other.evaluation, candidate.evaluation)
            for other in candidates
        )
    ]


def _prefilter_insertion_positions(
    instance,
    routes: list[list[int]],
    pickup: int,
    delivery: int,
    candidate_limit: int | None,
) -> list[tuple[int, int, int]]:
    """Ordena insercoes por delta de distancia antes do escalonamento caro."""
    matrix = instance.distance_matrix
    ranked: list[tuple[float, float, int, int, int]] = []

    def temporal_cost(nodes: list[int]) -> float:
        midpoints = [
            sum(float(value) for value in instance.janelas_tempo[node]) / 2.0
            for node in nodes
        ]
        return sum(abs(left - right) for left, right in zip(midpoints, midpoints[1:]))

    for route_index, route in enumerate(routes):
        original_distance = sum(
            float(matrix[left][right]) for left, right in zip(route, route[1:])
        )
        original_temporal = temporal_cost(route)
        for pickup_position in range(1, len(route)):
            for delivery_position in range(pickup_position + 1, len(route) + 1):
                inserted = route.copy()
                inserted.insert(pickup_position, pickup)
                inserted.insert(delivery_position, delivery)
                distance = sum(
                    float(matrix[left][right])
                    for left, right in zip(inserted, inserted[1:])
                )
                ranked.append(
                    (
                        distance - original_distance,
                        temporal_cost(inserted) - original_temporal,
                        route_index,
                        pickup_position,
                        delivery_position,
                    )
                )
    ranked.sort(key=lambda item: (item[0], item[1:]))
    if candidate_limit is None or candidate_limit >= len(ranked):
        return [item[2:] for item in ranked]
    limit = max(2 * len(routes), max(1, int(candidate_limit)))
    selected: list[tuple[float, float, int, int, int]] = []
    seen_routes: set[int] = set()
    for item in ranked:
        if item[2] not in seen_routes:
            selected.append(item)
            seen_routes.add(item[2])
    selected_keys = {(item[2], item[3], item[4]) for item in selected}
    adjacent_by_route: set[int] = set()
    for item in ranked:
        key = (item[2], item[3], item[4])
        if item[4] == item[3] + 1 and item[2] not in adjacent_by_route:
            if key not in selected_keys:
                selected.append(item)
                selected_keys.add(key)
            adjacent_by_route.add(item[2])
    channels = (
        ranked,
        sorted(ranked, key=lambda item: (item[1], item[0], item[2:])),
        sorted(
            ranked,
            key=lambda item: (
                item[4] != item[3] + 1,
                item[0],
                item[1],
                item[2:],
            ),
        ),
    )
    channel_index = 0
    channel_positions = [0] * len(channels)
    while len(selected) < limit:
        channel = channels[channel_index]
        position = channel_positions[channel_index]
        while position < len(channel):
            item = channel[position]
            position += 1
            key = (item[2], item[3], item[4])
            if key not in selected_keys:
                selected.append(item)
                selected_keys.add(key)
                break
        channel_positions[channel_index] = position
        if all(pos >= len(channels[index]) for index, pos in enumerate(channel_positions)):
            break
        channel_index = (channel_index + 1) % len(channels)
    return [(item[2], item[3], item[4]) for item in selected[:limit]]
