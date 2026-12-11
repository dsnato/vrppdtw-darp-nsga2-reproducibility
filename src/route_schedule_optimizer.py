from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class ScheduleMetrics:
    time_window_violation: float
    ride_time_violation: float
    route_duration_violation: float
    total_excess_ride_time: float
    total_preferred_time_deviation: float
    total_passenger_inconvenience: float
    total_waiting_time: float
    route_duration: float

    @property
    def lexicographic_objective(self) -> tuple[float, float, float, float, float]:
        violations = (
            self.time_window_violation
            + self.ride_time_violation
            + self.route_duration_violation
        )
        return (
            violations,
            self.total_passenger_inconvenience,
            self.total_excess_ride_time,
            self.total_waiting_time,
            self.route_duration,
        )


@dataclass(frozen=True)
class RouteScheduleResult:
    profile: list[float]
    waiting: list[float]
    metrics: ScheduleMetrics
    depot_shift: float
    pickup_shifts: dict[int, float]


def _service(instance, node: int) -> float:
    return float(instance.nodes[node].service_time)


def _travel(instance, origin: int, destination: int) -> float:
    return float(instance.time_matrix[origin][destination])


def _propagate(instance, nodes: list[int], lower_bounds: list[float]) -> tuple[list[float], list[float]]:
    profile = [0.0] * len(nodes)
    waiting = [0.0] * len(nodes)
    profile[0] = max(float(instance.janelas_tempo[nodes[0]][0]), lower_bounds[0])
    for position in range(1, len(nodes)):
        previous = nodes[position - 1]
        node = nodes[position]
        arrival = profile[position - 1] + _service(instance, previous) + _travel(
            instance, previous, node
        )
        earliest = float(instance.janelas_tempo[node][0])
        profile[position] = max(arrival, earliest, lower_bounds[position])
        waiting[position] = max(0.0, profile[position] - arrival)
    return profile, waiting


def _metrics(instance, nodes: list[int], profile: list[float], waiting: list[float]) -> ScheduleMetrics:
    time_window_violation = 0.0
    ride_time_violation = 0.0
    total_excess = 0.0
    service_starts: dict[int, float] = {}
    excess_by_pickup: dict[int, float] = {}
    pickup_departures: dict[int, float] = {}
    for position, node in enumerate(nodes):
        service_starts[node] = profile[position]
        latest = float(instance.janelas_tempo[node][1])
        time_window_violation += max(0.0, profile[position] - latest)
        if instance.eh_coleta(node):
            pickup_departures[node] = profile[position] + _service(instance, node)
        elif instance.eh_entrega(node):
            pickup = instance.pares_entrega_coleta[node]
            if pickup not in pickup_departures:
                continue
            ride_time = profile[position] - pickup_departures[pickup]
            direct = float(instance.time_matrix[pickup][node])
            total_excess += max(0.0, ride_time - direct)
            excess_by_pickup[pickup] = max(0.0, ride_time - direct)
            ride_time_violation += max(
                0.0, ride_time - float(instance.tempo_max_atendimento)
            )
    duration = profile[-1] - profile[0]
    duration_violation = max(
        0.0, duration - float(instance.tempo_maximo_rota_segundos)
    )
    preferred_deviation = 0.0
    total_inconvenience = 0.0
    horizon = float(instance.planning_horizon)
    for request in instance.requests:
        pickup_window = instance.janelas_tempo[request.pickup_id]
        delivery_window = instance.janelas_tempo[request.delivery_id]
        pickup_width = float(pickup_window[1] - pickup_window[0])
        delivery_width = float(delivery_window[1] - delivery_window[0])
        if min(pickup_width, delivery_width) >= horizon - 1e-9:
            deviation = 0.0
        else:
            preferred_node = (
                request.pickup_id if pickup_width <= delivery_width else request.delivery_id
            )
            window = instance.janelas_tempo[preferred_node]
            midpoint = (float(window[0]) + float(window[1])) / 2.0
            deviation = abs(service_starts.get(preferred_node, midpoint) - midpoint)
        preferred_deviation += deviation
        total_inconvenience += excess_by_pickup.get(request.pickup_id, 0.0) + deviation

    return ScheduleMetrics(
        time_window_violation=time_window_violation,
        ride_time_violation=ride_time_violation,
        route_duration_violation=duration_violation,
        total_excess_ride_time=total_excess,
        total_preferred_time_deviation=preferred_deviation,
        total_passenger_inconvenience=total_inconvenience,
        total_waiting_time=sum(waiting[1:]),
        route_duration=duration,
    )


