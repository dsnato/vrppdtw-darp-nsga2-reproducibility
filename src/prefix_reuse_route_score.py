from __future__ import annotations

from dataclasses import dataclass


@dataclass(slots=True)
class PrefixState:
    previous: int
    time: float
    load: float
    distance: float
    waiting: float
    window_violation: float
    precedence_violations: int
    capacity_violations: int
    ride_time_violation: float
    pickup_times: dict[int, float]

    def copy(self) -> "PrefixState":
        return PrefixState(
            self.previous,
            self.time,
            self.load,
            self.distance,
            self.waiting,
            self.window_violation,
            self.precedence_violations,
            self.capacity_violations,
            self.ride_time_violation,
            self.pickup_times.copy(),
        )


class PrefixRouteScorer:
    """Escore exato de insercoes reutilizando o prefixo nao afetado da rota."""

    def __init__(self, instance, route: list[int]):
        self.instance = instance
        self.route = list(route)
        self.start = getattr(instance, "start_depot_id", 0)
        self.end = getattr(instance, "end_depot_id", self.start)
        self.distance_matrix = instance.obter_matriz_distancia()
        self.time_matrix = getattr(instance, "obter_matriz_tempo", lambda: None)()
        self.metadata = getattr(instance, "metadata", {}) or {}
        self.dedicated_time = (
            self.time_matrix is not None
            and self.time_matrix is not self.distance_matrix
        )
        self.abstract_time = (
            self.metadata.get("time_model") == "benchmark_distance_units"
        )
        self.time_factor = 60.0 / (
            float(self.metadata.get("default_speed_kmh", 40.0)) * 1000.0
        )
        self.services = getattr(instance, "tempo_servico_segundos", {})
        self.default_service = getattr(instance, "tempo_servico", 0.0)
        self.windows = instance.janelas_tempo
        self.demands = instance.demandas
        self.capacity = instance.capacidade
        self.pickup_to_delivery = instance.pares_coleta_entrega
        self.delivery_to_pickup = instance.pares_entrega_coleta
        self.max_ride_time = instance.tempo_max_atendimento
        self.prefixes = self._build_prefixes()

    def _travel(self, origin: int, destination: int) -> float:
        if self.dedicated_time:
            return self.time_matrix[origin][destination]
        distance = self.distance_matrix[origin][destination]
        return distance if self.abstract_time else distance * self.time_factor

    def _advance(self, state: PrefixState, node: int, next_node: int) -> None:
        distance_matrix = self.distance_matrix
        services = self.services
        default_service = self.default_service
        state.distance += distance_matrix[state.previous][node]
        raw_arrival = state.time + self._travel(state.previous, node)
        earliest, latest = self.windows[node]
        service = services.get(node, default_service)
        paired_delivery = self.pickup_to_delivery.get(node)
        if paired_delivery is not None and paired_delivery == next_node:
            delivery_earliest, _ = self.windows[next_node]
            delayed = delivery_earliest - service - self._travel(node, next_node)
            if delayed <= latest:
                earliest = earliest if earliest >= delayed else delayed
        arrival = raw_arrival if raw_arrival >= earliest else earliest
        if arrival > raw_arrival:
            state.waiting += arrival - raw_arrival
        if arrival > latest:
            state.window_violation += arrival - latest
        state.load += self.demands[node]
        if state.load < 0:
            state.capacity_violations += 1
        if state.load > self.capacity:
            state.capacity_violations += 1
        pickup = self.delivery_to_pickup.get(node)
        if pickup is not None:
            if pickup not in state.pickup_times:
                state.precedence_violations += 1
            else:
                pickup_departure = state.pickup_times[pickup] + services.get(
                    pickup, default_service
                )
                ride_time = arrival - pickup_departure
                if ride_time > self.max_ride_time:
                    state.ride_time_violation += ride_time - self.max_ride_time
        elif paired_delivery is not None:
            state.pickup_times[node] = arrival
        state.time = arrival + service
        state.previous = node

    def _build_prefixes(self) -> list[PrefixState]:
        state = PrefixState(self.start, 0.0, 0.0, 0.0, 0.0, 0.0, 0, 0, 0.0, {})
        prefixes = [state.copy()]
        for index, node in enumerate(self.route):
            next_node = self.route[index + 1] if index + 1 < len(self.route) else self.end
            self._advance(state, node, next_node)
            prefixes.append(state.copy())
        return prefixes

    def score_insertion(
        self,
        pickup: int,
        delivery: int,
        pickup_position: int,
        delivery_position: int,
    ) -> float:
        candidate = self.route.copy()
        candidate.insert(pickup_position, pickup)
        candidate.insert(delivery_position, delivery)
        restart = max(0, pickup_position - 1)
        state = self.prefixes[restart].copy()
        for index in range(restart, len(candidate)):
            next_node = candidate[index + 1] if index + 1 < len(candidate) else self.end
            self._advance(state, candidate[index], next_node)
        state.distance += self.distance_matrix[state.previous][self.end]
        raw_depot = state.time + self._travel(state.previous, self.end)
        depot_earliest, depot_latest = self.instance.janelas_tempo[self.end]
        depot_time = max(raw_depot, depot_earliest)
        state.window_violation += max(0.0, depot_time - depot_latest)
        duration_violation = 0.0
        max_duration = getattr(self.instance, "tempo_maximo_rota_segundos", None)
        if max_duration:
            duration_violation = max(0.0, depot_time - max_duration)
        violations = (
            state.window_violation
            + state.precedence_violations * 100
            + state.ride_time_violation
            + duration_violation
            + state.capacity_violations * 10
        )
        return (
            violations * 100000.0
            + state.distance
            + depot_time * 2.0
            + state.waiting
        )
