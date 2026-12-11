"""NSGA-III para DARP/VRPPDTW, em variantes simples e hibrida."""

from __future__ import annotations

import argparse
import math
import random
from typing import List, Sequence

from nsga2_v6_advanced import (
    NSGA2Advanced,
    SolucaoAvancada,
    ox_with_pairs,
    pair_relocation_mutation,
    pair_swap_mutation,
    route_segment_mutation,
    salvar_results_advanced,
)
from src.instance_readers.cordeau_reader import read_cordeau_instance


def _compositions(total: int, parts: int, prefix: tuple[int, ...] = ()):
    if parts == 1:
        yield prefix + (total,)
        return
    for value in range(total + 1):
        yield from _compositions(total - value, parts - 1, prefix + (value,))


def generate_reference_directions(objectives: int, population_size: int) -> List[tuple[float, ...]]:
    """Gera direcoes Das-Dennis suficientes para cobrir a populacao."""
    divisions = 1
    while math.comb(divisions + objectives - 1, objectives - 1) < population_size:
        divisions += 1
    return [
        tuple(value / divisions for value in composition)
        for composition in _compositions(divisions, objectives)
    ]


class NSGA3(NSGA2Advanced):
    """NSGA-III com niching por direcoes de referencia e restricoes de Deb."""

    objective_names = ("distancia", "tempo_total", "tempo_espera", "num_rotas")

    def __init__(self, *args, enhanced: bool = False, **kwargs):
        self.enhanced = enhanced
        kwargs.setdefault("decoder_mode", "hybrid_capacity" if enhanced else "legacy")
        kwargs.setdefault("prob_local_search", 0.15 if enhanced else 0.0)
        kwargs.setdefault("prob_alns", 0.25 if enhanced else 0.0)
        kwargs.setdefault("local_search_attempts", 6 if enhanced else 2)
        kwargs.setdefault("alns_iterations", 2 if enhanced else 1)
        kwargs.setdefault("alns_destroy_fraction", 0.20)
        super().__init__(*args, **kwargs)
        self.reference_directions = generate_reference_directions(
            len(self.objective_names), self.pop_size
        )
        variant = "hybrid" if enhanced else "simple"
        self.execution_log["parameters"].update({
            "algorithm": f"NSGA-III {variant}",
            "objectives": list(self.objective_names),
            "reference_directions": len(self.reference_directions),
        })

    def objective_vector(self, solution: SolucaoAvancada) -> tuple[float, ...]:
        return tuple(float(getattr(solution, name)) for name in self.objective_names)

    def domina(self, a: SolucaoAvancada, b: SolucaoAvancada) -> bool:
        if a.viavel != b.viavel:
            return a.viavel
        if not a.viavel and not b.viavel:
            if abs(a.violacoes_ponderado - b.violacoes_ponderado) > 1e-9:
                return a.violacoes_ponderado < b.violacoes_ponderado
            return a.distancia < b.distancia
        obj_a = self.objective_vector(a)
        obj_b = self.objective_vector(b)
        return all(x <= y for x, y in zip(obj_a, obj_b)) and any(
            x < y for x, y in zip(obj_a, obj_b)
        )

    def _normalized_vectors(self, population: Sequence[SolucaoAvancada]) -> List[tuple[float, ...]]:
        vectors = [self.objective_vector(solution) for solution in population]
        ideal = [min(vector[i] for vector in vectors) for i in range(len(self.objective_names))]
        nadir = [max(vector[i] for vector in vectors) for i in range(len(self.objective_names))]
        return [
            tuple(
                (vector[i] - ideal[i]) / max(1e-12, nadir[i] - ideal[i])
                for i in range(len(self.objective_names))
            )
            for vector in vectors
        ]

    @staticmethod
    def _perpendicular_distance(vector: Sequence[float], direction: Sequence[float]) -> float:
        norm = math.sqrt(sum(value * value for value in direction))
        unit = [value / max(norm, 1e-12) for value in direction]
        projection = sum(value * axis for value, axis in zip(vector, unit))
        return math.sqrt(sum(
            (value - projection * axis) ** 2 for value, axis in zip(vector, unit)
        ))

    def _associate(self, vectors: Sequence[Sequence[float]]) -> List[tuple[int, float]]:
        associations = []
        for vector in vectors:
            distances = [
                self._perpendicular_distance(vector, direction)
                for direction in self.reference_directions
            ]
            reference = min(range(len(distances)), key=distances.__getitem__)
            associations.append((reference, distances[reference]))
        return associations

    def environmental_selection(self, combined: List[SolucaoAvancada]) -> List[SolucaoAvancada]:
        fronts = self.fast_non_dominated_sort(combined)
        selected_indices: List[int] = []
        last_front: List[int] = []
        for front in fronts:
            if len(selected_indices) + len(front) <= self.pop_size:
                selected_indices.extend(front)
            else:
                last_front = front
                break
        if len(selected_indices) >= self.pop_size or not last_front:
            return [combined[index] for index in selected_indices[: self.pop_size]]

        normalized = self._normalized_vectors(combined)
        associations = self._associate(normalized)
        niche_count = [0] * len(self.reference_directions)
        for index in selected_indices:
            niche_count[associations[index][0]] += 1

        candidates = set(last_front)
        while len(selected_indices) < self.pop_size and candidates:
            active_references = {associations[index][0] for index in candidates}
            minimum_niche = min(niche_count[ref] for ref in active_references)
            reference_pool = [
                ref for ref in active_references if niche_count[ref] == minimum_niche
            ]
            reference = random.choice(reference_pool)
            reference_candidates = [
                index for index in candidates if associations[index][0] == reference
            ]
            if niche_count[reference] == 0:
                chosen = min(reference_candidates, key=lambda index: associations[index][1])
            else:
                chosen = random.choice(reference_candidates)
            selected_indices.append(chosen)
            candidates.remove(chosen)
            niche_count[reference] += 1

        return [combined[index] for index in selected_indices]

    def _offspring(self, population: List[SolucaoAvancada]) -> List[SolucaoAvancada]:
        offspring: List[SolucaoAvancada] = []
        while len(offspring) < self.pop_size:
            parent1 = self.selecionar_torneio(population)
            parent2 = self.selecionar_torneio(population)
            if random.random() < self.prob_crossover:
                children = ox_with_pairs(parent1.cromossomo, parent2.cromossomo, self.pairs)
            else:
                children = (parent1.cromossomo.copy(), parent2.cromossomo.copy())

            for child in children:
                if random.random() < self.prob_mutacao:
                    operator = random.randrange(4)
                    if operator == 0:
                        child = pair_relocation_mutation(child, self.pairs, self.inst)
                    elif operator == 1:
                        child = pair_swap_mutation(child, self.pairs, self.inst)
                    elif operator == 2:
                        child = route_segment_mutation(child, self.inst)
                    else:
                        child = self._mutacao_simples(child, self.inst)
                if self.enhanced and random.random() < self.prob_busca_local:
                    child = self.busca_local_pares(child)
                if self.enhanced and random.random() < self.prob_alns:
                    child = self.aplicar_alns(child)
                offspring.append(self.avaliar_solucao(child))
                if len(offspring) >= self.pop_size:
                    break
        return offspring

    def evoluir(self) -> List[SolucaoAvancada]:
        variant = "HYBRID" if self.enhanced else "SIMPLE"
        print(f"NSGA-III {variant}: pop={self.pop_size}, generations={self.gens}")
        population = self.inicializar_populacao()
        for generation in range(self.gens):
            fronts = self.fast_non_dominated_sort(population)
            for front in fronts:
                self.calcular_crowding_distance(population, front)
            offspring = self._offspring(population)
            combined = population + offspring
            self.atualizar_penalidades_adaptativas(combined)
            population = self.environmental_selection(combined)
            self.atualizar_archive(population)
            self._log_geracao(generation, population)

        fronts = self.fast_non_dominated_sort(population)
        pareto = [population[index] for index in fronts[0]]
        pareto.sort(key=lambda solution: (not solution.viavel, solution.distancia))
        self.execution_log["pareto_front"] = [self._individual_to_log(sol) for sol in pareto]
        self.execution_log["external_archive"] = [
            self._individual_to_log(sol) for sol in self.elite_archive
        ]
        self.salvar_execution_log()
        return pareto


