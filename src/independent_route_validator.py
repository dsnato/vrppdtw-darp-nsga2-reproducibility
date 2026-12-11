from __future__ import annotations

from dataclasses import asdict, dataclass
from typing import List, Sequence


@dataclass(frozen=True)
class IndependentRouteMetrics:
    nodes: List[int]
    distance: float
    total_time: float
    waiting_time: float
    time_window_violation: float
    precedence_violations: int
    ride_time_violation: float
    route_duration_violation: float
    capacity_violations: int
    schedule_consistency_violation: float
    max_load: int


@dataclass(frozen=True)
class IndependentValidation:
    routes: List[IndependentRouteMetrics]
    total_distance: float
    total_time: float
    total_waiting_time: float
    time_window_violation: float
    precedence_violations: int
    ride_time_violation: float
    route_duration_violation: float
    capacity_violations: int
    fleet_violations: int
    schedule_consistency_violation: float
    unserved_requests: int
    duplicate_pickups: int
    duplicate_deliveries: int
    cross_route_pairs: int
    is_feasible: bool

    def to_dict(self) -> dict:
        return asdict(self)


def _travel_time(instance, origin: int, destination: int) -> float:
    return float(instance.time_matrix[origin][destination])


def _distance(instance, origin: int, destination: int) -> float:
    return float(instance.distance_matrix[origin][destination])


def validate_routes_independently(
    instance,
    routes: Sequence[Sequence[int]],
    time_profiles: Sequence[Sequence[float]],
    tolerance: float = 1e-9,
) -> IndependentValidation:
    """Recalcula restricoes sem importar ou reutilizar o decoder."""
    if len(routes) != len(time_profiles):
        raise ValueError("Cada rota deve possuir exatamente um perfil de tempo")

    route_metrics: List[IndependentRouteMetrics] = []
    pickup_routes: dict[int, List[int]] = {}
    delivery_routes: dict[int, List[int]] = {}

    for route_index, (route, profile) in enumerate(zip(routes, time_profiles)):
        nodes = [int(node) for node in route]
        times = [float(value) for value in profile]
        if len(nodes) != len(times):
            raise ValueError(f"Rota {route_index + 1}: nos e tempos possuem tamanhos diferentes")
        if len(nodes) < 2:
            raise ValueError(f"Rota {route_index + 1}: rota incompleta")
        if nodes[0] != instance.start_depot_id or nodes[-1] != instance.end_depot_id:
            raise ValueError(f"Rota {route_index + 1}: depositos inicial/final invalidos")

        distance = 0.0
        waiting = 0.0
        time_window_violation = 0.0
        precedence_violations = 0
        ride_time_violation = 0.0
        capacity_violations = 0
        consistency_violation = 0.0
        start_earliest, start_latest = instance.janelas_tempo[nodes[0]]
        if times[0] + tolerance < start_earliest:
            consistency_violation += start_earliest - times[0]
        time_window_violation += max(0.0, times[0] - start_latest)
        load = 0
        max_load = 0
        pickup_departures: dict[int, float] = {}

        for position in range(1, len(nodes)):
            previous = nodes[position - 1]
            node = nodes[position]
            previous_service = float(instance.nodes[previous].service_time)
            expected_arrival = times[position - 1] + previous_service + _travel_time(
                instance, previous, node
            )
            service_start = times[position]
            if service_start + tolerance < expected_arrival:
                consistency_violation += expected_arrival - service_start

            earliest, latest = instance.janelas_tempo[node]
            if service_start + tolerance < earliest:
                consistency_violation += earliest - service_start
            time_window_violation += max(0.0, service_start - latest)
            if position < len(nodes) - 1:
                waiting += max(0.0, service_start - expected_arrival)

            distance += _distance(instance, previous, node)
            if instance.eh_depot(node):
                continue

            load += int(instance.demandas[node])
            max_load = max(max_load, load)
            if load < 0 or load > int(instance.capacidade):
                capacity_violations += 1

            if instance.eh_coleta(node):
                pickup_routes.setdefault(node, []).append(route_index)
                pickup_departures[node] = service_start + float(instance.nodes[node].service_time)
            elif instance.eh_entrega(node):
                delivery_routes.setdefault(node, []).append(route_index)
                pickup = instance.pares_entrega_coleta[node]
                if pickup not in pickup_departures:
                    precedence_violations += 1
                else:
                    ride_time = service_start - pickup_departures[pickup]
                    ride_time_violation += max(0.0, ride_time - float(instance.tempo_max_atendimento))

        total_time = times[-1] - times[0]
        route_duration_violation = max(
            0.0, total_time - float(instance.tempo_maximo_rota_segundos)
        )
        route_metrics.append(
            IndependentRouteMetrics(
                nodes=nodes,
                distance=distance,
                total_time=total_time,
                waiting_time=waiting,
                time_window_violation=time_window_violation,
                precedence_violations=precedence_violations,
                ride_time_violation=ride_time_violation,
                route_duration_violation=route_duration_violation,
                capacity_violations=capacity_violations,
                schedule_consistency_violation=consistency_violation,
                max_load=max_load,
            )
        )

    expected_pickups = set(instance.pickup_ids)
    expected_deliveries = set(instance.delivery_ids)
    served_pickups = set(pickup_routes)
    served_deliveries = set(delivery_routes)
    unserved_requests = max(
        len(expected_pickups - served_pickups),
        len(expected_deliveries - served_deliveries),
    )
    duplicate_pickups = sum(max(0, len(indices) - 1) for indices in pickup_routes.values())
    duplicate_deliveries = sum(max(0, len(indices) - 1) for indices in delivery_routes.values())
    cross_route_pairs = 0
    for request in instance.requests:
        pickup_indices = pickup_routes.get(request.pickup_id, [])
        delivery_indices = delivery_routes.get(request.delivery_id, [])
        if pickup_indices and delivery_indices and pickup_indices[0] != delivery_indices[0]:
            cross_route_pairs += 1

    totals = {
        "total_distance": sum(route.distance for route in route_metrics),
        "total_time": sum(route.total_time for route in route_metrics),
        "total_waiting_time": sum(route.waiting_time for route in route_metrics),
        "time_window_violation": sum(route.time_window_violation for route in route_metrics),
        "precedence_violations": sum(route.precedence_violations for route in route_metrics),
        "ride_time_violation": sum(route.ride_time_violation for route in route_metrics),
        "route_duration_violation": sum(route.route_duration_violation for route in route_metrics),
        "capacity_violations": sum(route.capacity_violations for route in route_metrics),
        "fleet_violations": max(0, len(route_metrics) - int(instance.num_veiculos)),
        "schedule_consistency_violation": sum(
            route.schedule_consistency_violation for route in route_metrics
        ),
    }
    is_feasible = (
        totals["time_window_violation"] <= tolerance
        and totals["precedence_violations"] == 0
        and totals["ride_time_violation"] <= tolerance
        and totals["route_duration_violation"] <= tolerance
        and totals["capacity_violations"] == 0
        and totals["fleet_violations"] == 0
        and totals["schedule_consistency_violation"] <= tolerance
        and unserved_requests == 0
        and duplicate_pickups == 0
        and duplicate_deliveries == 0
        and cross_route_pairs == 0
    )
    return IndependentValidation(
        routes=route_metrics,
        unserved_requests=unserved_requests,
        duplicate_pickups=duplicate_pickups,
        duplicate_deliveries=duplicate_deliveries,
        cross_route_pairs=cross_route_pairs,
        is_feasible=is_feasible,
        **totals,
    )
