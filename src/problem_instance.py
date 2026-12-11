from __future__ import annotations

from dataclasses import dataclass, field
from math import sqrt
from typing import Dict, List, Optional

import numpy as np


@dataclass(frozen=True)
class Node:
    id: int
    x: float
    y: float
    service_time: float
    demand: int
    earliest: float
    latest: float


@dataclass(frozen=True)
class Request:
    pickup_id: int
    delivery_id: int


@dataclass
class ProblemInstance:
    nodes: Dict[int, Node]
    requests: List[Request]
    vehicle_capacity: int
    num_vehicles: int
    planning_horizon: float
    max_route_duration: float
    distance_matrix: np.ndarray
    time_matrix: Optional[np.ndarray] = None
    name: str = "Cordeau PDPTW"
    start_depot_id: int = 0
    end_depot_id: Optional[int] = None
    max_ride_time: float = 900.0
    source_path: Optional[str] = None
    metadata: Dict = field(default_factory=dict)

    def __post_init__(self) -> None:
        if self.end_depot_id is None:
            self.end_depot_id = self.start_depot_id

        self.nodes = dict(sorted(self.nodes.items()))
        self.requests = list(self.requests)
        self.distance_matrix = np.asarray(self.distance_matrix, dtype=float)
        if self.time_matrix is None:
            self.time_matrix = self.distance_matrix
        else:
            self.time_matrix = np.asarray(self.time_matrix, dtype=float)

        self.num_nos = len(self.nodes)
        self.num_requisicoes = len(self.requests)
        self.num_veiculos = self.num_vehicles
        self.capacidade_veiculo = self.vehicle_capacity
        self.capacidade = self.vehicle_capacity
        self.tempo_max_atendimento = self.max_ride_time
        self.tempo_maximo_rota_segundos = self.max_route_duration
        self.tempo_servico = 0.0

        self.pares_coleta_entrega = {
            request.pickup_id: request.delivery_id for request in self.requests
        }
        self.pares_entrega_coleta = {
            request.delivery_id: request.pickup_id for request in self.requests
        }
        self.demandas = {node_id: node.demand for node_id, node in self.nodes.items()}
        self.janelas_tempo = {
            node_id: (node.earliest, node.latest) for node_id, node in self.nodes.items()
        }
        self.tempo_servico_segundos = {
            node_id: node.service_time for node_id, node in self.nodes.items()
        }

    @property
    def node_ids(self) -> List[int]:
        return list(self.nodes.keys())

    @property
    def customer_node_ids(self) -> List[int]:
        depots = {self.start_depot_id, self.end_depot_id}
        return [node_id for node_id in self.nodes if node_id not in depots]

    @property
    def pickup_ids(self) -> List[int]:
        return [request.pickup_id for request in self.requests]

    @property
    def delivery_ids(self) -> List[int]:
        return [request.delivery_id for request in self.requests]

    def eh_coleta(self, no: int) -> bool:
        return no in self.pares_coleta_entrega

    def eh_entrega(self, no: int) -> bool:
        return no in self.pares_entrega_coleta

    def eh_delivery(self, no: int) -> bool:
        return self.eh_entrega(no)

    def eh_depot(self, no: int) -> bool:
        return no in {self.start_depot_id, self.end_depot_id}

    def obter_matriz_distancia(self) -> np.ndarray:
        return self.distance_matrix

    def obter_matriz_tempo(self) -> np.ndarray:
        return self.time_matrix

    def service_time_for(self, node_id: int) -> float:
        return self.nodes[node_id].service_time


def build_distance_matrix(nodes: Dict[int, Node]) -> np.ndarray:
    max_id = max(nodes) if nodes else 0
    matrix = np.zeros((max_id + 1, max_id + 1), dtype=float)

    for i, node_i in nodes.items():
        for j, node_j in nodes.items():
            matrix[i, j] = sqrt((node_i.x - node_j.x) ** 2 + (node_i.y - node_j.y) ** 2)

    return matrix
