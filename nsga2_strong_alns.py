"""NSGA-II com escalonamento temporal e ALNS forte orientado a rotas DARP."""

from __future__ import annotations

import argparse
import math
import random
import time
from typing import Dict, List

from decodificador_v3 import decodificar_solucao
from nsga2_hybrid_alns import NSGA2HybridALNS
from nsga2_v6_advanced import SolucaoAvancada, salvar_results_advanced
from src.instance_readers.cordeau_reader import read_cordeau_instance
from src.incremental_route_feasibility import enumerate_pair_insertions
from src.passenger_service_metrics import calculate_passenger_service_metrics
from src.route_schedule_optimizer import optimize_route_schedule


class NSGA2StrongALNS(NSGA2HybridALNS):
    DESTROY_OPERATORS = (
        "random_request",
        "worst_marginal_cost",
        "shaw_related",
        "ride_time_critical",
        "route_removal",
        "capacity_conflict",
        "waiting_hotspot",
    )
    REPAIR_OPERATORS = (
        "greedy_feasible",
        "regret_2",
        "regret_3",
        "quality_of_service",
        "boundary_repair",
    )
    EXPERIMENTAL_REPAIR_OPERATORS = (
        "capacity_time_cluster",
        "feasible_regret_2",
    )
    INTENSIFICATION_OPERATORS = (
        "relocate_request",
        "swap_requests",
        "precedence_two_opt",
        "segment_exchange",
        "short_ejection_chain",
    )
    EXPERIMENTAL_INTENSIFICATION_OPERATORS = ("route_native_reinsert",)

    def __init__(
        self,
        *args,
        alns_evaluation_budget: int = 24,
        alns_adaptation_segment: int = 3,
        alns_reaction_factor: float = 0.20,
        alns_cooling_rate: float = 0.92,
        alns_boundary_epsilon: float = 5.0,
        alns_intensification_trials: int = 4,
        alns_reward_mode: str = "pareto_archive",
        alns_destroy_operators: list[str] | tuple[str, ...] | None = None,
        alns_repair_operators: list[str] | tuple[str, ...] | None = None,
        alns_intensification_operators: list[str] | tuple[str, ...] | None = None,
        alns_contextual_persistence: bool = False,
        alns_context_reaction_factor: float = 0.15,
        alns_context_blend: float = 0.50,
        alns_min_exploration_weight: float = 0.25,
        alns_feasible_repair_checks: int = 12,
        alns_feasible_repair_positions: int = 3,
        alns_warmup_fraction: float = 0.0,
        alns_stagnation_patience: int = 0,
        **kwargs,
    ):
        kwargs.setdefault("decoder_mode", "route_schedule_optimizer")
        kwargs.setdefault("objective_mode", "distance_inconvenience")
        kwargs.setdefault("prob_local_search", 0.0)
        kwargs.setdefault("prob_alns", 0.25)
        kwargs.setdefault("surrogate_filter_rate", 0.0)
        kwargs.setdefault("surrogate_min_samples", 10**9)
        super().__init__(*args, **kwargs)
        self.alns_evaluation_budget = max(4, int(alns_evaluation_budget))
        self.alns_adaptation_segment = max(1, int(alns_adaptation_segment))
        self.alns_reaction_factor = min(1.0, max(0.01, alns_reaction_factor))
        self.alns_cooling_rate = min(0.999, max(0.50, alns_cooling_rate))
        self.alns_boundary_epsilon = max(0.0, alns_boundary_epsilon)
        self.alns_intensification_trials = max(1, int(alns_intensification_trials))
        self.alns_warmup_fraction = min(
            0.95, max(0.0, float(alns_warmup_fraction))
        )
        self.alns_warmup_skips = 0
        self.alns_stagnation_patience = max(0, int(alns_stagnation_patience))
        self.alns_stagnation_stops = 0
        self.alns_evolution_stats = {
            "calls": 0,
            "evaluations": 0,
            "changed_outputs": 0,
            "evaluated_candidates": 0,
            "environmental_survivors": 0,
            "archive_survivors": 0,
        }
        self._alns_generation_candidates: set[tuple[int, ...]] = set()
        self._alns_all_candidates: set[tuple[int, ...]] = set()
        if alns_reward_mode not in {"scalar", "pareto_archive"}:
            raise ValueError(
                "alns_reward_mode deve ser 'scalar' ou 'pareto_archive'"
            )
        self.alns_reward_mode = alns_reward_mode
        self.active_destroy_operators = self._validate_operator_subset(
            alns_destroy_operators, self.DESTROY_OPERATORS, "destroy"
        )
        self.active_repair_operators = self._validate_operator_subset(
            (
                self.REPAIR_OPERATORS
                if alns_repair_operators is None
                else alns_repair_operators
            ),
            self.REPAIR_OPERATORS + self.EXPERIMENTAL_REPAIR_OPERATORS,
            "repair",
        )
        self.active_intensification_operators = self._validate_operator_subset(
            (
                self.INTENSIFICATION_OPERATORS
                if alns_intensification_operators is None
                else alns_intensification_operators
            ),
            (
                self.INTENSIFICATION_OPERATORS
                + self.EXPERIMENTAL_INTENSIFICATION_OPERATORS
            ),
            "intensify",
        )
        self.alns_operator_weights = {
            name: 1.0 for name in self.active_destroy_operators
        }
        self.alns_repair_weights = {
            name: 1.0 for name in self.active_repair_operators
        }
        self.alns_intensification_weights = {
            name: 1.0 for name in self.active_intensification_operators
        }
        self.alns_operator_scores = {
            name: 0.0 for name in self.active_destroy_operators
        }
        self.alns_contextual_persistence = bool(alns_contextual_persistence)
        self.alns_context_reaction_factor = min(
            1.0, max(0.01, float(alns_context_reaction_factor))
        )
        self.alns_context_blend = min(1.0, max(0.0, float(alns_context_blend)))
        self.alns_min_exploration_weight = max(
            1e-6, float(alns_min_exploration_weight)
        )
        self.alns_feasible_repair_checks = max(
            1, int(alns_feasible_repair_checks)
        )
        self.alns_feasible_repair_positions = max(
            1, int(alns_feasible_repair_positions)
        )
        self.feasible_repair_stats = {
            "calls": 0,
            "checks": 0,
            "feasible_checks": 0,
            "seconds": 0.0,
        }
        self.route_native_stats = {
            "calls": 0,
            "incremental_candidates": 0,
            "feasible_insertions": 0,
            "changed_outputs": 0,
            "projection_checks": 0,
            "projection_route_matches": 0,
            "local_pareto_candidates": 0,
            "original_reconstructions_skipped": 0,
            "seconds": 0.0,
        }
        self._route_native_expected_routes: dict[tuple[int, ...], tuple] = {}
        self.alns_current_context = "mixed"
        self.alns_context_weights = {
            context: {
                "destroy": {
                    name: 1.0 for name in self.active_destroy_operators
                },
                "repair": {
                    name: 1.0 for name in self.active_repair_operators
                },
                "intensify": {
                    name: 1.0 for name in self.active_intensification_operators
                },
            }
            for context in ("infeasible", "mixed", "feasible")
        }
        self.last_refinement_provenance: dict[tuple[int, ...], dict] = {}
        self.alns_stats = {
            category: {
                name: {
                    "calls": 0,
                    "successes": 0,
                    "total_gain": 0.0,
                    "total_reward": 0.0,
                    "archive_insertions": 0,
                    "dominance_improvements": 0,
                    "hypervolume_gain": 0.0,
                    "evaluations": 0,
                    "seconds": 0.0,
                    "segment_reward": 0.0,
                    "segment_calls": 0,
                }
                for name in names
            }
            for category, names in (
                ("destroy", self.active_destroy_operators),
                ("repair", self.active_repair_operators),
                ("intensify", self.active_intensification_operators),
            )
        }
        self.alns_persistence_stats = {
            category: {
                name: {
                    "selected_refinements": 0,
                    "accepted_refinements": 0,
                    "survived_selection": 0,
                    "positive_contributions": 0,
                    "total_persistent_reward": 0.0,
                }
                for name in names
            }
            for category, names in (
                ("destroy", self.active_destroy_operators),
                ("repair", self.active_repair_operators),
                ("intensify", self.active_intensification_operators),
            )
        }
        self.execution_log["parameters"].update(
            {
                "algorithm": "NSGA-II Strong Route-Aware ALNS",
                "alns_evaluation_budget": self.alns_evaluation_budget,
                "alns_adaptation_segment": self.alns_adaptation_segment,
                "alns_reaction_factor": self.alns_reaction_factor,
                "alns_cooling_rate": self.alns_cooling_rate,
                "alns_boundary_epsilon": self.alns_boundary_epsilon,
                "alns_intensification_trials": self.alns_intensification_trials,
                "alns_reward_mode": self.alns_reward_mode,
                "alns_destroy_operators": self.active_destroy_operators,
                "alns_repair_operators": self.active_repair_operators,
                "alns_intensification_operators": (
                    self.active_intensification_operators
                ),
                "alns_contextual_persistence": self.alns_contextual_persistence,
                "alns_context_reaction_factor": self.alns_context_reaction_factor,
                "alns_context_blend": self.alns_context_blend,
                "alns_min_exploration_weight": self.alns_min_exploration_weight,
                "alns_feasible_repair_checks": self.alns_feasible_repair_checks,
                "alns_feasible_repair_positions": (
                    self.alns_feasible_repair_positions
                ),
            }
        )

    @staticmethod
    def _validate_operator_subset(
        requested: list[str] | tuple[str, ...] | None,
        available: tuple[str, ...],
        category: str,
    ) -> tuple[str, ...]:
        selected = tuple(requested) if requested is not None else available
        unknown = sorted(set(selected) - set(available))
        if unknown:
            raise ValueError(f"Operadores {category} desconhecidos: {unknown}")
        if not selected:
            raise ValueError(f"Ao menos um operador {category} deve permanecer ativo")
        return tuple(dict.fromkeys(selected))

    def _score_escalar(self, sol: SolucaoAvancada, boundary: bool = False) -> float:
        penalty = 1000.0 if boundary else 100000.0
        return (
            sol.violacoes_ponderado * penalty
            + sol.distancia
            + sol.inconveniencia_passageiro
            + 0.05 * sol.tempo_espera
        )

    def _effective_operator_weights(
        self, category: str, base_weights: dict[str, float]
    ) -> dict[str, float]:
        if not self.alns_contextual_persistence:
            return base_weights
        context_weights = self.alns_context_weights[self.alns_current_context][
            category
        ]
        blend = self.alns_context_blend
        return {
            name: max(
                self.alns_min_exploration_weight,
                (max(base_weight, 1e-12) ** (1.0 - blend))
                * (max(context_weights[name], 1e-12) ** blend),
            )
            for name, base_weight in base_weights.items()
        }

    def _request_context(self, solution: SolucaoAvancada) -> dict[int, dict]:
        contexts: dict[int, dict] = {}
        matrix = self.inst.distance_matrix
        time_matrix = self.inst.time_matrix
        for route_index, route in enumerate(solution.route_metrics):
            nodes = [int(node) for node in route["nodes"]]
            times = [float(value) for value in route["time_profile"]]
            services = [float(value) for value in route["service_times"]]
            loads = [int(value) for value in route["load_profile"]]
            original_distance = sum(
                float(matrix[left][right]) for left, right in zip(nodes, nodes[1:])
            )
            waiting = [0.0] * len(nodes)
            for position in range(1, len(nodes)):
                arrival = (
                    times[position - 1]
                    + services[position - 1]
                    + float(time_matrix[nodes[position - 1]][nodes[position]])
                )
                waiting[position] = max(0.0, times[position] - arrival)

            for pickup in [node for node in nodes if self.inst.eh_coleta(node)]:
                delivery = self.pairs[pickup]
                pickup_pos = nodes.index(pickup)
                delivery_pos = nodes.index(delivery)
                reduced = [
                    node for node in nodes if node not in {pickup, delivery}
                ]
                reduced_distance = sum(
                    float(matrix[left][right])
                    for left, right in zip(reduced, reduced[1:])
                )
                ride_time = times[delivery_pos] - (
                    times[pickup_pos] + services[pickup_pos]
                )
                direct = float(time_matrix[pickup][delivery])
                contexts[pickup] = {
                    "route": route_index,
                    "pickup_pos": pickup_pos,
                    "delivery_pos": delivery_pos,
                    "marginal_distance": original_distance - reduced_distance,
                    "ride_excess": max(0.0, ride_time - direct),
                    "pickup_time": times[pickup_pos],
                    "window_midpoint": sum(self.inst.janelas_tempo[pickup]) / 2.0,
                    "demand": abs(int(self.inst.demandas[pickup])),
                    "max_load_between": max(loads[pickup_pos: delivery_pos + 1], default=0),
                    "waiting_between": sum(waiting[pickup_pos + 1: delivery_pos + 1]),
                    "route_max_load": max(loads, default=0),
                    "route_total_waiting": sum(waiting),
                }
        return contexts

    def _select_destroy_pickups(
        self,
        solution: SolucaoAvancada,
        operator: str,
        remove_count: int,
    ) -> list[int]:
        contexts = self._request_context(solution)
        pickups = list(contexts)
        if not pickups:
            return []
        remove_count = min(remove_count, len(pickups))
        if operator == "random_request":
            return random.sample(pickups, remove_count)
        if operator == "worst_marginal_cost":
            return sorted(
                pickups,
                key=lambda pickup: contexts[pickup]["marginal_distance"],
                reverse=True,
            )[:remove_count]
        if operator == "ride_time_critical":
            return sorted(
                pickups,
                key=lambda pickup: contexts[pickup]["ride_excess"],
                reverse=True,
            )[:remove_count]
        if operator == "route_removal":
            route_scores: dict[int, float] = {}
            for pickup, context in contexts.items():
                route_scores[context["route"]] = route_scores.get(context["route"], 0.0) + (
                    context["marginal_distance"] + context["ride_excess"]
                )
            selected_route = max(route_scores, key=route_scores.get)
            ranked = [
                pickup for pickup in pickups if contexts[pickup]["route"] == selected_route
            ]
            ranked.sort(key=lambda pickup: contexts[pickup]["marginal_distance"], reverse=True)
            if len(ranked) < remove_count:
                ranked.extend(
                    random.sample(
                        [pickup for pickup in pickups if pickup not in ranked],
                        remove_count - len(ranked),
                    )
                )
            return ranked[:remove_count]
        if operator == "capacity_conflict":
            return sorted(
                pickups,
                key=lambda pickup: (
                    contexts[pickup]["route_max_load"],
                    contexts[pickup]["max_load_between"],
                ),
                reverse=True,
            )[:remove_count]
        if operator == "waiting_hotspot":
            return sorted(
                pickups,
                key=lambda pickup: (
                    contexts[pickup]["waiting_between"],
                    contexts[pickup]["route_total_waiting"],
                ),
                reverse=True,
            )[:remove_count]

        seed = random.choice(pickups)
        seed_context = contexts[seed]
        return sorted(
            pickups,
            key=lambda pickup: (
                float(self.inst.distance_matrix[seed][pickup])
                + float(self.inst.distance_matrix[self.pairs[seed]][self.pairs[pickup]])
                + 0.05
                * abs(seed_context["window_midpoint"] - contexts[pickup]["window_midpoint"])
                + abs(seed_context["demand"] - contexts[pickup]["demand"])
            ),
        )[:remove_count]

    def _quick_insertion_cost(
        self, blocks: list[list[int]], block: list[int], position: int
    ) -> float:
        depot_start = self.inst.start_depot_id
        depot_end = self.inst.end_depot_id
        previous = blocks[position - 1][-1] if position > 0 else depot_start
        following = blocks[position][0] if position < len(blocks) else depot_end
        pickup, delivery = block
        matrix = self.inst.distance_matrix
        distance_delta = (
            float(matrix[previous][pickup])
            + float(matrix[pickup][delivery])
            + float(matrix[delivery][following])
            - float(matrix[previous][following])
        )
        midpoint = sum(self.inst.janelas_tempo[pickup]) / 2.0
        neighbor_time = (
            sum(self.inst.janelas_tempo[blocks[position - 1][0]]) / 2.0
            if position > 0
            else midpoint
        )
        return distance_delta + 0.02 * abs(midpoint - neighbor_time)

    def _candidate_score(self, solution: SolucaoAvancada, repair_operator: str) -> float:
        if repair_operator == "quality_of_service":
            return (
                solution.violacoes_ponderado * 100000.0
                + solution.distancia
                + 2.0 * solution.inconveniencia_passageiro
            )
        if repair_operator == "boundary_repair":
            return self._score_escalar(solution, boundary=True)
        return self._score_escalar(solution)

    def _capacity_time_insertion_cost(
        self,
        solution: list[list[int]],
        block: list[int],
        position: int,
        base_cost: float,
    ) -> float:
        pickup, delivery = block
        capacity = max(1.0, float(getattr(self.inst, "capacidade", 1)))
        demand = abs(float(self.inst.demandas[pickup]))
        matrix = self.inst.distance_matrix
        pickup_midpoint = sum(self.inst.janelas_tempo[pickup]) / 2.0
        delivery_midpoint = sum(self.inst.janelas_tempo[delivery]) / 2.0
        neighbors = []
        if position > 0:
            neighbors.append(solution[position - 1])
        if position < len(solution):
            neighbors.append(solution[position])
        if not neighbors:
            return base_cost

        compatibility = 0.0
        for neighbor_pickup, neighbor_delivery in neighbors:
            spatial = (
                float(matrix[neighbor_pickup][pickup])
                + float(matrix[neighbor_delivery][delivery])
            )
            temporal = (
                abs(
                    pickup_midpoint
                    - sum(self.inst.janelas_tempo[neighbor_pickup]) / 2.0
                )
                + abs(
                    delivery_midpoint
                    - sum(self.inst.janelas_tempo[neighbor_delivery]) / 2.0
                )
            )
            neighbor_demand = abs(float(self.inst.demandas[neighbor_pickup]))
            combined_demand = demand + neighbor_demand
            overload = max(0.0, combined_demand - capacity)
            utilization = min(1.0, combined_demand / capacity)
            direct_scale = max(
                float(matrix[pickup][delivery]),
                float(matrix[neighbor_pickup][neighbor_delivery]),
                1e-9,
            )
            compatibility += (
                0.25 * spatial
                + 0.02 * temporal
                + overload * direct_scale
                - 0.10 * utilization * direct_scale
            )
        return base_cost + compatibility / len(neighbors)

    def _repair(
        self,
        remaining: list[list[int]],
        removed: list[list[int]],
        operator: str,
        evaluation_limit: int,
    ) -> list[list[int]]:
        if operator == "feasible_regret_2":
            return self._repair_feasible_regret(remaining, removed)
        del evaluation_limit
        solution = [block.copy() for block in remaining]
        pending = [block.copy() for block in removed]
        regret_k = 3 if operator == "regret_3" else 2
        while pending:
            choices = []
            for pending_index, block in enumerate(pending):
                positions = list(range(len(solution) + 1))
                scored_positions = []
                for position in positions:
                    score = self._quick_insertion_cost(solution, block, position)
                    if operator == "quality_of_service":
                        pickup = block[0]
                        midpoint = sum(self.inst.janelas_tempo[pickup]) / 2.0
                        neighbor_midpoint = midpoint
                        if position > 0:
                            neighbor = solution[position - 1][0]
                            neighbor_midpoint = sum(self.inst.janelas_tempo[neighbor]) / 2.0
                        score += 0.20 * abs(midpoint - neighbor_midpoint)
                    elif operator == "boundary_repair":
                        pickup, delivery = block
                        score += 0.05 * abs(
                            self.inst.janelas_tempo[pickup][0]
                            - self.inst.janelas_tempo[delivery][0]
                        )
                    elif operator == "capacity_time_cluster":
                        score = self._capacity_time_insertion_cost(
                            solution, block, position, score
                        )
                    scored_positions.append((score, position))
                scored_positions.sort()
                rank = min(regret_k - 1, len(scored_positions) - 1)
                regret = scored_positions[rank][0] - scored_positions[0][0]
                choices.append(
                    (
                        pending_index,
                        scored_positions[0][1],
                        scored_positions[0][0],
                        regret,
                    )
                )
            if operator in {"regret_2", "regret_3"}:
                chosen = max(choices, key=lambda item: (item[3], -item[2]))
            else:
                chosen = min(choices, key=lambda item: item[2])
            pending_index, position, _, _ = chosen
            solution.insert(position, pending.pop(pending_index))
        return solution

    def _feasible_completion_score(
        self,
        blocks: list[list[int]],
    ) -> tuple[tuple, float, bool]:
        chromosome = self._blocks_to_cromossomo(blocks)
        decoded = decodificar_solucao(
            chromosome,
            self.inst,
            decoder_mode="route_schedule_optimizer",
        )
        qos = calculate_passenger_service_metrics(
            self.inst, decoded.rotas
        ).total_passenger_inconvenience
        composite = float(decoded.distancia_total) + 0.35 * float(qos)
        rank = (
            not decoded.eh_viavel,
            float(decoded.total_violacoes),
            composite,
            float(decoded.distancia_total),
            float(qos),
        )
        scalar = (
            float(decoded.total_violacoes) * 1_000_000.0 + composite
        )
        return rank, scalar, bool(decoded.eh_viavel)

    def _repair_feasible_regret(
        self,
        remaining: list[list[int]],
        removed: list[list[int]],
    ) -> list[list[int]]:
        started = time.perf_counter()
        self.feasible_repair_stats["calls"] += 1
        solution = [block.copy() for block in remaining]
        pending = [block.copy() for block in removed]
        checks = 0

        while pending:
            choices = []
            for pending_index, block in enumerate(pending):
                quick_positions = sorted(
                    (
                        (self._quick_insertion_cost(solution, block, position), position)
                        for position in range(len(solution) + 1)
                    ),
                    key=lambda item: item[0],
                )
                candidate_positions = quick_positions[
                    : self.alns_feasible_repair_positions
                ]
                detailed = []
                for quick_score, position in candidate_positions:
                    if checks >= self.alns_feasible_repair_checks:
                        break
                    partial = solution[:position] + [block] + solution[position:]
                    completion = partial + [
                        other.copy()
                        for index, other in enumerate(pending)
                        if index != pending_index
                    ]
                    rank, scalar, feasible = self._feasible_completion_score(completion)
                    checks += 1
                    self.feasible_repair_stats["checks"] += 1
                    self.feasible_repair_stats["feasible_checks"] += int(feasible)
                    detailed.append((rank, scalar, position))

                if detailed:
                    detailed.sort(key=lambda item: item[0])
                    best = detailed[0]
                    second = detailed[min(1, len(detailed) - 1)]
                    regret = max(0.0, second[1] - best[1])
                    choices.append(
                        (pending_index, best[2], best[0], best[1], regret)
                    )
                else:
                    quick_score, position = quick_positions[0]
                    choices.append(
                        (
                            pending_index,
                            position,
                            (False, 0.0, quick_score),
                            quick_score,
                            0.0,
                        )
                    )

            chosen = max(
                choices,
                key=lambda item: (item[4], -item[3]),
            )
            pending_index, position = chosen[0], chosen[1]
            solution.insert(position, pending.pop(pending_index))

        self.feasible_repair_stats["seconds"] += time.perf_counter() - started
        return solution

    def _intensification_candidate(
        self, chromosome: list[int], operator: str
    ) -> list[int]:
        if operator == "route_native_reinsert":
            return self._route_native_reinsert_candidate(chromosome)
        blocks = self._cromossomo_to_blocks(chromosome)
        if len(blocks) < 3:
            return chromosome.copy()
        candidate = [block.copy() for block in blocks]
        if operator == "relocate_request":
            origin = random.randrange(len(candidate))
            block = candidate.pop(origin)
            candidate.insert(random.randrange(len(candidate) + 1), block)
        elif operator == "swap_requests":
            left, right = random.sample(range(len(candidate)), 2)
            candidate[left], candidate[right] = candidate[right], candidate[left]
        elif operator == "precedence_two_opt":
            left, right = sorted(random.sample(range(len(candidate)), 2))
            candidate[left : right + 1] = reversed(candidate[left : right + 1])
        elif operator == "segment_exchange":
            cuts = sorted(random.sample(range(len(candidate) + 1), 3))
            left, middle, right = cuts
            candidate = (
                candidate[:left]
                + candidate[middle:right]
                + candidate[left:middle]
                + candidate[right:]
            )
        else:
            first, second = random.sample(range(len(candidate)), 2)
            block = candidate.pop(first)
            candidate.insert(second, block)
            third = random.randrange(len(candidate))
            block = candidate.pop(third)
            candidate.insert(random.randrange(len(candidate) + 1), block)
        return self._blocks_to_cromossomo(candidate)

    def _canonical_route_assignment(self, routes: list[list[int]]) -> tuple:
        assignments = []
        for route in routes:
            customers = tuple(
                sorted(int(node) for node in route if not self.inst.eh_depot(node))
            )
            if customers:
                assignments.append(customers)
        return tuple(sorted(assignments))

    def _route_native_reinsert_candidate(self, chromosome: list[int]) -> list[int]:
        started = time.perf_counter()
        self.route_native_stats["calls"] += 1
        solution = self.avaliar_solucao(chromosome)
        routes = [
            [int(node) for node in metrics.get("nodes", [])]
            for metrics in solution.route_metrics
            if len(metrics.get("nodes", [])) >= 2
        ]
        contexts = self._request_context(solution)
        if not routes or not contexts:
            self.route_native_stats["seconds"] += time.perf_counter() - started
            return chromosome.copy()

        pickup = max(
            contexts,
            key=lambda node: (contexts[node].get("marginal_distance", 0.0), node),
        )
        delivery = self.pairs[pickup]
        reduced_routes = [
            [node for node in route if node not in {pickup, delivery}]
            for route in routes
        ]
        candidate_count = sum(
            (len(route) - 1) * len(route) // 2 for route in reduced_routes
        )
        self.route_native_stats["incremental_candidates"] += candidate_count
        insertions = enumerate_pair_insertions(
            self.inst, reduced_routes, pickup, delivery
        )
        reduced_distances = [
            sum(
                float(self.inst.distance_matrix[left][right])
                for left, right in zip(route, route[1:])
            )
            for route in reduced_routes
        ]
        reduced_inconveniences = [
            optimize_route_schedule(
                self.inst, route
            ).metrics.total_passenger_inconvenience
            for route in reduced_routes
        ]
        reduced_total_distance = sum(reduced_distances)
        reduced_total_inconvenience = sum(reduced_inconveniences)
        feasible = [item for item in insertions if item.result.feasible]
        if feasible:
            self.route_native_stats["feasible_insertions"] += 1
        alternatives = []
        for insertion in feasible or insertions:
            rebuilt = [route.copy() for route in reduced_routes]
            rebuilt[insertion.route_index] = insertion.result.route_nodes
            if rebuilt == routes:
                self.route_native_stats["original_reconstructions_skipped"] += 1
                continue
            distance = (
                reduced_total_distance + insertion.result.distance_delta
            )
            inconvenience = (
                reduced_total_inconvenience
                - reduced_inconveniences[insertion.route_index]
                + insertion.result.schedule.metrics.total_passenger_inconvenience
            )
            alternatives.append((insertion, rebuilt, distance, inconvenience))
        if not alternatives:
            self.route_native_stats["seconds"] += time.perf_counter() - started
            return chromosome.copy()
        pareto = [
            item
            for item in alternatives
            if not any(
                other[2] <= item[2]
                and other[3] <= item[3]
                and (other[2] < item[2] or other[3] < item[3])
                for other in alternatives
            )
        ]
        self.route_native_stats["local_pareto_candidates"] += len(pareto)
        distance_min = min(item[2] for item in pareto)
        distance_range = max(
            max(item[2] for item in pareto) - distance_min, 1e-9
        )
        qos_min = min(item[3] for item in pareto)
        qos_range = max(max(item[3] for item in pareto) - qos_min, 1e-9)
        best, rebuilt_routes, _, _ = min(
            pareto,
            key=lambda item: (
                (item[2] - distance_min) / distance_range
                + (item[3] - qos_min) / qos_range,
                item[0].rank,
            ),
        )
        candidate = [
            node
            for route in rebuilt_routes
            for node in route
            if not self.inst.eh_depot(node)
        ]
        if len(candidate) != len(chromosome) or set(candidate) != set(chromosome):
            self.route_native_stats["seconds"] += time.perf_counter() - started
            return chromosome.copy()
        if candidate != chromosome:
            self.route_native_stats["changed_outputs"] += 1
        self._route_native_expected_routes[tuple(candidate)] = (
            self._canonical_route_assignment(rebuilt_routes)
        )
        self.route_native_stats["seconds"] += time.perf_counter() - started
        return candidate

    def _record_route_native_projection(
        self, chromosome: list[int], solution: SolucaoAvancada
    ) -> None:
        expected = self._route_native_expected_routes.pop(tuple(chromosome), None)
        if expected is None:
            return
        actual_routes = [
            [int(node) for node in metrics.get("nodes", [])]
            for metrics in solution.route_metrics
        ]
        self.route_native_stats["projection_checks"] += 1
        if self._canonical_route_assignment(actual_routes) == expected:
            self.route_native_stats["projection_route_matches"] += 1

    @staticmethod
    def _objective_pair(solution: SolucaoAvancada) -> tuple[float, float]:
        return (
            float(solution.distancia),
            float(solution.inconveniencia_passageiro),
        )

    def _normalized_hypervolume(
        self,
        solutions: list[SolucaoAvancada],
        bounds_from: list[SolucaoAvancada] | None = None,
    ) -> float:
        feasible = [solution for solution in solutions if solution.viavel]
        bounds = [solution for solution in (bounds_from or feasible) if solution.viavel]
        if not feasible or not bounds:
            return 0.0

        distances = [solution.distancia for solution in bounds]
        inconveniences = [solution.inconveniencia_passageiro for solution in bounds]
        min_distance, max_distance = min(distances), max(distances)
        min_qos, max_qos = min(inconveniences), max(inconveniences)
        distance_range = max(max_distance - min_distance, abs(max_distance) * 0.05, 1e-9)
        qos_range = max(max_qos - min_qos, abs(max_qos) * 0.05, 1e-9)
        reference_distance = max_distance + 0.10 * distance_range
        reference_qos = max_qos + 0.10 * qos_range

        points = []
        for solution in feasible:
            normalized_distance = min(
                1.0,
                max(
                    0.0,
                    (solution.distancia - min_distance)
                    / max(reference_distance - min_distance, 1e-9),
                ),
            )
            normalized_qos = min(
                1.0,
                max(
                    0.0,
                    (solution.inconveniencia_passageiro - min_qos)
                    / max(reference_qos - min_qos, 1e-9),
                ),
            )
            points.append((normalized_distance, normalized_qos))

        hypervolume = 0.0
        best_qos = 1.0
        for distance, qos in sorted(set(points)):
            if qos >= best_qos:
                continue
            hypervolume += (1.0 - distance) * (best_qos - qos)
            best_qos = qos
        return max(0.0, hypervolume)

    def _update_local_archive(
        self,
        archive: list[tuple[list[int], SolucaoAvancada]],
        chromosome: list[int],
        solution: SolucaoAvancada,
    ) -> tuple[list[tuple[list[int], SolucaoAvancada]], dict[str, float | bool | int]]:
        event: dict[str, float | bool | int] = {
            "inserted": False,
            "removed": 0,
            "hypervolume_gain": 0.0,
        }
        if not solution.viavel:
            return archive, event
        if any(self.domina(existing, solution) for _, existing in archive):
            return archive, event
        if any(tuple(existing) == tuple(chromosome) for existing, _ in archive):
            return archive, event
        candidate_objectives = self._objective_pair(solution)
        if any(
            all(
                abs(left - right) <= 1e-9
                for left, right in zip(
                    self._objective_pair(existing_solution), candidate_objectives
                )
            )
            for _, existing_solution in archive
        ):
            return archive, event

        retained = [
            (existing_chromosome, existing_solution)
            for existing_chromosome, existing_solution in archive
            if not self.domina(solution, existing_solution)
        ]
        updated = retained + [(chromosome.copy(), solution)]
        before_solutions = [existing for _, existing in archive if existing.viavel]
        after_solutions = [existing for _, existing in updated if existing.viavel]
        common_bounds = before_solutions + [solution]
        before_hv = self._normalized_hypervolume(before_solutions, common_bounds)
        after_hv = self._normalized_hypervolume(after_solutions, common_bounds)
        event.update(
            {
                "inserted": True,
                "removed": len(archive) - len(retained),
                "hypervolume_gain": max(0.0, after_hv - before_hv),
            }
        )
        return updated, event

    def _pareto_assessment(
        self,
        candidate: SolucaoAvancada,
        reference: SolucaoAvancada,
        archive_event: dict[str, float | bool | int] | None = None,
    ) -> dict[str, float | bool]:
        event = archive_event or {}
        inserted = bool(event.get("inserted", False))
        hypervolume_gain = float(event.get("hypervolume_gain", 0.0))
        dominates = self.domina(candidate, reference)
        dominated = self.domina(reference, candidate)
        reward = 0.0

        if candidate.viavel and not reference.viavel:
            reward = 12.0
            preferred = True
        elif not candidate.viavel and reference.viavel:
            preferred = False
        elif not candidate.viavel and not reference.viavel:
            scale = max(abs(reference.violacoes_ponderado), 1.0)
            violation_gain = (
                reference.violacoes_ponderado - candidate.violacoes_ponderado
            ) / scale
            preferred = violation_gain > 1e-12
            reward = min(8.0, max(0.0, 8.0 * violation_gain))
        else:
            distance_gain = (
                reference.distancia - candidate.distancia
            ) / max(abs(reference.distancia), 1.0)
            qos_gain = (
                reference.inconveniencia_passageiro
                - candidate.inconveniencia_passageiro
            ) / max(abs(reference.inconveniencia_passageiro), 1.0)
            balanced_gain = max(0.0, distance_gain) + max(0.0, qos_gain)
            reward = (
                (8.0 if dominates else 0.0)
                + (4.0 if inserted else 0.0)
                + min(4.0, 20.0 * hypervolume_gain)
                + min(2.0, 4.0 * balanced_gain)
            )
            preferred = bool(dominates or (not dominated and inserted))

        return {
            "preferred": preferred,
            "success": bool(dominates or inserted),
            "dominates": dominates,
            "dominated": dominated,
            "archive_inserted": inserted,
            "hypervolume_gain": hypervolume_gain,
            "reward": reward,
        }

    def _normalized_deterioration(
        self, candidate: SolucaoAvancada, reference: SolucaoAvancada
    ) -> float:
        if candidate.viavel != reference.viavel:
            return 10.0 if not candidate.viavel else 0.0
        if not candidate.viavel:
            return max(
                0.0,
                (candidate.violacoes_ponderado - reference.violacoes_ponderado)
                / max(abs(reference.violacoes_ponderado), 1.0),
            )
        distance_loss = max(
            0.0,
            (candidate.distancia - reference.distancia)
            / max(abs(reference.distancia), 1.0),
        )
        qos_loss = max(
            0.0,
            (
                candidate.inconveniencia_passageiro
                - reference.inconveniencia_passageiro
            )
            / max(abs(reference.inconveniencia_passageiro), 1.0),
        )
        return distance_loss + qos_loss

    def _record_operator(
        self,
        category: str,
        name: str,
        success: bool,
        gain: float,
        evaluations: int,
        seconds: float,
        assessment: dict[str, float | bool] | None = None,
    ) -> None:
        stats = self.alns_stats[category][name]
        stats["calls"] += 1
        stats["successes"] += int(success)
        stats["total_gain"] += max(0.0, gain)
        stats["evaluations"] += evaluations
        stats["seconds"] += seconds
        if assessment is None:
            reward = 5.0 if success else 0.2
            reward += min(5.0, max(0.0, gain) / 10.0)
        else:
            reward = max(0.1, float(assessment.get("reward", 0.0)))
            stats["archive_insertions"] += int(
                bool(assessment.get("archive_inserted", False))
            )
            stats["dominance_improvements"] += int(
                bool(assessment.get("dominates", False))
            )
            stats["hypervolume_gain"] += max(
                0.0, float(assessment.get("hypervolume_gain", 0.0))
            )
        stats["total_reward"] += reward
        stats["segment_reward"] += reward
        stats["segment_calls"] += 1
        if stats["segment_calls"] >= self.alns_adaptation_segment:
            weights = {
                "destroy": self.alns_operator_weights,
                "repair": self.alns_repair_weights,
                "intensify": self.alns_intensification_weights,
            }[category]
            average_reward = stats["segment_reward"] / stats["segment_calls"]
            weights[name] = (
                (1.0 - self.alns_reaction_factor) * weights[name]
                + self.alns_reaction_factor * max(0.1, average_reward)
            )
            stats["segment_reward"] = 0.0
            stats["segment_calls"] = 0

    def refine_with_budget(
        self,
        chromosome: List[int],
        evaluation_budget: int | None = None,
    ) -> List[int]:
        budget = max(4, evaluation_budget or self.alns_evaluation_budget)
        evaluation_limit = self.avaliacoes + budget
        incumbent = chromosome.copy()
        incumbent_solution = self.avaliar_solucao(incumbent)
        best = incumbent.copy()
        best_solution = incumbent_solution
        archive: list[tuple[list[int], SolucaoAvancada]] = []
        provenance: dict[tuple[int, ...], dict] = {}
        archive, _ = self._update_local_archive(
            archive, incumbent, incumbent_solution
        )
        temperature = (
            0.05
            if self.alns_reward_mode == "pareto_archive"
            else max(1.0, 0.05 * self._score_escalar(incumbent_solution))
        )
        stagnant_iterations = 0

        while self.avaliacoes < evaluation_limit:
            archive_before = {tuple(item[0]) for item in archive}
            iteration_start = time.perf_counter()
            evaluations_before = self.avaliacoes
            blocks = self._cromossomo_to_blocks(incumbent)
            if len(blocks) < 4:
                break
            destroy = self._weighted_choice(
                self._effective_operator_weights(
                    "destroy", self.alns_operator_weights
                )
            )
            repair = self._weighted_choice(
                self._effective_operator_weights(
                    "repair", self.alns_repair_weights
                )
            )
            max_remove_count = max(
                1,
                min(
                    len(blocks) - 1,
                    round(len(blocks) * self.alns_destroy_fraction),
                ),
            )
            remove_count = max_remove_count
            selected = set(
                self._select_destroy_pickups(
                    incumbent_solution, destroy, remove_count
                )
            )
            removed = [block for block in blocks if block[0] in selected]
            remaining = [block for block in blocks if block[0] not in selected]
            repaired = self._repair(remaining, removed, repair, evaluation_limit)
            candidate_chromosome = self._blocks_to_cromossomo(repaired)
            candidate_solution = self.avaliar_solucao(candidate_chromosome)
            base_trace = {
                "destroy": destroy,
                "repair": repair,
                "intensify": [],
            }
            provenance[tuple(candidate_chromosome)] = dict(base_trace)
            archive, candidate_archive_event = self._update_local_archive(
                archive, candidate_chromosome, candidate_solution
            )

            if self.alns_reward_mode == "pareto_archive":
                candidate_is_dominated = any(
                    self.domina(archive_solution, candidate_solution)
                    for _, archive_solution in archive
                )
                if candidate_is_dominated:
                    local_best_chromosome = incumbent
                    local_best_solution = incumbent_solution
                    local_best_event = {
                        "inserted": False,
                        "removed": 0,
                        "hypervolume_gain": 0.0,
                    }
                else:
                    local_best_chromosome = candidate_chromosome
                    local_best_solution = candidate_solution
                    local_best_event = candidate_archive_event
            else:
                local_best_chromosome = best
                local_best_solution = best_solution
                local_best_event = candidate_archive_event
            selected_intensifiers: list[str] = []
            for trial in range(self.alns_intensification_trials):
                if self.avaliacoes >= evaluation_limit:
                    break
                if (
                    trial == 0
                    and "relocate_request" in self.alns_intensification_weights
                ):
                    intensify = "relocate_request"
                elif (
                    trial == 1
                    and "swap_requests" in self.alns_intensification_weights
                ):
                    intensify = "swap_requests"
                else:
                    intensify = self._weighted_choice(
                        self._effective_operator_weights(
                            "intensify", self.alns_intensification_weights
                        )
                    )
                intensify_start = time.perf_counter()
                intensify_evaluations = self.avaliacoes
                previous_local_score = self._score_escalar(local_best_solution)
                local_chromosome = self._intensification_candidate(
                    local_best_chromosome, intensify
                )
                local_solution = self.avaliar_solucao(local_chromosome)
                if intensify == "route_native_reinsert":
                    self._record_route_native_projection(
                        local_chromosome, local_solution
                    )
                local_trace = {
                    "destroy": destroy,
                    "repair": repair,
                    "intensify": selected_intensifiers + [intensify],
                }
                provenance[tuple(local_chromosome)] = local_trace
                archive, local_archive_event = self._update_local_archive(
                    archive, local_chromosome, local_solution
                )
                assessment = None
                if self.alns_reward_mode == "pareto_archive":
                    assessment = self._pareto_assessment(
                        local_solution, local_best_solution, local_archive_event
                    )
                    local_is_better = bool(assessment["preferred"])
                    local_gain = float(assessment["reward"])
                    local_success = bool(assessment["success"])
                else:
                    local_is_better = self._score_escalar(
                        local_solution
                    ) < self._score_escalar(local_best_solution)
                    local_gain = previous_local_score - self._score_escalar(
                        local_solution
                    )
                    local_success = local_gain > 0.0
                if local_is_better:
                    local_best_chromosome = local_chromosome
                    local_best_solution = local_solution
                    local_best_event = local_archive_event
                    selected_intensifiers.append(intensify)
                self._record_operator(
                    "intensify",
                    intensify,
                    local_success,
                    local_gain,
                    self.avaliacoes - intensify_evaluations,
                    time.perf_counter() - intensify_start,
                    assessment,
                )
            if self.alns_reward_mode == "pareto_archive":
                local_assessment = self._pareto_assessment(
                    local_best_solution, candidate_solution, local_best_event
                )
                use_local_best = bool(local_assessment["preferred"])
            else:
                use_local_best = self._score_escalar(
                    local_best_solution
                ) < self._score_escalar(candidate_solution)
            if use_local_best:
                candidate_chromosome = local_best_chromosome
                candidate_solution = local_best_solution
                candidate_archive_event = local_best_event

            current_score = self._score_escalar(incumbent_solution)
            candidate_score = self._score_escalar(candidate_solution)
            if self.alns_reward_mode == "pareto_archive":
                candidate_assessment = self._pareto_assessment(
                    candidate_solution,
                    incumbent_solution,
                    candidate_archive_event,
                )
                accept = bool(candidate_assessment["preferred"])
                if not accept and candidate_solution.viavel == incumbent_solution.viavel:
                    deterioration = self._normalized_deterioration(
                        candidate_solution, incumbent_solution
                    )
                    acceptance_cap = (
                        0.05 if candidate_assessment["dominated"] else 0.15
                    )
                    acceptance_probability = min(
                        acceptance_cap,
                        math.exp(
                            -max(0.0, deterioration) / max(temperature, 1e-9)
                        ),
                    )
                    accept = random.random() < acceptance_probability
                elif (
                    not accept
                    and not candidate_solution.viavel
                    and candidate_solution.violacoes <= self.alns_boundary_epsilon
                ):
                    accept = random.random() < 0.02
            else:
                candidate_assessment = None
                delta = candidate_score - current_score
                accept = delta < 0.0
                if not accept and candidate_solution.viavel == incumbent_solution.viavel:
                    accept = random.random() < math.exp(
                        -max(0.0, delta) / temperature
                    )
                elif (
                    not accept
                    and not candidate_solution.viavel
                    and candidate_solution.violacoes <= self.alns_boundary_epsilon
                ):
                    accept = random.random() < 0.10
            if accept:
                incumbent = candidate_chromosome
                incumbent_solution = candidate_solution
            if self.alns_reward_mode == "pareto_archive":
                best_gain = float(candidate_assessment["reward"])
                improved_best = bool(candidate_assessment["success"])
            else:
                best_gain = self._score_escalar(best_solution) - candidate_score
                improved_best = candidate_solution.viavel and (
                    self.domina(candidate_solution, best_solution)
                    or candidate_score < self._score_escalar(best_solution)
                )
            if improved_best:
                if self.domina(candidate_solution, best_solution) or not best_solution.viavel:
                    best = candidate_chromosome
                    best_solution = candidate_solution
                self.alns_improvements += 1

            elapsed = time.perf_counter() - iteration_start
            used_evaluations = self.avaliacoes - evaluations_before
            self._record_operator(
                "destroy",
                destroy,
                improved_best,
                best_gain,
                used_evaluations,
                elapsed,
                candidate_assessment,
            )
            self._record_operator(
                "repair",
                repair,
                improved_best,
                best_gain,
                used_evaluations,
                elapsed,
                candidate_assessment,
            )
            temperature *= self.alns_cooling_rate
            archive_after = {tuple(item[0]) for item in archive}
            progressed = improved_best or archive_after != archive_before
            stagnant_iterations = 0 if progressed else stagnant_iterations + 1
            if used_evaluations == 0:
                break
            if (
                self.alns_stagnation_patience > 0
                and stagnant_iterations >= self.alns_stagnation_patience
            ):
                self.alns_stagnation_stops += 1
                break
        selection_pool = archive or [(best.copy(), best_solution)]
        self.last_refinement_archive = selection_pool
        self.last_refinement_provenance = provenance
        min_distance = min(solution.distancia for _, solution in selection_pool)
        max_distance = max(solution.distancia for _, solution in selection_pool)
        min_qos = min(solution.inconveniencia_passageiro for _, solution in selection_pool)
        max_qos = max(solution.inconveniencia_passageiro for _, solution in selection_pool)

        def compromise_score(item) -> tuple[float, float]:
            _, solution = item
            distance_range = max(max_distance - min_distance, 1e-12)
            qos_range = max(max_qos - min_qos, 1e-12)
            normalized = (
                (solution.distancia - min_distance) / distance_range
                + (solution.inconveniencia_passageiro - min_qos) / qos_range
            )
            return normalized, self._score_escalar(solution)

        return min(selection_pool, key=compromise_score)[0].copy()

    def aplicar_alns(self, cromossomo: List[int]) -> List[int]:
        if self.max_evaluations is not None:
            warmup_limit = math.ceil(
                self.max_evaluations * self.alns_warmup_fraction
            )
            if self.avaliacoes < warmup_limit:
                self.alns_warmup_skips += 1
                return cromossomo.copy()
        self.alns_evolution_stats["calls"] += 1
        before = self.avaliacoes
        try:
            refined = self.refine_with_budget(
                cromossomo, self.alns_evaluation_budget
            )
        finally:
            self.alns_evolution_stats["evaluations"] += self.avaliacoes - before
        self.alns_evolution_stats["changed_outputs"] += int(refined != cromossomo)
        return refined

    def _record_alns_candidate(self, solution: SolucaoAvancada) -> None:
        key = tuple(solution.cromossomo)
        self._alns_generation_candidates.add(key)
        self._alns_all_candidates.add(key)
        self.alns_evolution_stats["evaluated_candidates"] += 1

    def _record_alns_environmental_survival(
        self, population: List[SolucaoAvancada]
    ) -> None:
        survivors = {tuple(solution.cromossomo) for solution in population}
        self.alns_evolution_stats["environmental_survivors"] += len(
            self._alns_generation_candidates & survivors
        )
        self._alns_generation_candidates.clear()

    def _refresh_alns_archive_survival(self) -> None:
        archive = {tuple(solution.cromossomo) for solution in self.elite_archive}
        self.alns_evolution_stats["archive_survivors"] = len(
            self._alns_all_candidates & archive
        )

    def operator_statistics(self) -> dict:
        self._refresh_alns_archive_survival()
        return {
            "weights": {
                "destroy": self.alns_operator_weights,
                "repair": self.alns_repair_weights,
                "intensify": self.alns_intensification_weights,
            },
            "statistics": self.alns_stats,
            "persistence": self.alns_persistence_stats,
            "context_weights": self.alns_context_weights,
            "feasible_repair": self.feasible_repair_stats,
            "route_native_repair": dict(self.route_native_stats),
            "warmup": {
                "fraction": self.alns_warmup_fraction,
                "skips": self.alns_warmup_skips,
            },
            "stagnation": {
                "patience": self.alns_stagnation_patience,
                "stops": self.alns_stagnation_stops,
            },
            "evolution": dict(self.alns_evolution_stats),
        }

    def record_persistent_operator_outcome(
        self,
        provenance: dict | None,
        *,
        accepted: bool,
        survived: bool,
        reward: float,
        context: str | None = None,
    ) -> None:
        if not provenance:
            return
        operators = {
            "destroy": [provenance.get("destroy")],
            "repair": [provenance.get("repair")],
            "intensify": list(provenance.get("intensify", [])),
        }
        for category, names in operators.items():
            for name in names:
                if name not in self.alns_persistence_stats[category]:
                    continue
                stats = self.alns_persistence_stats[category][name]
                stats["selected_refinements"] += 1
                stats["accepted_refinements"] += int(accepted)
                stats["survived_selection"] += int(survived)
                stats["positive_contributions"] += int(survived and reward > 0.0)
                stats["total_persistent_reward"] += reward if survived else 0.0
                if self.alns_contextual_persistence:
                    active_context = (
                        context if context in self.alns_context_weights else "mixed"
                    )
                    weights = self.alns_context_weights[active_context][category]
                    if survived and reward > 0.0:
                        target = min(2.0, 1.0 + 5.0 * reward)
                    elif survived:
                        target = 0.75
                    elif accepted:
                        target = 0.50
                    else:
                        target = self.alns_min_exploration_weight
                    updated = (
                        (1.0 - self.alns_context_reaction_factor) * weights[name]
                        + self.alns_context_reaction_factor * target
                    )
                    weights[name] = max(
                        self.alns_min_exploration_weight, updated
                    )


