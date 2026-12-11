from __future__ import annotations

import argparse
import json
import math
import random
import statistics
from pathlib import Path
from typing import List

from nsga2_v6_advanced import (
    EvaluationBudgetReached,
    NSGA2Advanced,
    SolucaoAvancada,
    calculate_population_diversity,
    ox_with_pairs,
    pair_relocation_mutation,
    pair_swap_mutation,
    route_segment_mutation,
    salvar_results_advanced,
)
from surrogate_model import SimpleKnnSurrogate, chromosome_features
from src.instance_readers.cordeau_reader import read_cordeau_instance


class NSGA2ConstraintSurrogate(NSGA2Advanced):
    """NSGA-II experimental com 2 objetivos, restricoes adaptativas e surrogate."""

    def __init__(
        self,
        *args,
        surrogate_min_samples: int = 30,
        surrogate_k: int = 7,
        surrogate_filter_rate: float = 0.35,
        surrogate_random_audit: float = 0.15,
        surrogate_prefilter_refinement: bool = True,
        surrogate_refinement_audit: float = 0.10,
        surrogate_prefilter_min_confidence: float = 0.45,
        surrogate_prefilter_distance_margin: float = 1.04,
        surrogate_prefilter_violation_margin: float = 1.10,
        surrogate_prefilter_start_ratio: float = 0.50,
        surrogate_prefilter_max_skips_per_gen: int | None = None,
        surrogate_final_max_queries_per_gen: int | None = None,
        surrogate_activation_mode: str = "always",
        surrogate_activation_warmup_ratio: float = 0.35,
        surrogate_activation_patience: int = 4,
        surrogate_activation_feasible_threshold: float = 0.70,
        surrogate_activation_improvement_tolerance: float = 1e-3,
        surrogate_activation_diversity_threshold: float = 0.55,
        surrogate_large_instance_requests: int = 48,
        surrogate_large_filter_multiplier: float = 0.70,
        surrogate_high_diversity_filter_multiplier: float = 0.75,
        surrogate_low_diversity_filter_multiplier: float = 1.15,
        local_search_activation_mode: str = "always",
        local_search_activation_warmup_ratio: float = 0.35,
        local_search_activation_patience: int = 3,
        local_search_activation_diversity_threshold: float = 0.60,
        local_search_activation_improvement_tolerance: float = 1e-3,
        local_search_min_requests: int = 0,
        local_search_max_requests: int = 0,
        objective_mode: str = "distance_violation",
        selection_pressure_mode: str = "uniform",
        selection_pressure_gain: float = 0.35,
        selection_pressure_smoothing: float = 0.40,
        selection_pressure_min_weight: float = 0.60,
        selection_pressure_max_weight: float = 1.40,
        selection_pressure_feasible_threshold: float = 0.50,
        selection_pressure_tolerance: float = 1e-4,
        environmental_selection_mode: str = "crowding",
        environmental_credit_exploration: float = 0.20,
        fleet_reduction_rate: float = 0.0,
        fleet_reduction_max_sources: int = 2,
        fleet_reduction_position_limit: int = 3,
        **kwargs,
    ):
        super().__init__(*args, **kwargs)
        if objective_mode not in {
            "distance_violation",
            "distance_inconvenience",
            "vehicles_distance",
        }:
            raise ValueError(f"Modo de objetivos desconhecido: {objective_mode}")
        self.objective_mode = objective_mode
        if selection_pressure_mode not in {"uniform", "adaptive"}:
            raise ValueError(
                "selection_pressure_mode deve ser 'uniform' ou 'adaptive'"
            )
        self.selection_pressure_mode = selection_pressure_mode
        self.selection_pressure_gain = max(0.0, float(selection_pressure_gain))
        self.selection_pressure_smoothing = min(
            1.0, max(0.0, float(selection_pressure_smoothing))
        )
        self.selection_pressure_min_weight = max(
            0.05, float(selection_pressure_min_weight)
        )
        self.selection_pressure_max_weight = max(
            self.selection_pressure_min_weight,
            float(selection_pressure_max_weight),
        )
        self.selection_pressure_feasible_threshold = min(
            1.0, max(0.0, float(selection_pressure_feasible_threshold))
        )
        self.selection_pressure_tolerance = max(
            0.0, float(selection_pressure_tolerance)
        )
        self.selection_pressure_weights = {"distance": 1.0, "second": 1.0}
        self.selection_pressure_stagnation = {"distance": 0, "second": 0}
        self.selection_pressure_best = {"distance": math.inf, "second": math.inf}
        self.selection_pressure_log: list[dict] = []
        if environmental_selection_mode not in {
            "crowding",
            "hypervolume",
            "hypervolume_extremes",
            "online_credit",
        }:
            raise ValueError(
                "environmental_selection_mode deve ser 'crowding', "
                "'hypervolume', 'hypervolume_extremes' ou 'online_credit'"
            )
        self.environmental_selection_mode = environmental_selection_mode
        self.hypervolume_selection_events = 0
        self.hypervolume_selected_points = 0
        self.environmental_credit_exploration = max(
            0.0, float(environmental_credit_exploration)
        )
        self.environmental_credit = {"crowding": 0.0, "hypervolume": 0.0}
        self.environmental_credit_counts = {"crowding": 0, "hypervolume": 0}
        self.environmental_credit_rewards = {"crowding": 0.0, "hypervolume": 0.0}
        self.environmental_credit_log: list[dict] = []
        self._pending_environmental_credit: dict | None = None
        self._generation_environmental_choices: list[str] = []
        self.fleet_reduction_rate = min(1.0, max(0.0, float(fleet_reduction_rate)))
        self.fleet_reduction_max_sources = max(1, int(fleet_reduction_max_sources))
        self.fleet_reduction_position_limit = max(1, int(fleet_reduction_position_limit))
        self.fleet_reduction_attempts = 0
        self.fleet_reduction_successes = 0
        self.surrogate = SimpleKnnSurrogate(k=surrogate_k, min_samples=surrogate_min_samples)
        self.surrogate_filter_rate = surrogate_filter_rate
        self.surrogate_random_audit = surrogate_random_audit
        self.surrogate_prefilter_refinement = surrogate_prefilter_refinement
        self.surrogate_refinement_audit = surrogate_refinement_audit
        self.surrogate_prefilter_min_confidence = surrogate_prefilter_min_confidence
        self.surrogate_prefilter_distance_margin = surrogate_prefilter_distance_margin
        self.surrogate_prefilter_violation_margin = surrogate_prefilter_violation_margin
        self.surrogate_prefilter_start_ratio = surrogate_prefilter_start_ratio
        if surrogate_activation_mode == "selective":
            surrogate_activation_mode = "adaptive"
        self.surrogate_activation_mode = surrogate_activation_mode
        self.surrogate_activation_warmup_ratio = surrogate_activation_warmup_ratio
        self.surrogate_activation_patience = surrogate_activation_patience
        self.surrogate_activation_feasible_threshold = surrogate_activation_feasible_threshold
        self.surrogate_activation_improvement_tolerance = surrogate_activation_improvement_tolerance
        self.surrogate_activation_diversity_threshold = surrogate_activation_diversity_threshold
        self.surrogate_large_instance_requests = surrogate_large_instance_requests
        self.surrogate_large_filter_multiplier = surrogate_large_filter_multiplier
        self.surrogate_high_diversity_filter_multiplier = surrogate_high_diversity_filter_multiplier
        self.surrogate_low_diversity_filter_multiplier = surrogate_low_diversity_filter_multiplier
        self.local_search_activation_mode = local_search_activation_mode
        self.local_search_activation_warmup_ratio = local_search_activation_warmup_ratio
        self.local_search_activation_patience = local_search_activation_patience
        self.local_search_activation_diversity_threshold = local_search_activation_diversity_threshold
        self.local_search_activation_improvement_tolerance = local_search_activation_improvement_tolerance
        self.local_search_min_requests = local_search_min_requests
        self.local_search_max_requests = local_search_max_requests
        self.surrogate_prefilter_max_skips_per_gen = (
            surrogate_prefilter_max_skips_per_gen
            if surrogate_prefilter_max_skips_per_gen is not None
            else max(1, self.pop_size // 5)
        )
        if surrogate_final_max_queries_per_gen is None:
            self.surrogate_final_max_queries_per_gen = max(1, self.pop_size)
        elif surrogate_final_max_queries_per_gen <= 0:
            self.surrogate_final_max_queries_per_gen = 10**12
        else:
            self.surrogate_final_max_queries_per_gen = surrogate_final_max_queries_per_gen
        self.surrogate_filtered = 0
        self.surrogate_audited = 0
        self.surrogate_refinement_filtered = 0
        self.surrogate_final_filtered = 0
        self.surrogate_refinements_skipped = 0
        self.surrogate_final_queries_skipped = 0
        self._surrogate_current_generation = 0
        self._surrogate_refinement_skips_this_gen = 0
        self._surrogate_final_queries_this_gen = 0
        self._surrogate_enabled_this_gen = surrogate_activation_mode == "always"
        self._surrogate_stagnation_count = 0
        self._surrogate_best_distance_seen = float("inf")
        self._surrogate_last_activation_reason = "always" if self._surrogate_enabled_this_gen else "warmup"
        self._surrogate_last_diversity = 1.0
        self._surrogate_effective_filter_rate = surrogate_filter_rate
        self._surrogate_model_version = 0
        self._surrogate_prediction_cache = {}
        self._local_search_enabled_this_gen = local_search_activation_mode == "always"
        self._local_search_stagnation_count = 0
        self._local_search_best_distance_seen = float("inf")
        self._local_search_last_activation_reason = "always" if self._local_search_enabled_this_gen else "warmup"
        self.local_search_active_generations = 0
        self.local_search_inactive_generations = 0
        self.local_search_calls_skipped_by_gate = 0
        self.surrogate_cache_hits = 0
        self.surrogate_cache_misses = 0
        self.surrogate_inactive_generations = 0
        self.surrogate_calls_skipped_by_gate = 0
        self.surrogate_active_generations = 0
        self.surrogate_filter_events = []
        self.execution_log["parameters"]["algorithm"] = "NSGA-II Constraint Surrogate 2-objective"
        self.execution_log["parameters"]["objective_mode"] = objective_mode
        objective_labels = {
            "distance_inconvenience": ["distance", "passenger_inconvenience"],
            "distance_violation": ["distance", "weighted_violations"],
            "vehicles_distance": ["vehicles_used", "distance"],
        }
        self.execution_log["parameters"]["objectives"] = objective_labels[
            objective_mode
        ]
        self.execution_log["parameters"]["surrogate_model"] = "simple_knn"
        self.execution_log["parameters"]["surrogate_k"] = surrogate_k
        self.execution_log["parameters"]["surrogate_min_samples"] = surrogate_min_samples
        self.execution_log["parameters"]["surrogate_filter_rate"] = surrogate_filter_rate
        self.execution_log["parameters"]["selection_pressure_mode"] = (
            selection_pressure_mode
        )
        self.execution_log["parameters"]["environmental_selection_mode"] = (
            environmental_selection_mode
        )
        self.execution_log["parameters"]["fleet_reduction_rate"] = (
            self.fleet_reduction_rate
        )
        self.execution_log["parameters"]["fleet_reduction_max_sources"] = (
            self.fleet_reduction_max_sources
        )
        self.execution_log["parameters"]["fleet_reduction_position_limit"] = (
            self.fleet_reduction_position_limit
        )
        self.execution_log["parameters"]["surrogate_prefilter_refinement"] = surrogate_prefilter_refinement
        self.execution_log["parameters"]["surrogate_refinement_audit"] = surrogate_refinement_audit
        self.execution_log["parameters"]["surrogate_prefilter_min_confidence"] = surrogate_prefilter_min_confidence
        self.execution_log["parameters"]["surrogate_prefilter_distance_margin"] = surrogate_prefilter_distance_margin
        self.execution_log["parameters"]["surrogate_prefilter_violation_margin"] = surrogate_prefilter_violation_margin
        self.execution_log["parameters"]["surrogate_prefilter_start_ratio"] = surrogate_prefilter_start_ratio
        self.execution_log["parameters"]["surrogate_prefilter_max_skips_per_gen"] = self.surrogate_prefilter_max_skips_per_gen
        self.execution_log["parameters"]["surrogate_final_max_queries_per_gen"] = self.surrogate_final_max_queries_per_gen
        self.execution_log["parameters"]["surrogate_activation_mode"] = surrogate_activation_mode
        self.execution_log["parameters"]["surrogate_activation_warmup_ratio"] = surrogate_activation_warmup_ratio
        self.execution_log["parameters"]["surrogate_activation_patience"] = surrogate_activation_patience
        self.execution_log["parameters"]["surrogate_activation_feasible_threshold"] = surrogate_activation_feasible_threshold
        self.execution_log["parameters"]["surrogate_activation_improvement_tolerance"] = surrogate_activation_improvement_tolerance
        self.execution_log["parameters"]["surrogate_activation_diversity_threshold"] = surrogate_activation_diversity_threshold
        self.execution_log["parameters"]["surrogate_large_instance_requests"] = surrogate_large_instance_requests
        self.execution_log["parameters"]["surrogate_large_filter_multiplier"] = surrogate_large_filter_multiplier
        self.execution_log["parameters"]["surrogate_high_diversity_filter_multiplier"] = surrogate_high_diversity_filter_multiplier
        self.execution_log["parameters"]["surrogate_low_diversity_filter_multiplier"] = surrogate_low_diversity_filter_multiplier
        self.execution_log["parameters"]["surrogate_distance_tolerance"] = 1.03
        self.execution_log["parameters"]["local_search_activation_mode"] = local_search_activation_mode
        self.execution_log["parameters"]["local_search_activation_warmup_ratio"] = local_search_activation_warmup_ratio
        self.execution_log["parameters"]["local_search_activation_patience"] = local_search_activation_patience
        self.execution_log["parameters"]["local_search_activation_diversity_threshold"] = local_search_activation_diversity_threshold
        self.execution_log["parameters"]["local_search_activation_improvement_tolerance"] = local_search_activation_improvement_tolerance
        self.execution_log["parameters"]["local_search_min_requests"] = local_search_min_requests
        self.execution_log["parameters"]["local_search_max_requests"] = local_search_max_requests

    def _record_surrogate_filter_event(
        self,
        *,
        stage: str,
        cromossomo: List[int],
        prediction,
        violation_threshold: float,
        distance_threshold: float,
        reason: str,
    ) -> None:
        if len(self.surrogate_filter_events) >= 200:
            return
        self.surrogate_filter_events.append({
            "generation": self._surrogate_current_generation,
            "stage": stage,
            "reason": reason,
            "chromosome": list(cromossomo),
            "prediction": {
                "distance": float(round(prediction.distance, 6)),
                "violation": float(round(prediction.violation, 6)),
                "feasible_probability": float(round(prediction.feasible_probability, 6)),
                "confidence": float(round(prediction.confidence, 6)),
            },
            "thresholds": {
                "distance": float(round(distance_threshold, 6)),
                "violation": float(round(violation_threshold, 6)),
            },
            "effective_filter_rate": float(round(self._surrogate_effective_filter_rate, 6)),
        })

    def objetivos_2d(self, sol: SolucaoAvancada) -> tuple[float, float]:
        if self.objective_mode == "vehicles_distance":
            return (float(sol.num_rotas), float(sol.distancia))
        second = (
            sol.inconveniencia_passageiro
            if self.objective_mode == "distance_inconvenience"
            else sol.violacoes_ponderado
        )
        return (sol.distancia, second)

    def avaliar_solucao(self, cromossomo: List[int]) -> SolucaoAvancada:
        was_cached = tuple(cromossomo) in self.cache_avaliacoes
        sol = super().avaliar_solucao(cromossomo)
        if not was_cached:
            features = chromosome_features(cromossomo, self.inst, self.pairs)
            self.surrogate.add_sample(features, sol.distancia, sol.violacoes_ponderado, sol.viavel)
            self._surrogate_model_version += 1
            if len(self._surrogate_prediction_cache) > self.pop_size * 20:
                self._surrogate_prediction_cache.clear()
        return sol

    def domina(self, a: SolucaoAvancada, b: SolucaoAvancada) -> bool:
        """Constraint-domination focada em distancia e violacao ponderada."""
        if a.viavel != b.viavel:
            return a.viavel

        if not a.viavel and not b.viavel:
            if abs(a.violacoes_ponderado - b.violacoes_ponderado) > 1e-9:
                return a.violacoes_ponderado < b.violacoes_ponderado
            return a.distancia < b.distancia

        obj_a = self.objetivos_2d(a)
        obj_b = self.objetivos_2d(b)
        return all(x <= y for x, y in zip(obj_a, obj_b)) and any(x < y for x, y in zip(obj_a, obj_b))

    def calcular_crowding_distance(self, populacao: List[SolucaoAvancada], indices: List[int]):
        for idx in indices:
            populacao[idx].crowding_distance = 0.0
        if self.objective_mode == "vehicles_distance":
            objective_names = ["num_rotas", "distancia"]
            objective_weights = {
                "num_rotas": self.selection_pressure_weights["second"],
                "distancia": self.selection_pressure_weights["distance"],
            }
        else:
            second_objective = (
                "inconveniencia_passageiro"
                if self.objective_mode == "distance_inconvenience"
                else "violacoes_ponderado"
            )
            objective_names = ["distancia", second_objective]
            objective_weights = {
                "distancia": self.selection_pressure_weights["distance"],
                second_objective: self.selection_pressure_weights["second"],
            }
        for obj_name in objective_names:
            indices_ord = sorted(indices, key=lambda i: getattr(populacao[i], obj_name))
            populacao[indices_ord[0]].crowding_distance = float("inf")
            populacao[indices_ord[-1]].crowding_distance = float("inf")
            obj_min = getattr(populacao[indices_ord[0]], obj_name)
            obj_max = getattr(populacao[indices_ord[-1]], obj_name)
            if abs(obj_max - obj_min) < 1e-12:
                continue
            for pos in range(1, len(indices_ord) - 1):
                curr = indices_ord[pos]
                prev_i = indices_ord[pos - 1]
                next_i = indices_ord[pos + 1]
                populacao[curr].crowding_distance += objective_weights[obj_name] * (
                    getattr(populacao[next_i], obj_name) - getattr(populacao[prev_i], obj_name)
                ) / (obj_max - obj_min)

    def _route_blocks_from_solution(self, sol: SolucaoAvancada) -> list[list[list[int]]]:
        """Extrai blocos pickup-delivery por rota a partir de uma solucao avaliada."""
        route_blocks: list[list[list[int]]] = []
        for route in sol.rotas:
            blocks: list[list[int]] = []
            for node in route:
                delivery = self.pairs.get(node)
                if delivery is not None and delivery in route:
                    blocks.append([node, delivery])
            if blocks:
                route_blocks.append(blocks)
        return route_blocks

    def _routes_blocks_to_chromosome(self, route_blocks: list[list[list[int]]]) -> list[int]:
        blocks = [block for route in route_blocks for block in route]
        return self._blocks_to_cromossomo(blocks)

    def _candidate_insertion_positions(
        self,
        route: list[list[int]],
        block: list[int],
    ) -> list[int]:
        positions = list(range(len(route) + 1))
        if len(positions) <= self.fleet_reduction_position_limit:
            return positions
        pickup = block[0]
        delivery = block[1]
        depot_start = getattr(self.inst, "start_depot_id", 0)
        depot_end = getattr(self.inst, "end_depot_id", depot_start)
        matrix = self.inst.distance_matrix

        def cost(position: int) -> float:
            previous_node = route[position - 1][1] if position > 0 else depot_start
            next_node = route[position][0] if position < len(route) else depot_end
            return float(
                matrix[previous_node][pickup]
                + matrix[pickup][delivery]
                + matrix[delivery][next_node]
                - matrix[previous_node][next_node]
            )

        return sorted(positions, key=cost)[: self.fleet_reduction_position_limit]

    def reduzir_frota_por_fusao(self, cromossomo: List[int]) -> List[int]:
        """Tenta eliminar uma rota reinserindo seus pares nas rotas restantes.

        Este operador e deliberadamente opt-in para a variante `vehicles_distance`.
        Ele consome avaliacoes reais ao comparar candidatos, preservando o
        orcamento experimental contabilizado pelo solver.
        """
        if self.objective_mode != "vehicles_distance":
            return cromossomo
        self.fleet_reduction_attempts += 1
        try:
            incumbent = self.avaliar_solucao(cromossomo)
        except EvaluationBudgetReached:
            return cromossomo
        if not incumbent.viavel or incumbent.num_rotas <= 1:
            return cromossomo
        route_blocks = self._route_blocks_from_solution(incumbent)
        if len(route_blocks) <= 1:
            return cromossomo

        source_order = sorted(
            range(len(route_blocks)),
            key=lambda index: (len(route_blocks[index]), index),
        )[: self.fleet_reduction_max_sources]

        for source_index in source_order:
            remaining = [
                [block.copy() for block in route]
                for index, route in enumerate(route_blocks)
                if index != source_index
            ]
            if not remaining:
                continue
            candidate_routes = remaining
            feasible_repair = True
            for block in route_blocks[source_index]:
                candidates: list[
                    tuple[
                        tuple[float, float, float, float],
                        list[list[list[int]]],
                        SolucaoAvancada,
                    ]
                ] = []
                for route_index, route in enumerate(candidate_routes):
                    for position in self._candidate_insertion_positions(route, block):
                        trial_routes = [
                            [item.copy() for item in trial_route]
                            for trial_route in candidate_routes
                        ]
                        trial_routes[route_index].insert(position, block.copy())
                        trial_chromosome = self._routes_blocks_to_chromosome(
                            trial_routes
                        )
                        try:
                            trial_solution = self.avaliar_solucao(trial_chromosome)
                        except EvaluationBudgetReached:
                            return cromossomo
                        rank = (
                            float(not trial_solution.viavel),
                            float(trial_solution.violacoes_ponderado),
                            float(trial_solution.num_rotas),
                            float(trial_solution.distancia),
                        )
                        candidates.append((rank, trial_routes, trial_solution))
                if not candidates:
                    feasible_repair = False
                    break
                candidates.sort(key=lambda item: item[0])
                _, candidate_routes, best_partial = candidates[0]
                if not best_partial.viavel:
                    feasible_repair = False
                    break
            if not feasible_repair:
                continue

            candidate_chromosome = self._routes_blocks_to_chromosome(candidate_routes)
            try:
                candidate = self.avaliar_solucao(candidate_chromosome)
            except EvaluationBudgetReached:
                return cromossomo
            if (
                candidate.viavel
                and candidate.num_rotas < incumbent.num_rotas
                and candidate.violacoes_ponderado <= incumbent.violacoes_ponderado + 1e-9
            ):
                self.fleet_reduction_successes += 1
                return candidate_chromosome

        return cromossomo

    def _update_selection_pressure(
        self, generation: int, population: List[SolucaoAvancada]
    ) -> None:
        if self.selection_pressure_mode == "uniform":
            self.selection_pressure_weights = {"distance": 1.0, "second": 1.0}
            return
        feasible = [solution for solution in population if solution.viavel]
        feasible_ratio = len(feasible) / max(1, len(population))
        if feasible_ratio < self.selection_pressure_feasible_threshold or not feasible:
            target = {"distance": 1.0, "second": 1.0}
            reason = "low_feasibility"
            scarcity = {"distance": 0.0, "second": 0.0}
        else:
            values = {
                "distance": [float(solution.distancia) for solution in feasible],
                "second": [float(self.objetivos_2d(solution)[1]) for solution in feasible],
            }
            scarcity = {
                name: 1.0 - len({round(value, 9) for value in objective_values})
                / len(objective_values)
                for name, objective_values in values.items()
            }
            for name, objective_values in values.items():
                best = min(objective_values)
                previous = self.selection_pressure_best[name]
                threshold = self.selection_pressure_tolerance * max(1.0, abs(previous))
                improved = math.isinf(previous) or best < previous - threshold
                self.selection_pressure_stagnation[name] = (
                    0 if improved else self.selection_pressure_stagnation[name] + 1
                )
                self.selection_pressure_best[name] = min(previous, best)
            signals = {
                name: min(1.0, self.selection_pressure_stagnation[name] / 4.0)
                + scarcity[name]
                for name in ("distance", "second")
            }
            raw = {
                name: 1.0 + self.selection_pressure_gain * signals[name]
                for name in ("distance", "second")
            }
            scale = 2.0 / sum(raw.values())
            target = {
                name: min(
                    self.selection_pressure_max_weight,
                    max(self.selection_pressure_min_weight, raw[name] * scale),
                )
                for name in ("distance", "second")
            }
            reason = "adaptive_signal"
        alpha = self.selection_pressure_smoothing
        blended = {
            name: (1.0 - alpha) * self.selection_pressure_weights[name]
            + alpha * target[name]
            for name in ("distance", "second")
        }
        scale = 2.0 / sum(blended.values())
        self.selection_pressure_weights = {
            name: blended[name] * scale for name in ("distance", "second")
        }
        self.selection_pressure_log.append(
            {
                "generation": generation,
                "reason": reason,
                "feasible_ratio": feasible_ratio,
                "distance_weight": self.selection_pressure_weights["distance"],
                "second_weight": self.selection_pressure_weights["second"],
                "distance_stagnation": self.selection_pressure_stagnation["distance"],
                "second_stagnation": self.selection_pressure_stagnation["second"],
                "distance_scarcity": scarcity["distance"],
                "second_scarcity": scarcity["second"],
            }
        )

    @staticmethod
    def _hypervolume_normalized_2d(points: list[tuple[float, float]]) -> float:
        if not points:
            return 0.0
        normalized = sorted(set(points))
        reference_x = 1.1
        reference_y = 1.1
        area = 0.0
        best_y = reference_y
        for index, (x, y) in enumerate(normalized):
            if y >= best_y:
                continue
            next_x = (
                normalized[index + 1][0]
                if index + 1 < len(normalized)
                else reference_x
            )
            area += max(0.0, next_x - x) * max(0.0, reference_y - y)
            best_y = y
        return area

    @classmethod
    def _hypervolume_2d(cls, points: list[tuple[float, float]]) -> float:
        if not points:
            return 0.0
        xs = [point[0] for point in points]
        ys = [point[1] for point in points]
        min_x, max_x = min(xs), max(xs)
        min_y, max_y = min(ys), max(ys)
        range_x = max(max_x - min_x, 1e-12)
        range_y = max(max_y - min_y, 1e-12)
        normalized = [
            ((x - min_x) / range_x, (y - min_y) / range_y)
            for x, y in points
        ]
        return cls._hypervolume_normalized_2d(normalized)

    def _select_partial_front(
        self,
        population: List[SolucaoAvancada],
        indices: List[int],
        slots: int,
    ) -> list[SolucaoAvancada]:
        self.calcular_crowding_distance(population, indices)
        active_mode = self._choose_environmental_mode()
        if not all(population[index].viavel for index in indices):
            active_mode = "crowding"
        self._generation_environmental_choices.append(active_mode)
        if (
            active_mode not in {"hypervolume", "hypervolume_extremes"}
            or slots <= 0
            or slots >= len(indices)
            or not all(population[index].viavel for index in indices)
        ):
            ordered = sorted(
                indices,
                key=lambda index: population[index].crowding_distance,
                reverse=True,
            )
            return [population[index] for index in ordered[:slots]]

        remaining = list(indices)
        protected: set[int] = set()
        if active_mode == "hypervolume_extremes":
            protected.add(
                min(indices, key=lambda index: population[index].distancia)
            )
            protected.add(
                min(
                    indices,
                    key=lambda index: self.objetivos_2d(population[index])[1],
                )
            )
            if len(protected) > slots:
                ordered = sorted(
                    protected,
                    key=lambda index: population[index].crowding_distance,
                    reverse=True,
                )
                return [population[index] for index in ordered[:slots]]
        while len(remaining) > slots:
            raw_points = [self.objetivos_2d(population[index]) for index in remaining]
            xs = [point[0] for point in raw_points]
            ys = [point[1] for point in raw_points]
            min_x, max_x = min(xs), max(xs)
            min_y, max_y = min(ys), max(ys)
            range_x = max(max_x - min_x, 1e-12)
            range_y = max(max_y - min_y, 1e-12)
            points = [
                ((x - min_x) / range_x, (y - min_y) / range_y)
                for x, y in raw_points
            ]
            total = self._hypervolume_normalized_2d(points)
            contributions = []
            for position, index in enumerate(remaining):
                without = points[:position] + points[position + 1 :]
                contribution = total - self._hypervolume_normalized_2d(without)
                contributions.append(
                    (contribution, population[index].crowding_distance, index)
                )
            removable = [
                item for item in contributions if item[2] not in protected
            ]
            _, _, remove_index = min(
                removable,
                key=lambda item: (item[0], item[1]),
            )
            remaining.remove(remove_index)
        self.hypervolume_selection_events += 1
        self.hypervolume_selected_points += len(remaining)
        return [population[index] for index in remaining]

    def _choose_environmental_mode(self) -> str:
        if self.environmental_selection_mode != "online_credit":
            return self.environmental_selection_mode
        untried = [
            name
            for name in ("crowding", "hypervolume")
            if self.environmental_credit_counts[name] == 0
        ]
        if untried:
            return untried[0]
        total = sum(self.environmental_credit_counts.values())
        scores = {}
        for name in ("crowding", "hypervolume"):
            count = self.environmental_credit_counts[name]
            mean = self.environmental_credit_rewards[name] / count
            bonus = self.environmental_credit_exploration * math.sqrt(
                math.log(total + 1.0) / count
            )
            scores[name] = mean + bonus
        return max(("crowding", "hypervolume"), key=lambda name: scores[name])

    def _environmental_snapshot(
        self, population: List[SolucaoAvancada]
    ) -> dict | None:
        feasible = [solution for solution in population if solution.viavel]
        if not feasible:
            return None
        diversity = calculate_population_diversity(population)["diversity_ratio"]
        return {
            "distance": min(solution.distancia for solution in feasible),
            "qos": min(solution.inconveniencia_passageiro for solution in feasible),
            "diversity": float(diversity),
        }

    def _settle_environmental_credit(
        self, population: List[SolucaoAvancada]
    ) -> None:
        pending = self._pending_environmental_credit
        if self.environmental_selection_mode != "online_credit" or not pending:
            return
        current = self._environmental_snapshot(population)
        if current is None:
            reward = 0.0
        else:
            previous = pending["snapshot"]
            distance_gain = max(
                0.0,
                (previous["distance"] - current["distance"])
                / max(abs(previous["distance"]), 1e-12),
            )
            qos_gain = max(
                0.0,
                (previous["qos"] - current["qos"])
                / max(abs(previous["qos"]), 1e-12),
            )
            diversity_gain = max(0.0, current["diversity"] - previous["diversity"])
            reward = distance_gain + qos_gain + 0.10 * diversity_gain
        mode = pending["mode"]
        self.environmental_credit_counts[mode] += 1
        self.environmental_credit_rewards[mode] += reward
        self.environmental_credit[mode] = (
            self.environmental_credit_rewards[mode]
            / self.environmental_credit_counts[mode]
        )
        self.environmental_credit_log.append(
            {
                "generation": pending["generation"],
                "mode": mode,
                "reward": reward,
                "credit": self.environmental_credit[mode],
            }
        )
        self._pending_environmental_credit = None

    def _record_environmental_choice(
        self, generation: int, population: List[SolucaoAvancada]
    ) -> None:
        if (
            self.environmental_selection_mode != "online_credit"
            or not self._generation_environmental_choices
        ):
            self._generation_environmental_choices.clear()
            return
        snapshot = self._environmental_snapshot(population)
        if snapshot is not None:
            self._pending_environmental_credit = {
                "generation": generation,
                "mode": self._generation_environmental_choices[-1],
                "snapshot": snapshot,
            }
        self._generation_environmental_choices.clear()

    def _surrogate_predict_cached(self, cromossomo: List[int]):
        key = (self._surrogate_model_version, tuple(cromossomo))
        prediction = self._surrogate_prediction_cache.get(key)
        if prediction is not None:
            self.surrogate_cache_hits += 1
            return prediction
        features = chromosome_features(cromossomo, self.inst, self.pairs)
        prediction = self.surrogate.predict(features)
        self._surrogate_prediction_cache[key] = prediction
        self.surrogate_cache_misses += 1
        return prediction

    def _update_surrogate_activation(self, gen: int, populacao: List[SolucaoAvancada]) -> None:
        if self.surrogate_filter_rate <= 0.0:
            self._surrogate_enabled_this_gen = False
            self._surrogate_last_activation_reason = "disabled"
            self._surrogate_effective_filter_rate = 0.0
            return

        div_metrics = calculate_population_diversity(populacao)
        diversity = float(div_metrics["diversity_ratio"])
        self._surrogate_last_diversity = diversity
        request_count = int(getattr(self.inst, "num_requisicoes", len(getattr(self.inst, "requests", []))))
        is_large_instance = request_count >= self.surrogate_large_instance_requests

        if self.surrogate_activation_mode == "always":
            self._surrogate_enabled_this_gen = True
            self._surrogate_last_activation_reason = "always"
            self._surrogate_effective_filter_rate = self.surrogate_filter_rate
            self.surrogate_active_generations += 1
            return

        feasible = [sol for sol in populacao if sol.viavel]
        feasible_rate = len(feasible) / max(1, len(populacao))
        best_distance = min((sol.distancia for sol in feasible), default=min(sol.distancia for sol in populacao))
        improved = best_distance < self._surrogate_best_distance_seen * (
            1.0 - self.surrogate_activation_improvement_tolerance
        )
        if improved:
            self._surrogate_best_distance_seen = best_distance
            self._surrogate_stagnation_count = 0
        else:
            self._surrogate_stagnation_count += 1

        warmup_generations = int(self.gens * self.surrogate_activation_warmup_ratio)
        if gen < warmup_generations:
            active = False
            reason = "warmup"
        elif feasible_rate < self.surrogate_activation_feasible_threshold:
            active = True
            reason = "low_feasibility"
        elif diversity <= self.surrogate_activation_diversity_threshold * 0.75:
            active = True
            reason = "low_diversity"
        elif self._surrogate_stagnation_count >= self.surrogate_activation_patience:
            active = True
            reason = "stagnation_low_diversity" if diversity <= self.surrogate_activation_diversity_threshold else "stagnation_high_diversity"
        else:
            active = False
            reason = "healthy_progress"

        self._surrogate_enabled_this_gen = active
        self._surrogate_last_activation_reason = reason
        multiplier = 1.0
        if is_large_instance:
            multiplier *= self.surrogate_large_filter_multiplier
        if reason in {"low_diversity", "stagnation_low_diversity"}:
            multiplier *= self.surrogate_low_diversity_filter_multiplier
        elif reason == "stagnation_high_diversity":
            multiplier *= self.surrogate_high_diversity_filter_multiplier
        self._surrogate_effective_filter_rate = max(0.0, min(1.0, self.surrogate_filter_rate * multiplier))
        if active:
            self.surrogate_active_generations += 1
        else:
            self.surrogate_inactive_generations += 1

    def _update_local_search_activation(self, gen: int, populacao: List[SolucaoAvancada]) -> None:
        if self.prob_busca_local <= 0.0 and self.prob_alns <= 0.0:
            self._local_search_enabled_this_gen = False
            self._local_search_last_activation_reason = "disabled"
            self.local_search_inactive_generations += 1
            return

        request_count = getattr(self.inst, "num_requisicoes", len(getattr(self.inst, "requests", [])))
        if self.local_search_min_requests and request_count < self.local_search_min_requests:
            self._local_search_enabled_this_gen = False
            self._local_search_last_activation_reason = "below_min_requests"
            self.local_search_inactive_generations += 1
            return
        if self.local_search_max_requests and request_count > self.local_search_max_requests:
            self._local_search_enabled_this_gen = False
            self._local_search_last_activation_reason = "above_max_requests"
            self.local_search_inactive_generations += 1
            return

        if self.local_search_activation_mode == "always":
            self._local_search_enabled_this_gen = True
            self._local_search_last_activation_reason = "always"
            self.local_search_active_generations += 1
            return

        feasible = [sol for sol in populacao if sol.viavel]
        best_distance = min((sol.distancia for sol in feasible), default=min(sol.distancia for sol in populacao))
        improved = best_distance < self._local_search_best_distance_seen * (
            1.0 - self.local_search_activation_improvement_tolerance
        )
        if improved:
            self._local_search_best_distance_seen = best_distance
            self._local_search_stagnation_count = 0
        else:
            self._local_search_stagnation_count += 1

        diversity = float(calculate_population_diversity(populacao)["diversity_ratio"])
        warmup_generations = int(self.gens * self.local_search_activation_warmup_ratio)
        if gen < warmup_generations:
            active = False
            reason = "warmup"
        elif diversity <= self.local_search_activation_diversity_threshold:
            active = True
            reason = "low_diversity"
        elif self._local_search_stagnation_count >= self.local_search_activation_patience:
            active = True
            reason = "stagnation"
        else:
            active = False
            reason = "healthy_progress"

        self._local_search_enabled_this_gen = active
        self._local_search_last_activation_reason = reason
        if active:
            self.local_search_active_generations += 1
        else:
            self.local_search_inactive_generations += 1

    def _surrogate_accepts(self, cromossomo: List[int], *, stage: str = "final") -> bool:
        if self.surrogate_filter_rate <= 0.0:
            return True
        if not self._surrogate_enabled_this_gen:
            self.surrogate_calls_skipped_by_gate += 1
            return True
        if not self.surrogate.ready():
            return True
        if (
            stage == "final"
            and self._surrogate_final_queries_this_gen >= self.surrogate_final_max_queries_per_gen
        ):
            self.surrogate_final_queries_skipped += 1
            return True
        prediction = self._surrogate_predict_cached(cromossomo)
        if stage == "final":
            self._surrogate_final_queries_this_gen += 1
        audit_rate = self.surrogate_refinement_audit if stage == "refinement" else self.surrogate_random_audit
        if random.random() < audit_rate:
            self.surrogate_audited += 1
            return True
        violation_threshold = max(1.0, self._population_violation_reference)
        distance_threshold = max(1.0, self._population_distance_reference * 1.03)
        if stage == "refinement":
            start_gen = int(self.gens * self.surrogate_prefilter_start_ratio)
            if (
                self._surrogate_current_generation < start_gen
                or self._surrogate_refinement_skips_this_gen >= self.surrogate_prefilter_max_skips_per_gen
            ):
                return True
            clearly_unpromising = (
                prediction.confidence >= self.surrogate_prefilter_min_confidence
                and (
                    prediction.violation > violation_threshold * self.surrogate_prefilter_violation_margin
                    or prediction.distance > distance_threshold * self.surrogate_prefilter_distance_margin
                )
            )
            if clearly_unpromising and random.random() < self._surrogate_effective_filter_rate:
                self.surrogate_filtered += 1
                self.surrogate_refinement_filtered += 1
                self.surrogate_refinements_skipped += 1
                self._surrogate_refinement_skips_this_gen += 1
                self._record_surrogate_filter_event(
                    stage=stage,
                    cromossomo=cromossomo,
                    prediction=prediction,
                    violation_threshold=violation_threshold,
                    distance_threshold=distance_threshold,
                    reason="clearly_unpromising_refinement",
                )
                return False
            return True

        promising = (
            prediction.violation <= violation_threshold
            and prediction.distance <= distance_threshold
        ) or (
            prediction.feasible_probability >= 0.65
            and prediction.distance <= distance_threshold
        )
        if not promising and random.random() < self._surrogate_effective_filter_rate:
            self.surrogate_filtered += 1
            self.surrogate_final_filtered += 1
            self.surrogate.real_evaluations_saved += 1
            self._record_surrogate_filter_event(
                stage=stage,
                cromossomo=cromossomo,
                prediction=prediction,
                violation_threshold=violation_threshold,
                distance_threshold=distance_threshold,
                reason="not_promising_final",
            )
            return False
        return True

    def _log_geracao(self, gen: int, populacao: List[SolucaoAvancada]):
        super()._log_geracao(gen, populacao)
        self.execution_log["generations"][-1]["selection_pressure"] = (
            self.selection_pressure_log[-1]
            if self.selection_pressure_log
            else {
                "generation": gen,
                "reason": "uniform",
                "distance_weight": 1.0,
                "second_weight": 1.0,
            }
        )
        self.execution_log["generations"][-1]["environmental_selection"] = {
            "mode": self.environmental_selection_mode,
            "hypervolume_events": self.hypervolume_selection_events,
            "hypervolume_selected_points": self.hypervolume_selected_points,
            "credit": dict(self.environmental_credit),
            "credit_counts": dict(self.environmental_credit_counts),
            "last_credit_event": (
                self.environmental_credit_log[-1]
                if self.environmental_credit_log
                else None
            ),
        }
        self.execution_log["generations"][-1]["surrogate"] = self.surrogate.error_summary()
        self.execution_log["generations"][-1]["surrogate"]["filtered"] = self.surrogate_filtered
        self.execution_log["generations"][-1]["surrogate"]["refinement_filtered"] = self.surrogate_refinement_filtered
        self.execution_log["generations"][-1]["surrogate"]["final_filtered"] = self.surrogate_final_filtered
        self.execution_log["generations"][-1]["surrogate"]["refinements_skipped"] = self.surrogate_refinements_skipped
        self.execution_log["generations"][-1]["surrogate"]["final_queries_skipped"] = self.surrogate_final_queries_skipped
        self.execution_log["generations"][-1]["surrogate"]["audited"] = self.surrogate_audited
        self.execution_log["generations"][-1]["surrogate"]["cache_hits"] = self.surrogate_cache_hits
        self.execution_log["generations"][-1]["surrogate"]["cache_misses"] = self.surrogate_cache_misses
        self.execution_log["generations"][-1]["surrogate"]["activation_mode"] = self.surrogate_activation_mode
        self.execution_log["generations"][-1]["surrogate"]["active_this_generation"] = self._surrogate_enabled_this_gen
        self.execution_log["generations"][-1]["surrogate"]["activation_reason"] = self._surrogate_last_activation_reason
        self.execution_log["generations"][-1]["surrogate"]["active_generations"] = self.surrogate_active_generations
        self.execution_log["generations"][-1]["surrogate"]["inactive_generations"] = self.surrogate_inactive_generations
        self.execution_log["generations"][-1]["surrogate"]["calls_skipped_by_gate"] = self.surrogate_calls_skipped_by_gate
        self.execution_log["generations"][-1]["surrogate"]["stagnation_count"] = self._surrogate_stagnation_count
        self.execution_log["generations"][-1]["surrogate"]["diversity"] = self._surrogate_last_diversity
        self.execution_log["generations"][-1]["surrogate"]["effective_filter_rate"] = self._surrogate_effective_filter_rate
        self.execution_log["generations"][-1]["surrogate"]["filter_event_sample"] = self.surrogate_filter_events[-10:]
        self.execution_log["generations"][-1]["local_search_activation"] = {
            "mode": self.local_search_activation_mode,
            "active_this_generation": self._local_search_enabled_this_gen,
            "activation_reason": self._local_search_last_activation_reason,
            "active_generations": self.local_search_active_generations,
            "inactive_generations": self.local_search_inactive_generations,
            "stagnation_count": self._local_search_stagnation_count,
            "calls_skipped_by_gate": self.local_search_calls_skipped_by_gate,
        }
        self.execution_log["generations"][-1]["fleet_reduction"] = {
            "rate": self.fleet_reduction_rate,
            "attempts": self.fleet_reduction_attempts,
            "successes": self.fleet_reduction_successes,
        }

    def evoluir(self) -> List[SolucaoAvancada]:
        print("\n" + "= " * 50)
        print("NSGA-II CONSTRAINT SURROGATE - 2 OBJETIVOS")
        print("= " * 50)
        print(f"Tamanho Populacao: {self.pop_size}")
        print(f"Geracoes: {self.gens}")
        objective_labels = {
            "distance_inconvenience": "distancia, inconveniencia do passageiro",
            "distance_violation": "distancia, violacao ponderada",
            "vehicles_distance": "veiculos usados, distancia",
        }
        objective_label = objective_labels[self.objective_mode]
        print(f"Objetivos: {objective_label}")
        print("= " * 50 + "\n")

        populacao = self.inicializar_populacao()
        self._update_selection_pressure(-1, populacao)
        frentes_iniciais = self.fast_non_dominated_sort(populacao)
        for frente_idx in frentes_iniciais:
            self.calcular_crowding_distance(populacao, frente_idx)
        self.atualizar_archive(populacao)
        self._population_violation_reference = max(1.0, statistics.fmean([s.violacoes_ponderado for s in populacao]))
        self._population_distance_reference = max(1.0, min(s.distancia for s in populacao))

        for gen in range(self.gens):
            self._surrogate_current_generation = gen
            self._surrogate_refinement_skips_this_gen = 0
            self._surrogate_final_queries_this_gen = 0
            self._update_surrogate_activation(gen, populacao)
            self._update_local_search_activation(gen, populacao)
            filhos = []
            attempts = 0
            while len(filhos) < self.pop_size and attempts < self.pop_size * 8:
                attempts += 1
                p1 = self.selecionar_torneio(populacao)
                p2 = self.selecionar_torneio(populacao)
                if random.random() < self.prob_crossover:
                    c1, c2 = ox_with_pairs(p1.cromossomo, p2.cromossomo, self.pairs)
                else:
                    c1 = p1.cromossomo.copy()
                    c2 = p2.cromossomo.copy()

                for child in [c1, c2]:
                    refined_by_alns = False
                    if random.random() < self.prob_mutacao:
                        op = random.randint(0, 3)
                        if op == 0:
                            child = pair_relocation_mutation(child, self.pairs, self.inst)
                        elif op == 1:
                            child = pair_swap_mutation(child, self.pairs, self.inst)
                        elif op == 2:
                            child = route_segment_mutation(child, self.inst)
                        else:
                            child = self._mutacao_simples(child, self.inst)
                    apply_local_search = random.random() < self.prob_busca_local
                    apply_alns = random.random() < self.prob_alns
                    if (apply_local_search or apply_alns) and not self._local_search_enabled_this_gen:
                        self.local_search_calls_skipped_by_gate += 1
                        apply_local_search = False
                        apply_alns = False
                    if (
                        self.surrogate_prefilter_refinement
                        and (apply_local_search or apply_alns)
                        and not self._surrogate_accepts(child, stage="refinement")
                    ):
                        apply_local_search = False
                        apply_alns = False
                    if apply_local_search:
                        child = self.busca_local_pares(child)
                    if apply_alns:
                        child = self.aplicar_alns(child)
                        refined_by_alns = True
                    if (
                        self.objective_mode == "vehicles_distance"
                        and self.fleet_reduction_rate > 0.0
                        and random.random() < self.fleet_reduction_rate
                    ):
                        child = self.reduzir_frota_por_fusao(child)
                    if self._surrogate_accepts(child, stage="final"):
                        sol = self.avaliar_solucao(child)
                        if random.random() < self.prob_ppdd:
                            sol = self.aplicar_operador_ppdd(sol)
                        if self.surrogate.ready() and random.random() < 0.20:
                            pred = self.surrogate.predict(chromosome_features(child, self.inst, self.pairs))
                            self.surrogate.add_error(pred, sol.distancia, sol.violacoes_ponderado, sol.viavel)
                        filhos.append(sol)
                        if refined_by_alns and hasattr(self, "_record_alns_candidate"):
                            self._record_alns_candidate(sol)
                    if len(filhos) >= self.pop_size:
                        break

            while len(filhos) < self.pop_size:
                filhos.append(self.avaliar_solucao(self.novo_cromossomo()))

            pop_temp = populacao + filhos[: self.pop_size]
            self.atualizar_penalidades_adaptativas(pop_temp)
            self._settle_environmental_credit(pop_temp)
            self._population_violation_reference = max(1.0, statistics.fmean([s.violacoes_ponderado for s in pop_temp]))
            self._population_distance_reference = max(1.0, min(s.distancia for s in pop_temp))

            frentes = self.fast_non_dominated_sort(pop_temp)
            populacao = []
            for frente_idx in frentes:
                if len(populacao) + len(frente_idx) <= self.pop_size:
                    populacao.extend([pop_temp[idx] for idx in frente_idx])
                else:
                    populacao.extend(
                        self._select_partial_front(
                            pop_temp,
                            frente_idx,
                            self.pop_size - len(populacao),
                        )
                    )
                    break

            if (gen + 1) % 3 == 0:
                populacao = self.adicionar_imigrantes_viaveis(populacao, self.prob_imigrante)

            self._record_environmental_choice(gen, populacao)

            self.atualizar_penalidades_adaptativas(populacao)
            self._update_selection_pressure(gen, populacao)
            frentes_log = self.fast_non_dominated_sort(populacao)
            for frente_idx in frentes_log:
                self.calcular_crowding_distance(populacao, frente_idx)
            self.atualizar_archive(populacao)
            if hasattr(self, "_record_alns_environmental_survival"):
                self._record_alns_environmental_survival(populacao)
            self._log_geracao(gen, populacao)

        frentes_final = self.fast_non_dominated_sort(populacao)
        frente_pareto = [populacao[idx] for idx in frentes_final[0]]
        if self.objective_mode == "vehicles_distance":
            frente_pareto.sort(key=lambda sol: (sol.num_rotas, sol.distancia))
        else:
            frente_pareto.sort(key=lambda sol: (sol.violacoes_ponderado, sol.distancia))
        self.atualizar_archive(frente_pareto)
        self.execution_log["pareto_front"] = [self._individual_to_log(sol) for sol in frente_pareto]
        self.execution_log["external_archive"] = [self._individual_to_log(sol) for sol in self.elite_archive]
        self.salvar_execution_log()
        return frente_pareto


def main() -> None:
    parser = argparse.ArgumentParser(description="Executa NSGA-II 2 objetivos com restricoes adaptativas e surrogate.")
    parser.add_argument("--instance", required=True)
    parser.add_argument("--pop-size", type=int, default=50)
    parser.add_argument("--generations", type=int, default=100)
    parser.add_argument("--seed", type=int, default=None)
    parser.add_argument("--prob-local-search", type=float, default=0.15)
    parser.add_argument("--prob-alns", type=float, default=0.08)
    parser.add_argument("--local-search-attempts", type=int, default=5)
    parser.add_argument("--max-archive-size", type=int, default=100)
    parser.add_argument("--output", default="results/results_surrogate_constraints.json")
    parser.add_argument("--surrogate-min-samples", type=int, default=30)
    parser.add_argument("--surrogate-k", type=int, default=7)
    parser.add_argument("--surrogate-filter-rate", type=float, default=0.35)
    parser.add_argument("--surrogate-random-audit", type=float, default=0.15)
    parser.add_argument("--surrogate-refinement-audit", type=float, default=0.10)
    parser.add_argument("--surrogate-prefilter-min-confidence", type=float, default=0.45)
    parser.add_argument("--surrogate-prefilter-distance-margin", type=float, default=1.04)
    parser.add_argument("--surrogate-prefilter-violation-margin", type=float, default=1.10)
    parser.add_argument("--surrogate-activation-mode", choices=["always", "adaptive"], default="always")
    parser.add_argument(
        "--objective-mode",
        choices=["distance_violation", "distance_inconvenience", "vehicles_distance"],
        default="distance_violation",
    )
    args = parser.parse_args()

    inst = read_cordeau_instance(args.instance)
    solver = NSGA2ConstraintSurrogate(
        inst,
        pop_size=args.pop_size,
        generations=args.generations,
        instance_path=args.instance,
        seed=args.seed,
        prob_local_search=args.prob_local_search,
        prob_alns=args.prob_alns,
        local_search_attempts=args.local_search_attempts,
        max_archive_size=args.max_archive_size,
        surrogate_min_samples=args.surrogate_min_samples,
        surrogate_k=args.surrogate_k,
        surrogate_filter_rate=args.surrogate_filter_rate,
        surrogate_random_audit=args.surrogate_random_audit,
        surrogate_refinement_audit=args.surrogate_refinement_audit,
        surrogate_prefilter_min_confidence=args.surrogate_prefilter_min_confidence,
        surrogate_prefilter_distance_margin=args.surrogate_prefilter_distance_margin,
        surrogate_prefilter_violation_margin=args.surrogate_prefilter_violation_margin,
        surrogate_activation_mode=args.surrogate_activation_mode,
        objective_mode=args.objective_mode,
    )
    pareto = solver.evoluir()
    salvar_results_advanced(
        pareto,
        solver.historico,
        inst,
        output_path=args.output,
        external_archive=solver.elite_archive,
        execution_metadata={
            "algorithm": "NSGA-II Constraint Surrogate 2-objective",
            "evaluations": solver.avaliacoes,
            "surrogate": solver.surrogate.error_summary(),
            "surrogate_filtered": solver.surrogate_filtered,
            "surrogate_refinement_filtered": solver.surrogate_refinement_filtered,
            "surrogate_final_filtered": solver.surrogate_final_filtered,
            "surrogate_refinements_skipped": solver.surrogate_refinements_skipped,
            "surrogate_final_queries_skipped": solver.surrogate_final_queries_skipped,
            "surrogate_cache_hits": solver.surrogate_cache_hits,
            "surrogate_cache_misses": solver.surrogate_cache_misses,
            "surrogate_active_generations": solver.surrogate_active_generations,
            "surrogate_inactive_generations": solver.surrogate_inactive_generations,
            "surrogate_calls_skipped_by_gate": solver.surrogate_calls_skipped_by_gate,
            "surrogate_filter_event_sample": solver.surrogate_filter_events[-25:],
        },
    )
    print(f"[OK] Resultado salvo em {args.output}")


if __name__ == "__main__":
    main()