def main() -> None:
    parser = argparse.ArgumentParser(description="NSGA-III simples ou hibrido para DARP/VRPPDTW.")
    parser.add_argument("--instance", required=True)
    parser.add_argument("--variant", choices=["simple", "hybrid"], default="simple")
    parser.add_argument("--pop-size", type=int, default=50)
    parser.add_argument("--generations", type=int, default=100)
    parser.add_argument("--seed", type=int, default=None)
    parser.add_argument("--output", default="results/nsga3_results.json")
    args = parser.parse_args()

    instance = read_cordeau_instance(args.instance)
    solver = NSGA3(
        instance,
        pop_size=args.pop_size,
        generations=args.generations,
        instance_path=args.instance,
        seed=args.seed,
        enhanced=args.variant == "hybrid",
    )
    pareto = solver.evoluir()
    salvar_results_advanced(
        pareto,
        solver.historico,
        instance,
        output_path=args.output,
        external_archive=solver.elite_archive,
        execution_metadata={
            "algorithm": f"NSGA-III {args.variant}",
            "evaluations": solver.avaliacoes,
            "reference_directions": len(solver.reference_directions),
            "decoder_mode": solver.decoder_mode,
            "alns_improvements": solver.alns_improvements,
        },
    )
    print(f"[OK] Resultado salvo em {args.output}")


if __name__ == "__main__":
    main()