def main() -> None:
    parser = argparse.ArgumentParser(description="NSGA-II com ALNS forte para DARP")
    parser.add_argument("--instance", required=True)
    parser.add_argument("--pop-size", type=int, default=50)
    parser.add_argument("--generations", type=int, default=100)
    parser.add_argument("--seed", type=int, default=None)
    parser.add_argument("--alns-evaluation-budget", type=int, default=24)
    parser.add_argument("--output", default="results/nsga2_strong_alns.json")
    args = parser.parse_args()
    instance = read_cordeau_instance(args.instance)
    solver = NSGA2StrongALNS(
        instance,
        pop_size=args.pop_size,
        generations=args.generations,
        instance_path=args.instance,
        seed=args.seed,
        alns_evaluation_budget=args.alns_evaluation_budget,
    )
    pareto = solver.evoluir()
    salvar_results_advanced(
        pareto,
        solver.historico,
        instance,
        output_path=args.output,
        external_archive=solver.elite_archive,
        execution_metadata={
            "algorithm": "NSGA-II Strong Route-Aware ALNS",
            "evaluations": solver.avaliacoes,
            "decoder_mode": solver.decoder_mode,
            "objective_mode": solver.objective_mode,
            "objectives": ["distance", "passenger_inconvenience"],
            "operator_statistics": solver.operator_statistics(),
        },
    )


if __name__ == "__main__":
    main()
