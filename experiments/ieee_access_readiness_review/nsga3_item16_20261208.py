"""Item 16 (Péricles): constrained NSGA-III on the article's loop. New dated module (8/12/2026); no hash-bound file edited.

NSGA3Factorial subclasses run_ablation_study.FactorialNSGA2 and leaves the evolutionary loop of
nsga2_v6_advanced.NSGA2Advanced.evoluir untouched (same initialization, offspring count, crossover, mutations,
immigrants, decoder, evaluation counter and archive). Only two things change, following Deb and Jain (2014)
and Jain and Deb (2014) for the constrained case:

1. Environmental selection of the splitting front. The loop sorts pop+offspring into fronts (with the
   constraint-dominance rule of FactorialNSGA2), keeps whole fronts while they fit and, for the first front that
   does not fit, keeps the members with the largest `crowding_distance`. Here `calcular_crowding_distance`, when
   called on that splitting front, does NSGA-III niching instead and writes scores so that the descending sort
   picks exactly the niching choice:
   - feasible splitting front: ideal point, extreme points by ASF, hyperplane intercepts (fallback to the
     maximum translated value per axis when the hyperplane is degenerate), association to Das-Dennis reference
     directions by perpendicular distance, niche counts from the already selected members, and the niche-preserving
     choice (closest member for an empty niche, random member otherwise);
   - infeasible splitting front: under constraint dominance all members are infeasible; the smallest weighted
     violation is kept first, ties broken at random.
   On every other call (initial population, new population before the tournament) the scores are set to zero,
   because NSGA-III uses no crowding distance.
2. Mating selection: constrained binary tournament (feasible beats infeasible; two infeasible: smaller weighted
   violation; two feasible: random), instead of rank and crowding distance.

The splitting front is recognised by identity: fast_non_dominated_sort stores the pool and its fronts, and the
loop calls calcular_crowding_distance on that same pool right after sorting it.
"""
from __future__ import annotations

import math
import random
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from experiments.article_vrppdtw.run_ablation_study import FactorialNSGA2  # noqa: E402


def das_dennis(objectives: int, divisions: int):
    """All points of the unit simplex with coordinates in {0, 1/p, ..., 1}."""
    out = []

    def rec(prefix, left, parts):
        if parts == 1:
            out.append(tuple(prefix + [left]))
            return
        for v in range(left + 1):
            rec(prefix + [v], left - v, parts - 1)

    rec([], divisions, objectives)
    return [tuple(c / divisions for c in p) for p in out]


def _solve(matrix, rhs):
    """Gaussian elimination with partial pivoting; None when singular."""
    n = len(rhs)
    a = [list(map(float, row)) + [float(b)] for row, b in zip(matrix, rhs)]
    for col in range(n):
        piv = max(range(col, n), key=lambda r: abs(a[r][col]))
        if abs(a[piv][col]) < 1e-12:
            return None
        a[col], a[piv] = a[piv], a[col]
        for r in range(n):
            if r != col:
                f = a[r][col] / a[col][col]
                for c in range(col, n + 1):
                    a[r][c] -= f * a[col][c]
    return [a[i][n] / a[i][i] for i in range(n)]


def normalize(values):
    """Deb and Jain (2014) normalization of a list of objective vectors (minimization)."""
    m = len(values[0])
    ideal = [min(v[j] for v in values) for j in range(m)]
    trans = [[v[j] - ideal[j] for j in range(m)] for v in values]
    extremes = []
    for i in range(m):
        w = [1e-6] * m
        w[i] = 1.0
        extremes.append(min(trans, key=lambda t: max(t[j] / w[j] for j in range(m))))
    nadir = [max(t[j] for t in trans) for j in range(m)]
    intercepts = None
    b = _solve(extremes, [1.0] * m)
    if b is not None and all(x > 1e-12 for x in b):
        intercepts = [1.0 / x for x in b]
        if any(not math.isfinite(a) or a <= 1e-10 for a in intercepts):
            intercepts = None
    if intercepts is None:
        intercepts = nadir
    intercepts = [a if a > 1e-12 else 1.0 for a in intercepts]
    return [[t[j] / intercepts[j] for j in range(m)] for t in trans]


