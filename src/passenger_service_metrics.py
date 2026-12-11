from __future__ import annotations

from dataclasses import asdict, dataclass
from typing import Iterable


@dataclass(frozen=True)
class PassengerServiceMetrics:
    total_ride_time: float
    total_direct_travel_time: float
    total_excess_ride_time: float
    max_excess_ride_time: float
    total_preferred_time_deviation: float
    total_passenger_inconvenience: float
    max_passenger_inconvenience: float
    worst_ride_time_ratio: float
    passengers_evaluated: int
    zero_direct_time_requests: int
    requests_without_preferred_window: int

    def to_dict(self) -> dict:
        return asdict(self)


def calculate_passenger_service_metrics(
    instance,
    routes: Iterable,
    tolerance: float = 1e-9,
) -> PassengerServiceMetrics:
    """Calcula qualidade de servico a partir dos horarios das rotas decodificadas.

    O tempo embarcado vai da saida do pickup ao inicio do atendimento no delivery,
    conforme a semantica de ride time do DARP. O excesso compara esse valor com a
    viagem direta na matriz de tempo da propria instancia.
    """
    ride_times: list[float] = []
    direct_times: list[float] = []
    excesses: list[float] = []
    ratios: list[float] = []
    zero_direct = 0
    service_starts: dict[int, float] = {}
    excess_by_pickup: dict[int, float] = {}

    for route in routes:
        pickup_departures: dict[int, float] = {}
        for position, node in enumerate(route.nos):
            if instance.eh_depot(node):
                continue
            service_start = float(route.perfil_tempo[position])
            service_starts[node] = service_start
            if instance.eh_coleta(node):
                pickup_departures[node] = service_start + float(
                    instance.nodes[node].service_time
                )
                continue
            if not instance.eh_entrega(node):
                continue

            pickup = instance.pares_entrega_coleta[node]
            if pickup not in pickup_departures:
                continue
            ride_time = max(0.0, service_start - pickup_departures[pickup])
            direct_time = max(0.0, float(instance.time_matrix[pickup][node]))
            excess = max(0.0, ride_time - direct_time)
            ride_times.append(ride_time)
            direct_times.append(direct_time)
            excesses.append(excess)
            excess_by_pickup[pickup] = excess
            if direct_time <= tolerance:
                zero_direct += 1
            else:
                ratios.append(ride_time / direct_time)

    deviations: list[float] = []
    inconveniences: list[float] = []
    without_preferred_window = 0
    horizon = float(instance.planning_horizon)
    for request in instance.requests:
        pickup_window = instance.janelas_tempo[request.pickup_id]
        delivery_window = instance.janelas_tempo[request.delivery_id]
        pickup_width = float(pickup_window[1] - pickup_window[0])
        delivery_width = float(delivery_window[1] - delivery_window[0])
        narrowest = min(pickup_width, delivery_width)
        if narrowest >= horizon - tolerance:
            deviation = 0.0
            without_preferred_window += 1
        else:
            preferred_node = (
                request.pickup_id if pickup_width <= delivery_width else request.delivery_id
            )
            window = instance.janelas_tempo[preferred_node]
            preferred_time = (float(window[0]) + float(window[1])) / 2.0
            deviation = abs(service_starts.get(preferred_node, preferred_time) - preferred_time)
        deviations.append(deviation)
        inconveniences.append(excess_by_pickup.get(request.pickup_id, 0.0) + deviation)

    return PassengerServiceMetrics(
        total_ride_time=sum(ride_times),
        total_direct_travel_time=sum(direct_times),
        total_excess_ride_time=sum(excesses),
        max_excess_ride_time=max(excesses, default=0.0),
        total_preferred_time_deviation=sum(deviations),
        total_passenger_inconvenience=sum(inconveniences),
        max_passenger_inconvenience=max(inconveniences, default=0.0),
        worst_ride_time_ratio=max(ratios, default=1.0),
        passengers_evaluated=len(ride_times),
        zero_direct_time_requests=zero_direct,
        requests_without_preferred_window=without_preferred_window,
    )
