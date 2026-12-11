from __future__ import annotations

from dataclasses import asdict, dataclass
from typing import List

from decodificador_v3 import decodificar_solucao
from src.passenger_service_metrics import calculate_passenger_service_metrics


@dataclass(frozen=True)
class ConstraintEvaluation:
    total_distance: float
    total_constraint_violation: float
    time_window_violation: float
    capacity_violation: float
    route_duration_violation: float
    precedence_violation: float
    ride_time_violation: float
    fleet_violation: float
    unserved_requests: int
    waiting_time: float
    total_time: float
    vehicles_used: int
    total_ride_time: float
    total_direct_travel_time: float
    total_excess_ride_time: float
    max_excess_ride_time: float
    total_preferred_time_deviation: float
    total_passenger_inconvenience: float
    max_passenger_inconvenience: float
    worst_ride_time_ratio: float
    is_feasible: bool
    routes: List[List[int]]

    def objectives(self) -> tuple[float, float]:
        return (self.total_distance, self.total_constraint_violation)

    def to_dict(self) -> dict:
        return asdict(self)


def evaluate_chromosome_2obj(chromosome: List[int], instance) -> ConstraintEvaluation:
    decoded = decodificar_solucao(chromosome, instance, debug=False)
    passenger = calculate_passenger_service_metrics(instance, decoded.rotas)
    served_pickups = {
        node
        for route in decoded.rotas
        for node in route.nos
        if instance.eh_coleta(node)
    }
    unserved_requests = max(0, len(instance.requests) - len(served_pickups))
    unserved_penalty = unserved_requests * 1000.0
    total_constraint_violation = float(decoded.total_violacoes + unserved_penalty)

    return ConstraintEvaluation(
        total_distance=float(decoded.distancia_total),
        total_constraint_violation=total_constraint_violation,
        time_window_violation=float(decoded.violacoes_janela_tempo_total),
        capacity_violation=float(decoded.violacoes_capacidade_total),
        route_duration_violation=float(decoded.violacoes_duracao_rota_total),
        precedence_violation=float(decoded.violacoes_precedencia_total),
        ride_time_violation=float(decoded.violacoes_tempo_atendimento_total),
        fleet_violation=float(decoded.violacoes_frota_total),
        unserved_requests=unserved_requests,
        waiting_time=float(sum(route.tempo_espera_total for route in decoded.rotas)),
        total_time=float(sum(route.tempo_total for route in decoded.rotas)),
        vehicles_used=int(decoded.num_rotas_usadas),
        total_ride_time=passenger.total_ride_time,
        total_direct_travel_time=passenger.total_direct_travel_time,
        total_excess_ride_time=passenger.total_excess_ride_time,
        max_excess_ride_time=passenger.max_excess_ride_time,
        total_preferred_time_deviation=passenger.total_preferred_time_deviation,
        total_passenger_inconvenience=passenger.total_passenger_inconvenience,
        max_passenger_inconvenience=passenger.max_passenger_inconvenience,
        worst_ride_time_ratio=passenger.worst_ride_time_ratio,
        is_feasible=bool(decoded.eh_viavel and unserved_requests == 0),
        routes=[route.nos for route in decoded.rotas],
    )


def constraint_dominates(a: ConstraintEvaluation, b: ConstraintEvaluation) -> bool:
    if a.is_feasible != b.is_feasible:
        return a.is_feasible

    if not a.is_feasible and not b.is_feasible:
        if abs(a.total_constraint_violation - b.total_constraint_violation) > 1e-9:
            return a.total_constraint_violation < b.total_constraint_violation
        return a.total_distance < b.total_distance

    obj_a = a.objectives()
    obj_b = b.objectives()
    return all(x <= y for x, y in zip(obj_a, obj_b)) and any(x < y for x, y in zip(obj_a, obj_b))
