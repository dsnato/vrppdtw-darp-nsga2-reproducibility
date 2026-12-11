"""Boundary-cooperative memetic NSGA-II for constrained DARP."""

from __future__ import annotations

import math
import random
import statistics
import time
from typing import List

from nsga2_strong_alns import NSGA2StrongALNS
from nsga2_v6_advanced import (
    SolucaoAvancada,
    calculate_population_diversity,
    ox_with_pairs,
    pair_relocation_mutation,
    pair_swap_mutation,
)


class BCMADARP(NSGA2StrongALNS):
    """Coevolucao entre solucoes viaveis e uma banda quase viavel."""

    def __init__(
        self,
        *args,
        boundary_archive_size: int | None = None,
        boundary_mating_probability: float = 0.35,
        boundary_boundary_probability: float = 0.05,
        max_evaluations: int | None = None,
        memetic_warmup_ratio: float = 0.20,
        memetic_tradeoff_tolerance: float = 0.03,
        memetic_activation_mode: str = "fixed",
        memetic_activation_patience: int = 2,
        memetic_diversity_threshold: float = 0.60,
        memetic_improvement_tolerance: float = 1e-3,
        memetic_utility_min_trials: int = 3,
        memetic_utility_exploration_interval: int = 4,
        memetic_utility_margin: float = 1.0,
        memetic_utility_prior_rate: float = 1e-4,
        memetic_utility_ewma_alpha: float = 0.30,
        memetic_evaluation_quota_ratio: float = 0.20,
        memetic_decoder_portfolio: bool = False,
        memetic_decoder_budget: int = 2,
        memetic_decoder_modes: tuple[str, ...] | None = None,
        memetic_decoder_min_trials: int = 3,
        memetic_decoder_min_selection_rate: float = 0.20,
        memetic_decoder_exploration_interval: int = 4,
        **kwargs,
    ):
        seed = kwargs.get("seed")
        kwargs.setdefault("prob_alns", 0.0)
        super().__init__(*args, **kwargs)
        self.boundary_archive_size = boundary_archive_size or max(10, self.pop_size // 2)
        self.boundary_mating_probability = boundary_mating_probability
        self.boundary_boundary_probability = boundary_boundary_probability
        self.max_evaluations = (
            max(self.pop_size, int(max_evaluations))
            if max_evaluations is not None
            else None
        )
        self.memetic_warmup_ratio = min(0.90, max(0.0, memetic_warmup_ratio))
        self.memetic_tradeoff_tolerance = max(
            0.0, float(memetic_tradeoff_tolerance)
        )
        if memetic_activation_mode not in {
            "fixed",
            "adaptive",
            "utility",
            "hv_quota",
        }:
            raise ValueError(
                "memetic_activation_mode deve ser 'fixed', 'adaptive', "
                "'utility' ou 'hv_quota'"
            )
        self.memetic_activation_mode = memetic_activation_mode
        self.memetic_rng = random.Random(
            seed + 9173 if seed is not None else None
        )
        self.memetic_activation_patience = max(
            1, int(memetic_activation_patience)
        )
        self.memetic_diversity_threshold = min(
            1.0, max(0.0, float(memetic_diversity_threshold))
        )
        self.memetic_improvement_tolerance = max(
            0.0, float(memetic_improvement_tolerance)
        )
        self.memetic_utility_min_trials = max(1, int(memetic_utility_min_trials))
        self.memetic_utility_exploration_interval = max(
            1, int(memetic_utility_exploration_interval)
        )
        self.memetic_utility_margin = max(0.0, float(memetic_utility_margin))
        self.memetic_utility_prior_rate = max(
            0.0, float(memetic_utility_prior_rate)
        )
        self.memetic_utility_ewma_alpha = min(
            1.0, max(0.0, float(memetic_utility_ewma_alpha))
        )
        self.memetic_evaluation_quota_ratio = min(
            1.0, max(0.0, float(memetic_evaluation_quota_ratio))
        )
        self.memetic_decoder_portfolio = bool(memetic_decoder_portfolio)
        self.memetic_decoder_budget = max(0, int(memetic_decoder_budget))
        self.memetic_decoder_min_trials = max(1, int(memetic_decoder_min_trials))
        self.memetic_decoder_min_selection_rate = min(
            1.0, max(0.0, float(memetic_decoder_min_selection_rate))
        )
        self.memetic_decoder_exploration_interval = max(
            1, int(memetic_decoder_exploration_interval)
        )
        self._decoder_portfolio_last_exploration_generation = -1
        self.memetic_decoder_modes = tuple(
            memetic_decoder_modes
            or ("feasibility_balanced_pruned_schedule_optimizer",)
        )
        allowed_decoder_modes = {
            "feasibility_first_schedule_optimizer",
            "feasibility_balanced_schedule_optimizer",
            "feasibility_balanced_pruned_schedule_optimizer",
        }
        if not set(self.memetic_decoder_modes).issubset(allowed_decoder_modes):
            raise ValueError("Modo invalido no portfolio memetico de decoders")
        self.boundary_archive: list[SolucaoAvancada] = []
        self.boundary_initial_epsilon = 1.0
        self.boundary_migrations = 0
        self.boundary_offspring = 0
        self.boundary_improvements = 0
        self.memetic_attempts = 0
        self.memetic_refinements = 0
        self.memetic_acceptances = 0
        self.memetic_rejections = 0
        self.memetic_evaluations = 0
        self.memetic_active_generations = 0
        self.memetic_inactive_generations = 0
        self.memetic_stagnation = 0
        self.memetic_best_distance = math.inf
        self.memetic_best_qos = math.inf
        self.memetic_utility_trials = 0
        self.memetic_utility_total_reward = 0.0
        self.memetic_utility_total_evaluations = 0
        self.memetic_evolution_utility_rate = 0.0
        self.memetic_utility_log: list[dict] = []
        self.decoder_portfolio_stats = {
            "attempts": 0,
            "evaluations": 0,
            "selections": 0,
            "runtime": 0.0,
            "skipped": 0,
            "explorations": 0,
            "modes": {
                mode: {"evaluations": 0, "selections": 0}
                for mode in self.memetic_decoder_modes
            },
        }
        self._pending_memetic_utility: list[dict] = []
        self._memetic_last_activation_evaluations = self.avaliacoes
        self.memetic_activation_log: list[dict] = []
        self._memetic_enabled_this_generation = False
        self._memetic_activation_reason = "not_initialized"
        self._memetic_generation_diagnostics: dict = {}
        self._memetic_operator_context = "mixed"
        self.boundary_log: list[dict] = []
        self.execution_log["parameters"].update(
            {
                "algorithm": "BC-MA-DARP",
                "boundary_archive_size": self.boundary_archive_size,
                "boundary_mating_probability": boundary_mating_probability,
                "boundary_boundary_probability": boundary_boundary_probability,
                "max_evaluations": self.max_evaluations,
                "memetic_warmup_ratio": self.memetic_warmup_ratio,
                "memetic_alns_probability": self.prob_alns,
                "memetic_tradeoff_tolerance": self.memetic_tradeoff_tolerance,
                "memetic_activation_mode": self.memetic_activation_mode,
                "memetic_activation_patience": self.memetic_activation_patience,
                "memetic_diversity_threshold": self.memetic_diversity_threshold,
                "memetic_improvement_tolerance": self.memetic_improvement_tolerance,
                "memetic_utility_min_trials": self.memetic_utility_min_trials,
                "memetic_utility_exploration_interval": (
                    self.memetic_utility_exploration_interval
                ),
                "memetic_utility_margin": self.memetic_utility_margin,
                "memetic_utility_prior_rate": self.memetic_utility_prior_rate,
                "memetic_utility_ewma_alpha": self.memetic_utility_ewma_alpha,
                "memetic_evaluation_quota_ratio": (
                    self.memetic_evaluation_quota_ratio
                ),
                "memetic_decoder_portfolio": self.memetic_decoder_portfolio,
                "memetic_decoder_budget": self.memetic_decoder_budget,
                "memetic_decoder_modes": list(self.memetic_decoder_modes),
                "memetic_decoder_min_trials": self.memetic_decoder_min_trials,
                "memetic_decoder_min_selection_rate": (
                    self.memetic_decoder_min_selection_rate
                ),
                "memetic_decoder_exploration_interval": (
                    self.memetic_decoder_exploration_interval
                ),
            }
        )

    def _remaining_evaluations(self) -> int | None:
        if self.max_evaluations is None:
            return None
        return max(0, self.max_evaluations - self.avaliacoes)

    def _can_evaluate(self) -> bool:
        remaining = self._remaining_evaluations()
        return remaining is None or remaining > 0

    def _memetic_evaluation_quota(self) -> int:
        total_budget = self.max_evaluations
        if total_budget is None:
            total_budget = self.pop_size * max(1, self.gens)
        return int(total_budget * self.memetic_evaluation_quota_ratio)

    def _remaining_memetic_quota(self) -> int:
        return max(0, self._memetic_evaluation_quota() - self.memetic_evaluations)

    def _memetic_warmup_generations(self) -> int:
        planned_generations = self.gens
        if self.max_evaluations is not None:
            offspring_budget = max(0, self.max_evaluations - self.pop_size)
            planned_generations = min(
                self.gens,
                max(1, math.ceil(offspring_budget / max(1, self.pop_size))),
            )
        return int(planned_generations * self.memetic_warmup_ratio)

    def _update_memetic_activation(
        self,
        generation: int,
        population: List[SolucaoAvancada],
    ) -> None:
        feasible = [solution for solution in population if solution.viavel]
        feasible_ratio = len(feasible) / max(1, len(population))
        if feasible_ratio <= 0.20:
            self._memetic_operator_context = "infeasible"
        elif feasible_ratio >= 0.80:
            self._memetic_operator_context = "feasible"
        else:
            self._memetic_operator_context = "mixed"
        objective_pool = feasible or population
        best_distance = min(solution.distancia for solution in objective_pool)
        best_qos = min(
            solution.inconveniencia_passageiro for solution in objective_pool
        )
        previous_best_distance = self.memetic_best_distance
        previous_best_qos = self.memetic_best_qos
        distance_improved = best_distance < previous_best_distance * (
            1.0 - self.memetic_improvement_tolerance
        )
        qos_improved = best_qos < previous_best_qos * (
            1.0 - self.memetic_improvement_tolerance
        )
        generation_reward = 0.0
        if math.isfinite(previous_best_distance):
            generation_reward += max(
                0.0,
                (previous_best_distance - best_distance)
                / max(abs(previous_best_distance), 1.0),
            )
        if math.isfinite(previous_best_qos):
            generation_reward += max(
                0.0,
                (previous_best_qos - best_qos)
                / max(abs(previous_best_qos), 1.0),
            )
        evaluation_delta = max(
            1, self.avaliacoes - self._memetic_last_activation_evaluations
        )
        observed_evolution_rate = generation_reward / evaluation_delta
        if generation > 0:
            alpha = self.memetic_utility_ewma_alpha
            self.memetic_evolution_utility_rate = (
                alpha * observed_evolution_rate
                + (1.0 - alpha) * self.memetic_evolution_utility_rate
            )
        self._memetic_last_activation_evaluations = self.avaliacoes
        if distance_improved or qos_improved:
            self.memetic_best_distance = min(
                self.memetic_best_distance, best_distance
            )
            self.memetic_best_qos = min(self.memetic_best_qos, best_qos)
            self.memetic_stagnation = 0
        else:
            self.memetic_stagnation += 1

        diversity = float(
            calculate_population_diversity(population)["diversity_ratio"]
        )
        low_diversity = diversity <= self.memetic_diversity_threshold
        boundary_active = bool(self.boundary_archive)
        warmup = self._memetic_warmup_generations()

        if self.prob_alns <= 0.0:
            active = False
            reason = "disabled"
        elif generation < warmup:
            active = False
            reason = "warmup"
        elif self.memetic_activation_mode == "fixed":
            active = True
            reason = "fixed"
        elif self.memetic_activation_mode in {"utility", "hv_quota"}:
            expected_rate = self._expected_memetic_utility_rate()
            opportunity_rate = max(
                self.memetic_utility_prior_rate,
                self.memetic_utility_margin * self.memetic_evolution_utility_rate,
            )
            exploration_due = (
                (generation - warmup) % self.memetic_utility_exploration_interval == 0
            )
            if (
                self.memetic_activation_mode == "hv_quota"
                and self._remaining_memetic_quota() < 4
            ):
                active = False
                reason = "memetic_quota_exhausted"
            elif self.memetic_utility_trials < self.memetic_utility_min_trials:
                active = True
                reason = f"{self.memetic_activation_mode}_bootstrap"
            elif expected_rate >= opportunity_rate:
                active = True
                reason = f"{self.memetic_activation_mode}_competitive"
            elif exploration_due:
                active = True
                reason = f"{self.memetic_activation_mode}_exploration"
            else:
                active = False
                reason = f"{self.memetic_activation_mode}_below_opportunity"
        elif self.memetic_stagnation >= 2 * self.memetic_activation_patience:
            active = True
            reason = "prolonged_stagnation"
        elif (
            self.memetic_stagnation >= self.memetic_activation_patience
            and low_diversity
            and boundary_active
        ):
            active = True
            reason = "stagnation_low_diversity_boundary"
        elif (
            self.memetic_stagnation >= self.memetic_activation_patience
            and low_diversity
        ):
            active = True
            reason = "stagnation_low_diversity"
        elif (
            self.memetic_stagnation >= self.memetic_activation_patience
            and boundary_active
        ):
            active = True
            reason = "stagnation_boundary"
        else:
            active = False
            reason = "healthy_progress"

        self._memetic_enabled_this_generation = active
        self._memetic_activation_reason = reason
        diagnostics = {
            "generation": generation,
            "active": active,
            "reason": reason,
            "stagnation": self.memetic_stagnation,
            "diversity": diversity,
            "low_diversity": low_diversity,
            "boundary_active": boundary_active,
            "boundary_size": len(self.boundary_archive),
            "best_distance": best_distance,
            "best_qos": best_qos,
            "generation_reward": generation_reward,
            "observed_evolution_rate": observed_evolution_rate,
            "evolution_utility_rate": self.memetic_evolution_utility_rate,
            "expected_memetic_utility_rate": self._expected_memetic_utility_rate(),
            "utility_trials": self.memetic_utility_trials,
            "feasible_ratio": feasible_ratio,
            "operator_context": self._memetic_operator_context,
            "memetic_quota": self._memetic_evaluation_quota(),
            "remaining_memetic_quota": self._remaining_memetic_quota(),
        }
        self._memetic_generation_diagnostics = diagnostics
        self.memetic_activation_log.append(diagnostics)
        if active:
            self.memetic_active_generations += 1
        else:
            self.memetic_inactive_generations += 1

    def _expected_memetic_utility_rate(self) -> float:
        prior_evaluations = max(1, self.alns_evaluation_budget)
        return (
            self.memetic_utility_prior_rate * prior_evaluations
            + self.memetic_utility_total_reward
        ) / (prior_evaluations + self.memetic_utility_total_evaluations)

    def _memetic_refinement_reward(
        self,
        original: SolucaoAvancada,
        refined: SolucaoAvancada,
        accepted: bool,
    ) -> float:
        if not accepted:
            return 0.0
        if refined.viavel and not original.viavel:
            return 1.0 + min(1.0, self.boundary_distance(original))
        if not refined.viavel and not original.viavel:
            return max(
                0.0,
                (original.violacoes_ponderado - refined.violacoes_ponderado)
                / max(abs(original.violacoes_ponderado), 1.0),
            )
        if not refined.viavel:
            return 0.0
        distance_gain = (
            original.distancia - refined.distancia
        ) / max(abs(original.distancia), 1.0)
        qos_gain = (
            original.inconveniencia_passageiro
            - refined.inconveniencia_passageiro
        ) / max(abs(original.inconveniencia_passageiro), 1.0)
        return max(0.0, distance_gain + qos_gain)

    def _record_memetic_utility(
        self,
        original: SolucaoAvancada,
        refined: SolucaoAvancada,
        refined_chromosome: list[int],
        evaluations: int,
        accepted: bool,
        generation: int,
    ) -> None:
        evaluations = max(1, int(evaluations))
        self._pending_memetic_utility.append(
            {
                "generation": generation,
                "accepted": accepted,
                "evaluations": evaluations,
                "local_reward": self._memetic_refinement_reward(
                    original, refined, accepted
                ),
                "chromosome": tuple(refined_chromosome),
                "refined_solution": refined,
                "operator_provenance": self.last_refinement_provenance.get(
                    tuple(refined_chromosome), {}
                ),
                "operator_context": self._memetic_operator_context,
                "original_feasible": original.viavel,
                "refined_feasible": refined.viavel,
                "original_distance": original.distancia,
                "refined_distance": refined.distancia,
                "original_qos": original.inconveniencia_passageiro,
                "refined_qos": refined.inconveniencia_passageiro,
            }
        )

    @staticmethod
    def _hypervolume_2d(
        points: list[tuple[float, float]],
        reference: tuple[float, float],
    ) -> float:
        previous_y = reference[1]
        hypervolume = 0.0
        for x_value, y_value in sorted(set(points)):
            if x_value >= reference[0] or y_value >= previous_y:
                continue
            hypervolume += (reference[0] - x_value) * (previous_y - y_value)
            previous_y = y_value
        return hypervolume

    def _marginal_hv_contribution(
        self,
        target: SolucaoAvancada,
        population: List[SolucaoAvancada],
    ) -> float:
        feasible = [solution for solution in population if solution.viavel]
        if not target.viavel or not any(solution is target for solution in feasible):
            return 0.0
        points = [
            (float(solution.distancia), float(solution.inconveniencia_passageiro))
            for solution in feasible
        ]
        x_values = [point[0] for point in points]
        y_values = [point[1] for point in points]
        x_span = max(x_values) - min(x_values)
        y_span = max(y_values) - min(y_values)
        x_padding = x_span if x_span > 1e-12 else max(abs(max(x_values)), 1.0) * 0.10
        y_padding = y_span if y_span > 1e-12 else max(abs(max(y_values)), 1.0) * 0.10
        reference = (max(x_values) + 0.10 * x_padding, max(y_values) + 0.10 * y_padding)
        area = max(
            (reference[0] - min(x_values)) * (reference[1] - min(y_values)),
            1e-12,
        )
        without_target = [
            (float(solution.distancia), float(solution.inconveniencia_passageiro))
            for solution in feasible
            if solution is not target
        ]
        contribution = self._hypervolume_2d(points, reference) - self._hypervolume_2d(
            without_target, reference
        )
        return max(0.0, contribution / area)

    def _finalize_memetic_utility(
        self,
        selected_population: List[SolucaoAvancada],
        generation: int,
    ) -> None:
        remaining = []
        for item in self._pending_memetic_utility:
            if item["generation"] > generation:
                remaining.append(item)
                continue
            refined_solution = item["refined_solution"]
            survived = item["accepted"] and any(
                solution is refined_solution for solution in selected_population
            )
            if survived and self.memetic_activation_mode == "hv_quota":
                if refined_solution.viavel:
                    reward = self._marginal_hv_contribution(
                        refined_solution, selected_population
                    )
                else:
                    reward = item["local_reward"]
            else:
                reward = item["local_reward"] if survived else 0.0
            evaluations = item["evaluations"]
            self.memetic_utility_trials += 1
            self.memetic_utility_total_reward += reward
            self.memetic_utility_total_evaluations += evaluations
            persistent_reward = 0.0
            if survived:
                persistent_reward = (
                    self._marginal_hv_contribution(
                        refined_solution, selected_population
                    )
                    if refined_solution.viavel
                    else item["local_reward"]
                )
            self.record_persistent_operator_outcome(
                item["operator_provenance"],
                accepted=item["accepted"],
                survived=survived,
                reward=persistent_reward,
                context=item["operator_context"],
            )
            log_item = dict(item)
            log_item.pop("chromosome")
            log_item.pop("refined_solution")
            log_item.pop("operator_provenance")
            log_item.update(
                {
                    "survived_selection": survived,
                    "reward": reward,
                    "persistent_reward": persistent_reward,
                    "reward_per_evaluation": reward / evaluations,
                    "expected_rate_after": self._expected_memetic_utility_rate(),
                }
            )
            self.memetic_utility_log.append(log_item)
        self._pending_memetic_utility = remaining

    def _memetic_refine(
        self,
        chromosome: list[int],
        solution: SolucaoAvancada,
        generation: int,
    ) -> tuple[list[int], SolucaoAvancada]:
        if (
            self.prob_alns <= 0.0
            or not self._memetic_enabled_this_generation
        ):
            return chromosome, solution
        self.memetic_attempts += 1
        if self.memetic_rng.random() >= self.prob_alns:
            return chromosome, solution

        remaining = self._remaining_evaluations()
        budget = self.alns_evaluation_budget
        if remaining is not None:
            budget = min(budget, remaining)
        if self.memetic_activation_mode == "hv_quota":
            budget = min(budget, self._remaining_memetic_quota())
        minimum_budget = 1 if self.memetic_decoder_portfolio else 4
        if budget < minimum_budget:
            return chromosome, solution

        evaluations_before = self.avaliacoes
        self.alns_current_context = self._memetic_operator_context
        portfolio_budget = 0
        if self._decoder_portfolio_should_run(generation):
            portfolio_budget = min(self.memetic_decoder_budget, budget)
        alns_budget = budget - portfolio_budget
        if alns_budget >= 4:
            refined_chromosome = self.refine_with_budget(chromosome, alns_budget)
            refined_solution = next(
                (
                    candidate
                    for candidate_chromosome, candidate in self.last_refinement_archive
                    if tuple(candidate_chromosome) == tuple(refined_chromosome)
                ),
                solution,
            )
        else:
            refined_chromosome = chromosome
            refined_solution = solution

        selected_mode = None
        if portfolio_budget > 0:
            refined_solution, selected_mode = self._refine_with_decoder_portfolio(
                refined_chromosome,
                solution,
                refined_solution,
                portfolio_budget,
            )
            if selected_mode is not None:
                self.last_refinement_provenance[tuple(refined_chromosome)] = {
                    "decoder_portfolio": selected_mode,
                }
        self.memetic_refinements += 1
        evaluations_used = self.avaliacoes - evaluations_before
        self.memetic_evaluations += evaluations_used

        accepted = self._accept_memetic_refinement(solution, refined_solution)
        self._record_memetic_utility(
            solution,
            refined_solution,
            refined_chromosome,
            evaluations_used,
            accepted,
            generation,
        )
        if not accepted:
            self.memetic_rejections += 1
            return chromosome, solution
        self.memetic_acceptances += 1
        return refined_chromosome, refined_solution

    def _decoder_portfolio_should_run(self, generation: int) -> bool:
        if not self.memetic_decoder_portfolio or self.memetic_decoder_budget <= 0:
            return False
        evaluations = int(self.decoder_portfolio_stats["evaluations"])
        selections = int(self.decoder_portfolio_stats["selections"])
        if evaluations < self.memetic_decoder_min_trials:
            return True
        selection_rate = selections / max(1, evaluations)
        if selection_rate >= self.memetic_decoder_min_selection_rate:
            return True
        exploration_due = (
            generation % self.memetic_decoder_exploration_interval == 0
            and generation != self._decoder_portfolio_last_exploration_generation
        )
        if exploration_due:
            self._decoder_portfolio_last_exploration_generation = generation
            self.decoder_portfolio_stats["explorations"] += 1
            return True
        self.decoder_portfolio_stats["skipped"] += 1
        return False

    def _evaluate_with_decoder_mode(
        self,
        chromosome: list[int],
        decoder_mode: str,
    ) -> SolucaoAvancada:
        previous_mode = self.decoder_mode
        previous_cache = self.use_evaluation_cache
        try:
            self.decoder_mode = decoder_mode
            self.use_evaluation_cache = False
            return self.avaliar_solucao(chromosome)
        finally:
            self.decoder_mode = previous_mode
            self.use_evaluation_cache = previous_cache

    def _refine_with_decoder_portfolio(
        self,
        chromosome: list[int],
        original: SolucaoAvancada,
        incumbent: SolucaoAvancada,
        budget: int,
    ) -> tuple[SolucaoAvancada, str | None]:
        self.decoder_portfolio_stats["attempts"] += 1
        candidates: list[tuple[str | None, SolucaoAvancada]] = [(None, incumbent)]
        started = time.perf_counter()
        for decoder_mode in self.memetic_decoder_modes[:budget]:
            if not self._can_evaluate():
                break
            candidate = self._evaluate_with_decoder_mode(chromosome, decoder_mode)
            self.decoder_portfolio_stats["evaluations"] += 1
            self.decoder_portfolio_stats["modes"][decoder_mode]["evaluations"] += 1
            if self._accept_memetic_refinement(original, candidate):
                candidates.append((decoder_mode, candidate))
        self.decoder_portfolio_stats["runtime"] += time.perf_counter() - started

        distance_scale = max(abs(original.distancia), 1.0)
        qos_scale = max(abs(original.inconveniencia_passageiro), 1.0)
        selected_mode, selected = min(
            candidates,
            key=lambda item: (
                not item[1].viavel,
                item[1].violacoes_ponderado,
                item[1].distancia / distance_scale
                + item[1].inconveniencia_passageiro / qos_scale,
            ),
        )
        if selected_mode is not None:
            self.decoder_portfolio_stats["selections"] += 1
            self.decoder_portfolio_stats["modes"][selected_mode]["selections"] += 1
        return selected, selected_mode

    def _accept_memetic_refinement(
        self,
        original: SolucaoAvancada,
        refined: SolucaoAvancada,
    ) -> bool:
        if self.domina(refined, original):
            return True
        if self.domina(original, refined):
            return False
        if refined.viavel != original.viavel:
            return refined.viavel
        if not refined.viavel:
            return refined.violacoes_ponderado < original.violacoes_ponderado

        distance_gain = (
            original.distancia - refined.distancia
        ) / max(abs(original.distancia), 1.0)
        qos_gain = (
            original.inconveniencia_passageiro
            - refined.inconveniencia_passageiro
        ) / max(abs(original.inconveniencia_passageiro), 1.0)
        total_improvement = max(0.0, distance_gain) + max(0.0, qos_gain)
        total_loss = max(0.0, -distance_gain) + max(0.0, -qos_gain)
        return bool(
            total_improvement > 1e-9
            and total_loss <= self.memetic_tradeoff_tolerance
            and total_improvement >= total_loss
        )

    def normalized_violation_vector(self, solution: SolucaoAvancada) -> tuple[float, ...]:
        requests = max(1.0, float(len(self.inst.requests)))
        horizon = max(1.0, float(self.inst.planning_horizon))
        ride_scale = max(1.0, float(self.inst.max_ride_time) * requests)
        vehicles = max(1.0, float(self.inst.num_vehicles))
        return (
            solution.violacao_janela / horizon,
            solution.violacao_capacidade / requests,
            solution.violacao_precedencia / requests,
            solution.violacao_atendimento / ride_scale,
            solution.violacao_duracao / horizon,
            solution.violacao_frota / vehicles,
        )

    def boundary_distance(self, solution: SolucaoAvancada) -> float:
        vector = self.normalized_violation_vector(solution)
        return math.sqrt(sum(value * value for value in vector))

    def boundary_epsilon(self, generation: int) -> float:
        progress = generation / max(1, self.gens - 1)
        return max(1e-6, self.boundary_initial_epsilon * (1.0 - progress) ** 2)

    def _objective_angle(self, solution: SolucaoAvancada) -> float:
        return math.atan2(
            max(0.0, solution.inconveniencia_passageiro),
            max(1e-12, solution.distancia),
        )

    def update_boundary_archive(
        self, candidates: List[SolucaoAvancada], generation: int
    ) -> None:
        epsilon = self.boundary_epsilon(generation)
        unique = {}
        for solution in self.boundary_archive + candidates:
            if solution.viavel:
                continue
            distance = self.boundary_distance(solution)
            if distance <= epsilon:
                key = tuple(solution.cromossomo)
                current = unique.get(key)
                if current is None or distance < self.boundary_distance(current):
                    unique[key] = solution
        pool = list(unique.values())
        pool.sort(key=lambda sol: (self.boundary_distance(sol), self._score_escalar(sol)))
        selected: list[SolucaoAvancada] = []
        while pool and len(selected) < self.boundary_archive_size:
            if not selected:
                selected.append(pool.pop(0))
                continue
            chosen = max(
                pool,
                key=lambda sol: (
                    min(
                        abs(self._objective_angle(sol) - self._objective_angle(other))
                        for other in selected
                    ),
                    -self.boundary_distance(sol),
                ),
            )
            selected.append(chosen)
            pool.remove(chosen)
        self.boundary_archive = selected

    def _environmental_selection(
        self, population: List[SolucaoAvancada]
    ) -> List[SolucaoAvancada]:
        fronts = self.fast_non_dominated_sort(population)
        selected = []
        for front in fronts:
            if len(selected) + len(front) <= self.pop_size:
                selected.extend(population[index] for index in front)
                continue
            self.calcular_crowding_distance(population, front)
            ordered = sorted(
                front,
                key=lambda index: population[index].crowding_distance,
                reverse=True,
            )
            selected.extend(
                population[index] for index in ordered[: self.pop_size - len(selected)]
            )
            break
        return selected

    def _mutate_boundary_child(self, chromosome: list[int]) -> list[int]:
        if random.random() < 0.5:
            return pair_relocation_mutation(chromosome, self.pairs, self.inst)
        return pair_swap_mutation(chromosome, self.pairs, self.inst)

    def _select_parent(self, pool: List[SolucaoAvancada]) -> SolucaoAvancada:
        return pool[0] if len(pool) == 1 else self.selecionar_torneio(pool)

    def evoluir(self) -> List[SolucaoAvancada]:
        population = self.inicializar_populacao()
        infeasible = [solution for solution in population if not solution.viavel]
        if infeasible:
            distances = [self.boundary_distance(solution) for solution in infeasible]
            self.boundary_initial_epsilon = max(1e-6, statistics.median(distances) * 1.5)
        self.update_boundary_archive(infeasible, 0)

        for generation in range(self.gens):
            if not self._can_evaluate():
                break
            self._update_memetic_activation(generation, population)
            fronts = self.fast_non_dominated_sort(population)
            for front in fronts:
                self.calcular_crowding_distance(population, front)
            feasible_main = [solution for solution in population if solution.viavel]
            parent_pool = feasible_main or population
            children = []
            source_counts = {"ff": 0, "fi": 0, "ii": 0}
            attempts = 0
            while (
                len(children) < self.pop_size
                and self._can_evaluate()
                and attempts < self.pop_size * 20
            ):
                attempts += 1
                source = "ff"
                if (
                    self.boundary_archive
                    and self.boundary_mating_probability > 0.0
                    and random.random() < self.boundary_mating_probability
                ):
                    source = "fi"
                if (
                    len(self.boundary_archive) >= 2
                    and self.boundary_boundary_probability > 0.0
                    and random.random() < self.boundary_boundary_probability
                ):
                    source = "ii"
                if source == "ii":
                    parent_a, parent_b = random.sample(self.boundary_archive, 2)
                elif source == "fi":
                    parent_a = self._select_parent(parent_pool)
                    parent_b = random.choice(self.boundary_archive)
                else:
                    parent_a = self._select_parent(parent_pool)
                    parent_b = self._select_parent(parent_pool)
                child, _ = ox_with_pairs(
                    parent_a.cromossomo, parent_b.cromossomo, self.pairs
                )
                child = self._mutate_boundary_child(child)
                solution = self.avaliar_solucao(child)
                child, solution = self._memetic_refine(
                    child, solution, generation
                )
                source_counts[source] += 1
                if source != "ff":
                    self.boundary_offspring += 1
                    if solution.viavel:
                        self.boundary_migrations += 1
                children.append(solution)

            if not children:
                break

            combined = population + children
            self.update_boundary_archive(
                [solution for solution in combined if not solution.viavel], generation
            )
            population = self._environmental_selection(combined)
            self._finalize_memetic_utility(population, generation)
            self.atualizar_archive([solution for solution in population if solution.viavel])
            self._log_geracao(generation, population)
            entry = {
                "generation": generation,
                "epsilon": self.boundary_epsilon(generation),
                "boundary_size": len(self.boundary_archive),
                "sources": source_counts,
                "migrations": self.boundary_migrations,
                "memetic": {
                    "attempts": self.memetic_attempts,
                    "refinements": self.memetic_refinements,
                    "acceptances": self.memetic_acceptances,
                    "rejections": self.memetic_rejections,
                    "evaluations": self.memetic_evaluations,
                    "decoder_portfolio": {
                        "attempts": self.decoder_portfolio_stats["attempts"],
                        "evaluations": self.decoder_portfolio_stats["evaluations"],
                        "selections": self.decoder_portfolio_stats["selections"],
                    },
                    "activation": self._memetic_generation_diagnostics,
                },
            }
            self.boundary_log.append(entry)
            self.execution_log["generations"][-1]["boundary_coevolution"] = entry

        feasible = [solution for solution in population if solution.viavel]
        final_pool = feasible or population
        fronts = self.fast_non_dominated_sort(final_pool)
        pareto = [final_pool[index] for index in fronts[0]]
        self.execution_log["boundary_archive"] = [
            self._individual_to_log(solution) for solution in self.boundary_archive
        ]
        self.execution_log["boundary_log"] = self.boundary_log
        self.execution_log["memetic_summary"] = {
            "attempts": self.memetic_attempts,
            "refinements": self.memetic_refinements,
            "acceptances": self.memetic_acceptances,
            "rejections": self.memetic_rejections,
            "evaluations": self.memetic_evaluations,
            "activation_mode": self.memetic_activation_mode,
            "active_generations": self.memetic_active_generations,
            "inactive_generations": self.memetic_inactive_generations,
            "activation_log": self.memetic_activation_log,
            "utility_trials": self.memetic_utility_trials,
            "utility_total_reward": self.memetic_utility_total_reward,
            "utility_total_evaluations": self.memetic_utility_total_evaluations,
            "expected_utility_rate": self._expected_memetic_utility_rate(),
            "evolution_utility_rate": self.memetic_evolution_utility_rate,
            "utility_log": self.memetic_utility_log,
            "evaluation_quota": self._memetic_evaluation_quota(),
            "remaining_evaluation_quota": self._remaining_memetic_quota(),
            "decoder_portfolio": self.decoder_portfolio_stats,
        }
        return pareto