def associate(normalized, directions):
    """Index of the closest reference direction (perpendicular distance) and that distance."""
    out = []
    for f in normalized:
        best, best_d = None, None
        for k, w in enumerate(directions):
            ww = sum(x * x for x in w)
            proj = sum(a * b for a, b in zip(f, w)) / ww
            d = math.sqrt(sum((a - proj * b) ** 2 for a, b in zip(f, w)))
            if best_d is None or d < best_d - 1e-15:
                best, best_d = k, d
        out.append((best, best_d))
    return out


def niching(selected_values, front_values, k, directions, rng=random):
    """Return the indices (into front_values) of the k members chosen by NSGA-III niche preservation."""
    norm = normalize(list(selected_values) + list(front_values))
    assoc = associate(norm, directions)
    sel_assoc, front_assoc = assoc[:len(selected_values)], assoc[len(selected_values):]
    rho = [0] * len(directions)
    for j, _ in sel_assoc:
        rho[j] += 1
    remaining = set(range(len(front_values)))
    active = set(range(len(directions)))
    chosen = []
    while len(chosen) < k:
        low = min(rho[j] for j in active)
        j = rng.choice(sorted(d for d in active if rho[d] == low))
        members = sorted(i for i in remaining if front_assoc[i][0] == j)
        if not members:
            active.discard(j)
            continue
        if rho[j] == 0:
            pick = min(members, key=lambda i: (front_assoc[i][1], i))
        else:
            pick = rng.choice(members)
        chosen.append(pick)
        remaining.discard(pick)
        rho[j] += 1
    return chosen


class NSGA3Factorial(FactorialNSGA2):
    """Constrained NSGA-III using the article loop; see module docstring."""

    def __init__(self, *args, reference_divisions, **kwargs):
        super().__init__(*args, **kwargs)
        self.reference_directions = das_dennis(len(self.objective_names), reference_divisions)
        self.reference_divisions = reference_divisions
        self._pool = None
        self._fronts = None
        self.niching_calls = {'feasible': 0, 'infeasible': 0}
        self.execution_log['parameters']['algorithm'] = 'NSGA-III (constrained, Jain and Deb 2014) on the article loop'
        self.execution_log['parameters']['reference_directions'] = len(self.reference_directions)

    def fast_non_dominated_sort(self, populacao):
        fronts = super().fast_non_dominated_sort(populacao)
        self._pool, self._fronts = populacao, [list(f) for f in fronts]
        return fronts

    def selecionar_torneio(self, populacao):
        a, b = random.sample(populacao, 2)
        if a.viavel != b.viavel:
            return a if a.viavel else b
        if not a.viavel:
            if a.violacoes_ponderado != b.violacoes_ponderado:
                return a if a.violacoes_ponderado < b.violacoes_ponderado else b
        return random.choice((a, b))

    def calcular_crowding_distance(self, populacao, indices):
        for i in indices:
            populacao[i].crowding_distance = 0.0
        if populacao is not self._pool or not indices:
            return
        key = sorted(indices)
        position = next((p for p, f in enumerate(self._fronts) if sorted(f) == key), None)
        if position is None:
            return
        selected = [i for f in self._fronts[:position] for i in f]
        k = self.pop_size - len(selected)
        if k <= 0 or k >= len(indices):
            return
        front = list(indices)
        if all(populacao[i].viavel for i in front):
            self.niching_calls['feasible'] += 1
            values = lambda idx: [[float(getattr(populacao[i], n)) for n in self.objective_names] for i in idx]  # noqa: E731
            chosen = [front[c] for c in niching(values(selected), values(front), k, self.reference_directions)]
        else:
            self.niching_calls['infeasible'] += 1
            shuffled = front[:]
            random.shuffle(shuffled)
            chosen = sorted(shuffled, key=lambda i: populacao[i].violacoes_ponderado)[:k]
        for rank, i in enumerate(chosen):
            populacao[i].crowding_distance = float(len(chosen) - rank)
        for i in front:
            if i not in chosen:
                populacao[i].crowding_distance = -1.0
