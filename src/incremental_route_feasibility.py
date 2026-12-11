from __future__ import annotations

from dataclasses import dataclass

from src.route_schedule_optimizer import RouteScheduleResult, optimize_route_schedule


@dataclass(frozen=True)
class IncrementalInsertionResult:
    feasible: bool
    route_nodes: list[int]
    schedule: RouteScheduleResult
    load_profile: list[float]
    capacity_violation: float
    precedence_violation: float
    distance_delta: float

    @property
    def total_violation(self) -> float:
        metrics = self.schedule.metrics
        return (
            self.capacity_violation
            + self.precedence_violation
            + metrics.time_window_violation
            + metrics.ride_time_violation
            + metrics.route_duration_violation
        )


@dataclass(frozen=True)
class BestRouteInsertion:
    route_index: int
    pickup_position: int
    delivery_position: int
    result: IncrementalInsertionResult

    @property
    def rank(self) -> tuple[float, float, float]:
        return (
            self.result.total_violation,
            self.result.distance_delta,
            self.result.schedule.metrics.total_passenger_inconvenience,
        )


def _load_profile(instance, nodes: list[int]) -> tuple[list[float], float]:
    capacity = float(instance.capacidade)
    load = 0.0
    violation = 0.0
    profile = []
    for node in nodes:
        load += float(instance.demandas.get(node, 0.0))
        profile.append(load)
        violation += max(0.0, load - capacity) + max(0.0, -load)
    return profile, violation


def _distance_delta(
    instance,
    original: list[int],
    inserted: list[int],
) -> float:
    matrix = instance.distance_matrix

    def distance(nodes: list[int]) -> float:
        return sum(float(matrix[left][right]) for left, right in zip(nodes, nodes[1:]))

    return distance(inserted) - distance(original)


def evaluate_pair_insertion(
    instance,
    route_nodes: list[int],
    pickup: int,
    delivery: int,
    pickup_position: int,
    delivery_position: int,
) -> IncrementalInsertionResult:
    """Avalia uma insercao em rota concreta sem redecodificar o cromossomo."""
    original = [int(node) for node in route_nodes]
    if len(original) < 2:
        raise ValueError("A rota deve conter depositos inicial e final")
    if pickup in original or delivery in original:
        raise ValueError("O par ja pertence a rota")
    if not 1 <= pickup_position < len(original):
        raise ValueError("Posicao de pickup deve preservar os depositos")
    after_pickup_length = len(original) + 1
    if not pickup_position < delivery_position < after_pickup_length:
        raise ValueError("Delivery deve ficar apos pickup e antes do deposito final")

    inserted = original.copy()
    inserted.insert(pickup_position, int(pickup))
    inserted.insert(delivery_position, int(delivery))
    precedence_violation = 0.0
    if inserted.index(pickup) >= inserted.index(delivery):
        precedence_violation = 1.0
    schedule = optimize_route_schedule(instance, inserted)
    loads, capacity_violation = _load_profile(instance, inserted)
    total = (
        precedence_violation
        + capacity_violation
        + schedule.metrics.time_window_violation
        + schedule.metrics.ride_time_violation
        + schedule.metrics.route_duration_violation
    )
    return IncrementalInsertionResult(
        feasible=total <= 1e-9,
        route_nodes=inserted,
        schedule=schedule,
        load_profile=loads,
        capacity_violation=capacity_violation,
        precedence_violation=precedence_violation,
        distance_delta=_distance_delta(instance, original, inserted),
    )


def find_best_pair_insertion(
    instance,
    routes: list[list[int]],
    pickup: int,
    delivery: int,
) -> BestRouteInsertion:
    """Enumera insercoes numa frota concreta e retorna a melhor candidata."""
    candidates = enumerate_pair_insertions(instance, routes, pickup, delivery)
    return min(candidates, key=lambda candidate: candidate.rank)


def enumerate_pair_insertions(
    instance,
    routes: list[list[int]],
    pickup: int,
    delivery: int,
) -> list[BestRouteInsertion]:
    """Retorna todas as insercoes para permitir selecao local multiobjetivo."""
    candidates: list[BestRouteInsertion] = []
    for route_index, route in enumerate(routes):
        for pickup_position in range(1, len(route)):
            # O indice de delivery considera o pickup ja inserido.
            for delivery_position in range(pickup_position + 1, len(route) + 1):
                result = evaluate_pair_insertion(
                    instance,
                    route,
                    pickup,
                    delivery,
                    pickup_position,
                    delivery_position,
                )
                candidates.append(
                    BestRouteInsertion(
                        route_index=route_index,
                        pickup_position=pickup_position,
                        delivery_position=delivery_position,
                        result=result,
                    )
                )
    if not candidates:
        raise ValueError("Nenhuma rota disponivel para insercao")
    return candidates
