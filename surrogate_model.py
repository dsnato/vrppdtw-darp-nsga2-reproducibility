from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Iterable, List, Sequence


@dataclass
class SurrogatePrediction:
    distance: float
    violation: float
    feasible_probability: float
    confidence: float


class SimpleKnnSurrogate:
    """Modelo substituto simples para estimar distancia, violacao e viabilidade.

    A implementacao evita dependencias externas. Ela usa features normalizadas e
    media ponderada dos k vizinhos mais proximos avaliados completamente.
    """

    def __init__(self, k: int = 7, min_samples: int = 20) -> None:
        self.k = k
        self.min_samples = min_samples
        self.features: list[list[float]] = []
        self.targets: list[tuple[float, float, float]] = []
        self.feature_min: list[float] = []
        self.feature_max: list[float] = []
        self.prediction_errors: list[dict] = []
        self.predictions = 0
        self.real_evaluations_saved = 0

    def ready(self) -> bool:
        return len(self.features) >= self.min_samples

    def add_sample(self, features: Sequence[float], distance: float, violation: float, feasible: bool) -> None:
        self.features.append([float(v) for v in features])
        self.targets.append((float(distance), float(violation), 1.0 if feasible else 0.0))
        self._refresh_ranges()

    def add_error(self, prediction: SurrogatePrediction, distance: float, violation: float, feasible: bool) -> None:
        self.prediction_errors.append(
            {
                "distance_abs_error": abs(prediction.distance - distance),
                "violation_abs_error": abs(prediction.violation - violation),
                "feasible_hit": int((prediction.feasible_probability >= 0.5) == bool(feasible)),
            }
        )
        if len(self.prediction_errors) > 500:
            self.prediction_errors = self.prediction_errors[-500:]

    def error_summary(self) -> dict:
        if not self.prediction_errors:
            return {
                "distance_mae": None,
                "violation_mae": None,
                "feasibility_accuracy": None,
                "predictions": self.predictions,
                "saved_evaluations": self.real_evaluations_saved,
            }
        n = len(self.prediction_errors)
        return {
            "distance_mae": sum(e["distance_abs_error"] for e in self.prediction_errors) / n,
            "violation_mae": sum(e["violation_abs_error"] for e in self.prediction_errors) / n,
            "feasibility_accuracy": sum(e["feasible_hit"] for e in self.prediction_errors) / n,
            "predictions": self.predictions,
            "saved_evaluations": self.real_evaluations_saved,
        }

    def predict(self, features: Sequence[float]) -> SurrogatePrediction:
        if not self.ready():
            return SurrogatePrediction(math.inf, math.inf, 0.0, 0.0)

        self.predictions += 1
        normalized = self._normalize(features)
        distances = []
        for idx, known in enumerate(self.features):
            known_norm = self._normalize(known)
            dist = math.sqrt(sum((a - b) ** 2 for a, b in zip(normalized, known_norm)))
            distances.append((dist, idx))
        distances.sort(key=lambda item: item[0])
        neighbors = distances[: min(self.k, len(distances))]

        weights = []
        for dist, _ in neighbors:
            weights.append(1.0 / (dist + 1e-9))
        weight_sum = sum(weights) or 1.0

        distance_pred = 0.0
        violation_pred = 0.0
        feasible_prob = 0.0
        for weight, (_, idx) in zip(weights, neighbors):
            target = self.targets[idx]
            distance_pred += weight * target[0]
            violation_pred += weight * target[1]
            feasible_prob += weight * target[2]

        nearest = neighbors[0][0] if neighbors else math.inf
        confidence = 1.0 / (1.0 + nearest)
        return SurrogatePrediction(
            distance=distance_pred / weight_sum,
            violation=violation_pred / weight_sum,
            feasible_probability=feasible_prob / weight_sum,
            confidence=confidence,
        )

    def _refresh_ranges(self) -> None:
        if not self.features:
            return
        width = len(self.features[0])
        self.feature_min = [min(row[i] for row in self.features) for i in range(width)]
        self.feature_max = [max(row[i] for row in self.features) for i in range(width)]

    def _normalize(self, features: Sequence[float]) -> list[float]:
        if not self.feature_min:
            return [float(v) for v in features]
        normalized = []
        for i, value in enumerate(features):
            lo = self.feature_min[i]
            hi = self.feature_max[i]
            if abs(hi - lo) < 1e-12:
                normalized.append(0.0)
            else:
                normalized.append((float(value) - lo) / (hi - lo))
        return normalized


def chromosome_features(chromosome: Sequence[int], instance, pairs: dict[int, int]) -> list[float]:
    if not chromosome:
        return [0.0] * 12

    matrix = instance.distance_matrix
    depot = getattr(instance, "start_depot_id", 0)
    pickups = [node for node in chromosome if node in pairs]
    deliveries = [pairs[pickup] for pickup in pickups if pickup in pairs]

    sequential = 0.0
    prev = depot
    for node in chromosome:
        sequential += float(matrix[prev][node])
        prev = node
    sequential += float(matrix[prev][depot])

    pd_distances = [float(matrix[p][pairs[p]]) for p in pickups if p in pairs]
    depot_pickup = [float(matrix[depot][p]) for p in pickups]
    delivery_depot = [float(matrix[d][depot]) for d in deliveries]
    pickup_windows = [instance.janelas_tempo[p] for p in pickups]
    delivery_windows = [instance.janelas_tempo[d] for d in deliveries]
    windows = pickup_windows + delivery_windows
    slacks = [latest - earliest for earliest, latest in windows]
    earliest_values = [earliest for earliest, _ in windows]
    latest_values = [latest for _, latest in windows]
    demands = [max(0, instance.demandas[p]) for p in pickups]

    temporal_inversions = 0
    last_earliest = -math.inf
    for node in chromosome:
        earliest = instance.janelas_tempo[node][0]
        if earliest < last_earliest:
            temporal_inversions += 1
        last_earliest = earliest

    coords = [instance.nodes[node] for node in chromosome]
    xs = [node.x for node in coords]
    ys = [node.y for node in coords]
    spread = (max(xs) - min(xs) if xs else 0.0) + (max(ys) - min(ys) if ys else 0.0)

    def avg(values: Iterable[float]) -> float:
        values = list(values)
        return sum(values) / len(values) if values else 0.0

    return [
        float(len(chromosome)),
        float(len(pickups)),
        sequential,
        avg(pd_distances),
        avg(depot_pickup),
        avg(delivery_depot),
        avg(slacks),
        avg(earliest_values),
        avg(latest_values),
        float(sum(demands)),
        float(temporal_inversions),
        spread,
    ]