def _is_better(candidate: ScheduleMetrics, current: ScheduleMetrics, tolerance: float) -> bool:
    for left, right in zip(
        candidate.lexicographic_objective, current.lexicographic_objective
    ):
        if left < right - tolerance:
            return True
        if left > right + tolerance:
            return False
    return False


def _forward_slack(
    instance,
    nodes: list[int],
    profile: list[float],
    waiting: list[float],
    origin_position: int,
) -> float:
    pickup_positions = {
        node: position for position, node in enumerate(nodes) if instance.eh_coleta(node)
    }
    pickup_departures = {
        node: profile[position] + _service(instance, node)
        for node, position in pickup_positions.items()
    }
    cumulative_wait = 0.0
    slack = float("inf")
    for position in range(origin_position, len(nodes)):
        if position > origin_position:
            cumulative_wait += waiting[position]
        node = nodes[position]
        time_window_slack = max(
            0.0, float(instance.janelas_tempo[node][1]) - profile[position]
        )
        ride_slack = float("inf")
        if instance.eh_entrega(node):
            pickup = instance.pares_entrega_coleta[node]
            pickup_position = pickup_positions.get(pickup)
            if pickup_position is not None and pickup_position < origin_position:
                current_ride = profile[position] - pickup_departures[pickup]
                ride_slack = max(
                    0.0, float(instance.tempo_max_atendimento) - current_ride
                )
        slack = min(slack, cumulative_wait + min(time_window_slack, ride_slack))

    duration = profile[-1] - profile[0]
    duration_slack = max(
        0.0, float(instance.tempo_maximo_rota_segundos) - duration
    )
    waiting_after = sum(waiting[origin_position + 1 :])
    slack = min(slack, waiting_after + duration_slack)
    return max(0.0, slack if math_is_finite(slack) else 0.0)


def math_is_finite(value: float) -> bool:
    return value != float("inf") and value == value


def optimize_route_schedule(
    instance,
    route_nodes: list[int],
    initial_profile: list[float] | None = None,
    tolerance: float = 1e-9,
) -> RouteScheduleResult:
    """Aplica forward time slack sem alterar a ordem dos nos da rota."""
    nodes = [int(node) for node in route_nodes]
    if len(nodes) < 2:
        raise ValueError("A rota deve conter os depositos inicial e final")
    if initial_profile is not None and len(initial_profile) != len(nodes):
        raise ValueError("O perfil inicial deve possuir um horario por no")
    lower_bounds = [
        max(
            float(instance.janelas_tempo[node][0]),
            float(initial_profile[position]) if initial_profile is not None else float("-inf"),
        )
        for position, node in enumerate(nodes)
    ]
    profile, waiting = _propagate(instance, nodes, lower_bounds)
    current_metrics = _metrics(instance, nodes, profile, waiting)
    depot_shift = 0.0
    pickup_shifts: dict[int, float] = {}

    positions = [0] + [
        position for position, node in enumerate(nodes) if instance.eh_coleta(node)
    ]
    for position in positions:
        profile, waiting = _propagate(instance, nodes, lower_bounds)
        slack = _forward_slack(instance, nodes, profile, waiting, position)
        if position == 0:
            useful_shift = sum(waiting[1:])
        else:
            delivery = instance.pares_coleta_entrega[nodes[position]]
            try:
                delivery_position = nodes.index(delivery, position + 1)
            except ValueError:
                continue
            useful_shift = sum(waiting[position + 1 : delivery_position + 1])
        shift = min(slack, useful_shift)
        if shift <= tolerance:
            continue

        candidate_bounds = list(lower_bounds)
        candidate_bounds[position] = profile[position] + shift
        candidate_profile, candidate_waiting = _propagate(
            instance, nodes, candidate_bounds
        )
        candidate_metrics = _metrics(
            instance, nodes, candidate_profile, candidate_waiting
        )
        if _is_better(candidate_metrics, current_metrics, tolerance):
            lower_bounds = candidate_bounds
            profile = candidate_profile
            waiting = candidate_waiting
            current_metrics = candidate_metrics
            if position == 0:
                depot_shift += shift
            else:
                pickup_shifts[nodes[position]] = (
                    pickup_shifts.get(nodes[position], 0.0) + shift
                )

    profile, waiting = _propagate(instance, nodes, lower_bounds)
    return RouteScheduleResult(
        profile=profile,
        waiting=waiting,
        metrics=_metrics(instance, nodes, profile, waiting),
        depot_shift=depot_shift,
        pickup_shifts=pickup_shifts,
    )
