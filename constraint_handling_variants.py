"""Isolated constraint-handling variants for the BC-MA-DARP ablation."""

from __future__ import annotations

import statistics
from typing import List

from bc_ma_darp import BCMADARP
from nsga2_v6_advanced import SolucaoAvancada


class CDPOnlyDARP(BCMADARP):
    """BC-MA evolutionary engine using only Deb's constraint domination."""

    def __init__(self, *args, **kwargs):
        kwargs["boundary_mating_probability"] = 0.0
        kwargs["boundary_boundary_probability"] = 0.0
        super().__init__(*args, **kwargs)
        self.execution_log["parameters"]["constraint_variant"] = "cdp_only"

    def update_boundary_archive(
        self, candidates: List[SolucaoAvancada], generation: int
    ) -> None:
        del candidates, generation
        self.boundary_archive = []


class EpsilonConstrainedDARP(CDPOnlyDARP):
    """Treat near-feasible solutions as epsilon-feasible during early generations."""

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.epsilon_initial = 1.0
        self.epsilon_generation = 0
        self.execution_log["parameters"]["constraint_variant"] = "epsilon_only"

    def inicializar_populacao(self) -> List[SolucaoAvancada]:
        population = super().inicializar_populacao()
        distances = [
            self.boundary_distance(solution)
            for solution in population
            if not solution.viavel
        ]
        if distances:
            self.epsilon_initial = max(1e-6, statistics.median(distances) * 1.5)
        return population

    def epsilon(self) -> float:
        progress = self.epsilon_generation / max(1, self.gens - 1)
        return max(1e-6, self.epsilon_initial * (1.0 - progress) ** 2)

    def update_boundary_archive(
        self, candidates: List[SolucaoAvancada], generation: int
    ) -> None:
        del candidates
        self.epsilon_generation = generation
        self.boundary_archive = []

    def domina(self, left: SolucaoAvancada, right: SolucaoAvancada) -> bool:
        epsilon = self.epsilon()
        left_distance = self.boundary_distance(left)
        right_distance = self.boundary_distance(right)
        left_epsilon_feasible = left.viavel or left_distance <= epsilon
        right_epsilon_feasible = right.viavel or right_distance <= epsilon

        if left_epsilon_feasible != right_epsilon_feasible:
            return left_epsilon_feasible
        if not left_epsilon_feasible:
            if abs(left_distance - right_distance) > 1e-12:
                return left_distance < right_distance
            return left.distancia < right.distancia

        left_objectives = self.objetivos_2d(left)
        right_objectives = self.objetivos_2d(right)
        return all(
            left_value <= right_value
            for left_value, right_value in zip(left_objectives, right_objectives)
        ) and any(
            left_value < right_value
            for left_value, right_value in zip(left_objectives, right_objectives)
        )


class BoundaryArchiveNoMigrationDARP(BCMADARP):
    """Maintain the near-feasible archive without using it to create offspring."""

    def __init__(self, *args, **kwargs):
        kwargs["boundary_mating_probability"] = 0.0
        kwargs["boundary_boundary_probability"] = 0.0
        super().__init__(*args, **kwargs)
        self.execution_log["parameters"][
            "constraint_variant"
        ] = "archive_no_migration"
