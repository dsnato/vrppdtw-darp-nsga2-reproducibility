"""Item 17 (author's decision, 8/12/2026): single-objective ALNS baseline INSPIRED BY Ropke and Pisinger (2006).

New dated module (9/12/2026). PREPARATION ONLY: no campaign was run with it. No existing file is edited; the project's
reader, route scheduler and independent validator are only imported.

Reference: S. Ropke and D. Pisinger, "An adaptive large neighborhood search heuristic for the pickup and delivery
problem with time windows", Transportation Science 40(4):455-472, 2006 (below: "R&P").

What it does
------------
Minimises total distance on a Cordeau DARP instance with a FIXED fleet (instance.num_veiculos routes, some may stay
empty). Requests that cannot be inserted stay in a request bank and are penalised by BANK_PENALTY per request in the
search objective (R&P's gamma*|U| term). The final solution is feasible only if the bank is empty AND the project's
independent validator accepts the routes with the time profiles produced by the project's route scheduler.

Components (R&P section numbers are not quoted; see PROTOCOLO_PROPOSTO_ITEM17_20261209.md for deviations):
- removal: random, worst (randomised with p_worst) and Shaw/relatedness (randomised with p);
- insertion: basic greedy and regret-k for k in {2, 3, 4, m} restricted to k <= m (duplicates dropped);
- noise in insertion costs (C' = max(0, C + U[-maxN, maxN]), maxN = eta * max distance), switched on or off by its
  own adaptive weights;
- adaptive weights by roulette wheel, segment of 100 iterations, scores sigma1/2/3 and reaction factor r;
- simulated-annealing acceptance with start temperature such that a solution W_START worse than the initial one is
  accepted with probability 0.5.

Feasibility of a route (used inside insertion and in the full evaluation)
-------------------------------------------------------------------------
A route is feasible when (i) the vehicle load stays within [0, Q] and (ii) the schedule returned by
src.route_schedule_optimizer.optimize_route_schedule (forward time slack, the same scheduler the article's decoder uses
in mode route_schedule_optimizer) has time-window, ride-time and route-duration violations summing to <= FEAS_TOL.
Before calling the scheduler, insertion positions are pre-screened by NECESSARY conditions only (capacity, earliest-
start time windows, no-wait lower bounds of ride time and route duration); the pre-screen never discards a position
the scheduler would accept (triangle inequality holds for the Euclidean Cordeau matrices; tested in the unit tests).
Insertion positions inside a route are examined in increasing order of distance increase and the first one accepted
by the scheduler is the best feasible position of that route (exact with respect to the scheduler).

One evaluation
--------------
One evaluation = one COMPLETE solution (all routes, after destroy + repair, or the initial construction) scheduled
route by route with optimize_route_schedule and checked by src.independent_route_validator.validate_routes_independently.
The budget counts these complete evaluations: the initial solution is evaluation 1 and each ALNS iteration produces
exactly one more, so max_evaluations = 1000 means 1 construction + 999 iterations. Every iteration counts, including
repeats of an already visited solution (conservative for the ALNS). Internal probes of single routes during insertion
are NOT counted as evaluations, just as the NSGA-II decoder's internal insertion probes are not; their number is
reported (scheduler_calls, insertion_probes) for transparency.

  python -m experiments.ieee_access_readiness_review.alns_item17_20261209 \
      --instance benchmarks/cordeau_darp/official/a2-16 --seed 42001 --max-evaluations 1000 --output-dir <new dir>
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import platform
import random
import sys
import time
from dataclasses import dataclass, field
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
from src.independent_route_validator import validate_routes_independently  # noqa: E402
from src.instance_readers.cordeau_reader import read_cordeau_instance  # noqa: E402
from src.route_schedule_optimizer import optimize_route_schedule  # noqa: E402

# --------------------------------------------------------------------------------------------------------------------
# Parameters. Values marked "R&P" are the tuned values reported by Ropke and Pisinger (2006), written here from the
# author team's reading of the paper; they MUST be checked against the PDF before the protocol is frozen.
# --------------------------------------------------------------------------------------------------------------------
W_START = 0.05             # R&P: start temperature so that a solution 5% worse than the initial one is accepted w.p. 0.5
COOLING_RATE_PAPER = 0.99975  # R&P: cooling rate c per iteration (for 25000 iterations)
PAPER_ITERATIONS = 25000   # R&P: number of iterations of one ALNS run
SIGMA1 = 33                # R&P: score for a new global best
SIGMA2 = 9                 # R&P: score for a new (unvisited) accepted solution better than the current one
SIGMA3 = 13                # R&P: score for a new (unvisited) accepted solution worse than the current one
REACTION_FACTOR = 0.1      # R&P: reaction factor r of the weight update
SEGMENT_LENGTH = 100       # R&P: iterations per segment
ETA_NOISE = 0.025          # R&P: noise control eta; maxN = eta * max distance between nodes
XI_REMOVAL = 0.4           # R&P: q drawn uniformly in [Q_MIN, min(Q_MAX_ABS, XI_REMOVAL * n)]
Q_MIN = 4                  # R&P: lower bound of q
Q_MAX_ABS = 100            # R&P: absolute upper bound of q
P_SHAW = 6                 # R&P: determinism parameter p of Shaw removal
P_WORST = 3                # R&P: determinism parameter p_worst of worst removal
SHAW_PHI = 9               # R&P: weight of the distance term of the relatedness measure
SHAW_CHI = 3               # R&P: weight of the time term
SHAW_PSI = 2               # R&P: weight of the load term
SHAW_OMEGA = 5             # R&P: weight of the vehicle-compatibility term (zero here: homogeneous fleet)
# Not from the paper (project choices, documented in the protocol):
FEAS_TOL = 1e-9            # same threshold as the decoder (total violation <= 1e-9) and the validator default
VALIDATOR_TOL = 1e-9
SCHEDULE_CACHE_LIMIT = 400_000
INSERTION_CACHE_LIMIT = 400_000
CHECKPOINTS = (250, 500, 1000)
INF = float('inf')

REMOVAL_OPERATORS = ('random_removal', 'worst_removal', 'shaw_removal')


class BudgetExhausted(RuntimeError):
    pass


def insertion_operators(num_vehicles: int) -> tuple[str, ...]:
    ks = sorted({k for k in (2, 3, 4, num_vehicles) if 2 <= k <= num_vehicles})
    return ('basic_greedy',) + tuple(f'regret_{k}' for k in ks)


def cooling_rate(mode: str, iterations: int) -> float:
    """'paper': R&P's c per iteration. 'scaled': c ** (25000 / iterations), i.e. the same ratio between final and
    start temperature as R&P's 25000-iteration run, compressed into the available iterations."""
    if mode == 'paper':
        return COOLING_RATE_PAPER
    if mode == 'scaled':
        return COOLING_RATE_PAPER ** (PAPER_ITERATIONS / max(1, iterations))
    raise ValueError(mode)


@dataclass
class Evaluation:
    index: int
    distance: float
    bank: tuple
    feasible: bool
    routes_ok: bool
    objective: float
    routes: list
    profiles: list
    key: tuple


@dataclass
class ALNSState:
    weights: dict
    scores: dict = field(default_factory=dict)
    uses: dict = field(default_factory=dict)
    usage_total: dict = field(default_factory=dict)


class ALNS:
    def __init__(self, instance, seed: int, max_evaluations: int, cooling_mode: str = 'scaled'):
        if max_evaluations < 1:
            raise ValueError('max_evaluations must be >= 1')
        self.inst = instance
        self.rng = random.Random(seed)
        self.seed = seed
        self.max_evaluations = int(max_evaluations)
        self.cooling_mode = cooling_mode
        self.m = int(instance.num_veiculos)
        self.start, self.end = int(instance.start_depot_id), int(instance.end_depot_id)
        self.D = instance.distance_matrix.tolist()
        self.T = instance.time_matrix.tolist()
        self.svc = {i: float(n.service_time) for i, n in instance.nodes.items()}
        self.e = {i: float(w[0]) for i, w in instance.janelas_tempo.items()}
        self.l = {i: float(w[1]) for i, w in instance.janelas_tempo.items()}
        self.q = {i: int(v) for i, v in instance.demandas.items()}
        self.cap = int(instance.capacidade)
        self.L = float(instance.tempo_max_atendimento)
        self.Tmax = float(instance.tempo_maximo_rota_segundos)
        self.requests = [(int(r.pickup_id), int(r.delivery_id)) for r in instance.requests]
        self.n = len(self.requests)
        self.pickup_of = {d: p for p, d in self.requests}
        self.pickups = {p for p, _ in self.requests}
        self.req_of_node = {}
        for idx, (p, d) in enumerate(self.requests):
            self.req_of_node[p] = idx
            self.req_of_node[d] = idx
        nodes = list(instance.nodes)
        self.max_dist = max(self.D[a][b] for a in nodes for b in nodes) or 1.0
        self.max_time = max(self.l.values()) or 1.0
        loads = [abs(self.q[p]) for p, _ in self.requests]
        self.max_load_diff = (max(loads) - min(loads)) or 1
        # Penalty per unassigned request: larger than any possible total distance (each arc <= max_dist, at most
        # 2n + 1 arcs per used route), so a solution with fewer unassigned requests is always better (lexicographic).
        self.bank_penalty = (2 * self.n + 2 * self.m + 1) * self.max_dist + 1.0
        self.max_noise = ETA_NOISE * self.max_dist
        self.insertion_ops = insertion_operators(self.m)
        self.evaluations = 0
        self.scheduler_calls = 0
        self.insertion_probes = 0
        self.route_infeasible_candidates = 0
        self._schedule_cache: dict = {}
        self._insertion_cache: dict = {}

    # ---------------------------------------------------------------- route feasibility
    def route_distance(self, route) -> float:
        D = self.D
        return sum(D[a][b] for a, b in zip(route, route[1:]))

    def quick_screen(self, route) -> bool:
        """Necessary conditions only (never rejects a route the scheduler would accept)."""
        svc, T, e, l, q = self.svc, self.T, self.e, self.l, self.q
        t = e[route[0]]
        if t > l[route[0]] + FEAS_TOL:
            return False
        nowait = 0.0
        cum = {route[0]: 0.0}
        load = 0
        for k in range(1, len(route)):
            prev, node = route[k - 1], route[k]
            step = svc[prev] + T[prev][node]
            t = max(t + step, e[node])
            if t > l[node] + FEAS_TOL:
                return False
            nowait += step
            load += q[node]
            if load > self.cap or load < 0:
                return False
            if node in self.pickup_of:
                p = self.pickup_of[node]
                if p not in cum:
                    return False
                if nowait - cum[p] - svc[p] > self.L + FEAS_TOL:
                    return False
            cum[node] = nowait
        # route duration = last start - first start >= no-wait travel + service of all nodes but the last
        return nowait <= self.Tmax + FEAS_TOL

    def schedule(self, route):
        """(feasible, RouteScheduleResult) for a route tuple, cached; uses the project's scheduler."""
        hit = self._schedule_cache.get(route)
        if hit is not None:
            return hit
        result = optimize_route_schedule(self.inst, list(route))
        self.scheduler_calls += 1
        met = result.metrics
        load, cap_ok = 0, True
        for node in route:
            load += self.q[node]
            if load > self.cap or load < 0:
                cap_ok = False
        feasible = cap_ok and (met.time_window_violation + met.ride_time_violation
                               + met.route_duration_violation) <= FEAS_TOL
        if len(self._schedule_cache) >= SCHEDULE_CACHE_LIMIT:
            self._schedule_cache.clear()
        self._schedule_cache[route] = (feasible, result)
        return feasible, result

    def best_insertion(self, req: int, route: tuple):
        """Cheapest feasible insertion of request `req` into `route`: (delta, new_route) or (INF, None)."""
        key = (req, route)
        hit = self._insertion_cache.get(key)
        if hit is not None:
            return hit
        p, d = self.requests[req]
        D = self.D
        cand = []
        n_r = len(route)
        for i in range(1, n_r):
            a, b = route[i - 1], route[i]
            base_p = D[a][p] + D[p][b] - D[a][b]
            # delivery immediately after the pickup
            cand.append((D[a][p] + D[p][d] + D[d][b] - D[a][b], i, i))
            for j in range(i, n_r - 1):
                c, f = route[j], route[j + 1]
                cand.append((base_p + D[c][d] + D[d][f] - D[c][f], i, j + 1))
        cand.sort()
        out = (INF, None)
        for delta, i, j in cand:
            # i: pickup goes before route[i]; j: delivery goes before route[j] of the ORIGINAL route (j >= i)
            new = route[:i] + (p,) + route[i:j] + (d,) + route[j:]
            self.insertion_probes += 1
            if not self.quick_screen(new):
                continue
            ok, _ = self.schedule(new)
            if ok:
                out = (delta, new)
                break
        if len(self._insertion_cache) >= INSERTION_CACHE_LIMIT:
            self._insertion_cache.clear()
        self._insertion_cache[key] = out
        return out

    # ---------------------------------------------------------------- evaluation (counted)
    def evaluate(self, routes, bank) -> Evaluation:
        if self.evaluations >= self.max_evaluations:
            raise BudgetExhausted(f'{self.max_evaluations} evaluations reached')
        self.evaluations += 1
        used = [r for r in routes if len(r) > 2]
        profiles = [list(optimize_route_schedule(self.inst, list(r)).profile) for r in used]
        self.scheduler_calls += len(used)
        v = validate_routes_independently(self.inst, [list(r) for r in used], profiles, tolerance=VALIDATOR_TOL)
        routes_ok = (v.time_window_violation <= VALIDATOR_TOL and v.precedence_violations == 0
                     and v.ride_time_violation <= VALIDATOR_TOL and v.route_duration_violation <= VALIDATOR_TOL
                     and v.capacity_violations == 0 and v.fleet_violations == 0
                     and v.schedule_consistency_violation <= VALIDATOR_TOL and v.duplicate_pickups == 0
                     and v.duplicate_deliveries == 0 and v.cross_route_pairs == 0)
        if v.unserved_requests != len(bank):
            raise RuntimeError('request bank and validator disagree on unserved requests')
        if not routes_ok:
            self.route_infeasible_candidates += 1
        objective = v.total_distance + self.bank_penalty * len(bank) if routes_ok else INF
        key = tuple(sorted(tuple(r) for r in used))
        return Evaluation(index=self.evaluations, distance=float(v.total_distance), bank=tuple(sorted(bank)),
                          feasible=bool(v.is_feasible), routes_ok=routes_ok, objective=objective,
                          routes=[list(r) for r in used], profiles=profiles, key=key)

    # ---------------------------------------------------------------- removal operators
    def _routed(self, routes):
        return sorted(self.req_of_node[node] for r in routes for node in r[1:-1] if node in self.pickups)

    def _remove(self, routes, reqs):
        drop = set()
        for r in reqs:
            drop.update(self.requests[r])
        return [tuple(node for node in route if node not in drop) for route in routes]

    def random_removal(self, routes, qty):
        routed = self._routed(routes)
        chosen = self.rng.sample(routed, min(qty, len(routed)))
        return self._remove(routes, chosen), chosen

    def worst_removal(self, routes, qty):
        routes = list(routes)
        removed = []
        for _ in range(qty):
            costs = []
            for ridx, route in enumerate(routes):
                base = self.route_distance(route)
                for node in route[1:-1]:
                    if node not in self.pickups:
                        continue
                    req = self.req_of_node[node]
                    p, d = self.requests[req]
                    without = tuple(x for x in route if x != p and x != d)
                    costs.append((-(base - self.route_distance(without)), req, ridx))
            if not costs:
                break
            costs.sort()  # decreasing saving, ties by request index (deterministic)
            y = self.rng.random()
            _, req, ridx = costs[int((y ** P_WORST) * len(costs))]
            p, d = self.requests[req]
            routes[ridx] = tuple(x for x in routes[ridx] if x != p and x != d)
            removed.append(req)
        return routes, removed

    def _service_times(self, routes):
        times = {}
        for route in routes:
            if len(route) <= 2:
                continue
            _, res = self.schedule(route)
            for node, t in zip(route, res.profile):
                times[node] = t
        return times

    def relatedness(self, a, b, times):
        pa, da = self.requests[a]
        pb, db = self.requests[b]
        dist = (self.D[pa][pb] + self.D[da][db]) / self.max_dist
        tim = (abs(times[pa] - times[pb]) + abs(times[da] - times[db])) / self.max_time
        load = abs(abs(self.q[pa]) - abs(self.q[pb])) / self.max_load_diff
        vehicle = 0.0  # homogeneous fleet: every vehicle can serve every request
        return SHAW_PHI * dist + SHAW_CHI * tim + SHAW_PSI * load + SHAW_OMEGA * vehicle

    def shaw_removal(self, routes, qty):
        routed = self._routed(routes)
        if not routed:
            return list(routes), []
        times = self._service_times(routes)
        first = self.rng.choice(routed)
        removed = [first]
        remaining = [r for r in routed if r != first]
        while len(removed) < qty and remaining:
            ref = self.rng.choice(removed)
            remaining.sort(key=lambda r: (self.relatedness(ref, r, times), r))
            y = self.rng.random()
            removed.append(remaining.pop(int((y ** P_SHAW) * len(remaining))))
        return self._remove(routes, removed), removed

    # ---------------------------------------------------------------- insertion operators
    def insert(self, routes, bank, operator: str, noise: bool):
        routes = list(routes)
        bank = sorted(bank)
        k = 0 if operator == 'basic_greedy' else int(operator.split('_')[1])
        entries = {}  # (req, ridx) -> (true_delta, noisy_cost, new_route); refreshed when route ridx changes
        while bank:
            best = None
            for req in bank:
                costs = []
                for ridx in range(len(routes)):
                    ent = entries.get((req, ridx))
                    if ent is None:
                        delta, new = self.best_insertion(req, routes[ridx])
                        cost = delta
                        if noise and new is not None:
                            cost = max(0.0, delta + self.rng.uniform(-self.max_noise, self.max_noise))
                        ent = (delta, cost, new)
                        entries[(req, ridx)] = ent
                    if ent[2] is not None:
                        costs.append((ent[1], ridx))
                if not costs:
                    continue
                costs.sort()
                if k == 0:
                    key = (costs[0][0], req)
                else:
                    feasible_routes = min(len(costs), k)
                    regret = sum(c - costs[0][0] for c, _ in costs[1:k])
                    # requests with fewer than k feasible routes first (fewest first), then largest regret,
                    # ties by lowest best cost, then request index
                    key = (feasible_routes if feasible_routes < k else k, -regret, costs[0][0], req)
                if best is None or key < best[0]:
                    best = (key, req, costs[0][1])
            if best is None:
                break
            _, req, ridx = best
            routes[ridx] = entries[(req, ridx)][2]
            bank.remove(req)
            for other in bank:
                entries.pop((other, ridx), None)
        return routes, bank

    # ---------------------------------------------------------------- adaptive layer
    def _roulette(self, weights: dict) -> str:
        names = list(weights)
        total = sum(weights[nm] for nm in names)
        x = self.rng.random() * total
        acc = 0.0
        for nm in names:
            acc += weights[nm]
            if x < acc:
                return nm
        return names[-1]

    def run(self):
        t_wall, t_cpu = time.perf_counter(), time.process_time()
        groups = {'removal': REMOVAL_OPERATORS, 'insertion': self.insertion_ops, 'noise': ('noise', 'no_noise')}
        weights = {g: {op: 1.0 for op in ops} for g, ops in groups.items()}
        scores = {g: {op: 0.0 for op in ops} for g, ops in groups.items()}
        uses = {g: {op: 0 for op in ops} for g, ops in groups.items()}
        usage_total = {g: {op: 0 for op in ops} for g, ops in groups.items()}
        weight_history = []
        empty = tuple([(self.start, self.end)] * self.m)
        routes, bank = self.insert(list(empty), list(range(self.n)), 'basic_greedy', noise=False)
        current = self.evaluate(routes, bank)
        cur_routes = [tuple(r) for r in routes]
        best = current
        best_feasible = current if current.feasible else None
        initial = current

        def trace_row(ev):
            return [ev.index, best.objective if math.isfinite(best.objective) else None,
                    best_feasible.distance if best_feasible else None]

        trace = [trace_row(current)]
        visited = {current.key}
        iterations = self.max_evaluations - 1
        c = cooling_rate(self.cooling_mode, iterations)
        initial_distance = current.distance
        temperature = W_START * initial_distance / math.log(2) if initial_distance > 0 else 1.0
        t_start = temperature
        accepted = improved_current = 0
        status = 'evaluation_budget_reached'
        it = 0
        q_hi = max(Q_MIN, min(Q_MAX_ABS, int(XI_REMOVAL * self.n)))
        try:
            while self.evaluations < self.max_evaluations:
                it += 1
                rem = self._roulette(weights['removal'])
                ins = self._roulette(weights['insertion'])
                nz = self._roulette(weights['noise'])
                qty = self.rng.randint(min(Q_MIN, self.n), min(q_hi, self.n))
                partial, removed = getattr(self, rem)(cur_routes, qty)
                new_routes, new_bank = self.insert(partial, sorted(set(current.bank) | set(removed)), ins,
                                                   noise=(nz == 'noise'))
                cand = self.evaluate(new_routes, new_bank)
                is_new = cand.key not in visited
                visited.add(cand.key)
                if cand.objective < current.objective:
                    accept = True
                elif cand.objective == INF:
                    accept = False
                else:
                    accept = self.rng.random() < math.exp(-(cand.objective - current.objective) / temperature)
                score = 0.0
                if cand.objective < best.objective:
                    score = SIGMA1
                elif is_new and accept and cand.objective < current.objective:
                    score = SIGMA2
                elif is_new and accept:
                    score = SIGMA3
                for g, op in (('removal', rem), ('insertion', ins), ('noise', nz)):
                    scores[g][op] += score
                    uses[g][op] += 1
                    usage_total[g][op] += 1
                changed = False
                if cand.objective < best.objective:
                    best = cand
                    changed = True
                if cand.feasible and (best_feasible is None or cand.distance < best_feasible.distance):
                    best_feasible = cand
                    changed = True
                if changed:
                    trace.append(trace_row(cand))
                if accept:
                    accepted += 1
                    if cand.objective < current.objective:
                        improved_current += 1
                    current = cand
                    cur_routes = [tuple(r) for r in new_routes]
                temperature *= c
                if it % SEGMENT_LENGTH == 0:
                    for g in groups:
                        for op in groups[g]:
                            if uses[g][op] > 0:
                                weights[g][op] = (weights[g][op] * (1 - REACTION_FACTOR)
                                                  + REACTION_FACTOR * scores[g][op] / uses[g][op])
                            scores[g][op] = 0.0
                            uses[g][op] = 0
                    weight_history.append({'iteration': it, 'weights': json.loads(json.dumps(weights))})
        except BudgetExhausted:
            status = 'evaluation_budget_reached'
        return {
            'status': status,
            'evaluations_used': self.evaluations,
            'iterations': it,
            'initial': {'distance': initial.distance, 'unassigned_requests': len(initial.bank),
                        'feasible': initial.feasible},
            'best': best,
            'best_feasible': best_feasible,
            'trace': trace,
            'unique_solutions': len(visited),
            'accepted': accepted,
            'accepted_improving': improved_current,
            'start_temperature': t_start,
            'final_temperature': temperature,
            'cooling_rate': c,
            'final_weights': weights,
            'weight_history': weight_history,
            'operator_usage': usage_total,
            'scheduler_calls': self.scheduler_calls,
            'insertion_probes': self.insertion_probes,
            'route_infeasible_candidates': self.route_infeasible_candidates,
            'wall_seconds': time.perf_counter() - t_wall,
            'cpu_seconds': time.process_time() - t_cpu,
        }


# ------------------------------------------------------------------------------------------------------------ runner
def _digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def _save_new(path, data):
    with Path(path).open('x', encoding='utf-8') as f:
        json.dump(data, f, indent=1, ensure_ascii=False, allow_nan=False)
        f.write('\n')


def _solution_dict(ev):
    if ev is None:
        return None
    return {'evaluation_index': ev.index, 'distance': ev.distance, 'feasible': ev.feasible,
            'routes_feasible': ev.routes_ok, 'unassigned_requests': list(ev.bank),
            'routes': ev.routes, 'time_profiles': ev.profiles}


def _checkpoints(trace, max_evaluations):
    out = {}
    for b in CHECKPOINTS:
        if b > max_evaluations:
            continue
        vals = [row[2] for row in trace if row[2] is not None and row[0] <= b]
        out[str(b)] = min(vals) if vals else None
    return out


def execute(instance_path, output_dir, *, seed, max_evaluations, pin_cpu=None, cooling_mode='scaled'):
    instance_path = Path(instance_path).resolve()
    sources = [instance_path, Path(__file__), ROOT / 'src/route_schedule_optimizer.py',
               ROOT / 'src/independent_route_validator.py', ROOT / 'src/instance_readers/cordeau_reader.py',
               ROOT / 'src/problem_instance.py']
    if pin_cpu is not None:
        sources.append(ROOT / 'experiments/ieee_access_readiness_review/kpd_tempo_item11_20261208.py')
    hashes = {(str(p.relative_to(ROOT)).replace('\\', '/') if p.is_relative_to(ROOT) else p.name): _digest(p)
              for p in sources}
    config = {'method': 'alns_ropke_pisinger_inspired', 'seed': seed, 'max_evaluations': max_evaluations,
              'objective': 'total distance; unassigned requests penalised (request bank)',
              'cooling_mode': cooling_mode, 'pinned_logical_cpu': pin_cpu,
              'parameters': {'W_START': W_START, 'COOLING_RATE_PAPER': COOLING_RATE_PAPER,
                             'PAPER_ITERATIONS': PAPER_ITERATIONS, 'SIGMA1': SIGMA1, 'SIGMA2': SIGMA2,
                             'SIGMA3': SIGMA3, 'REACTION_FACTOR': REACTION_FACTOR, 'SEGMENT_LENGTH': SEGMENT_LENGTH,
                             'ETA_NOISE': ETA_NOISE, 'XI_REMOVAL': XI_REMOVAL, 'Q_MIN': Q_MIN, 'Q_MAX_ABS': Q_MAX_ABS,
                             'P_SHAW': P_SHAW, 'P_WORST': P_WORST, 'SHAW_PHI': SHAW_PHI, 'SHAW_CHI': SHAW_CHI,
                             'SHAW_PSI': SHAW_PSI, 'SHAW_OMEGA': SHAW_OMEGA, 'FEAS_TOL': FEAS_TOL,
                             'VALIDATOR_TOL': VALIDATOR_TOL},
              'evaluation_definition': 'one complete solution scheduled by optimize_route_schedule and checked by '
                                       'validate_routes_independently; initial construction = evaluation 1'}
    fingerprint = hashlib.sha256(json.dumps({'config': config, 'hashes': hashes}, sort_keys=True).encode()).hexdigest()
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=False)
    _save_new(output_dir / 'started.json', {'config': config, 'input_sha256': hashes, 'fingerprint': fingerprint,
                                             'python': platform.python_version(), 'status': 'started'})
    try:
        if pin_cpu is not None:
            from experiments.ieee_access_readiness_review.kpd_tempo_item11_20261208 import pin_to_logical_cpu
            pin_to_logical_cpu(pin_cpu)
        instance = read_cordeau_instance(instance_path)
        solver = ALNS(instance, seed=seed, max_evaluations=max_evaluations, cooling_mode=cooling_mode)
        out = solver.run()
        bf = out['best_feasible']
        result = {
            'config': config, 'fingerprint': fingerprint, 'status': out['status'],
            'instance': instance.name, 'num_vehicles': solver.m, 'num_requests': solver.n,
            'evaluations_used': out['evaluations_used'], 'iterations': out['iterations'],
            'best_feasible_distance': bf.distance if bf else None,
            'best_is_feasible': out['best'].feasible,
            'best_found_at_evaluation': out['best'].index, 'initial_solution': out['initial'],
            'best': _solution_dict(out['best']), 'best_feasible': _solution_dict(bf),
            'best_feasible_distance_at_checkpoint': _checkpoints(out['trace'], max_evaluations),
            'improvement_trace': {'definition': ['evaluation_index', 'search_objective', 'best_feasible_distance'],
                                  'rows': out['trace']},
            'unique_solutions_evaluated': out['unique_solutions'], 'accepted_moves': out['accepted'],
            'accepted_improving_moves': out['accepted_improving'],
            'start_temperature': out['start_temperature'], 'final_temperature': out['final_temperature'],
            'cooling_rate_per_iteration': out['cooling_rate'], 'bank_penalty': solver.bank_penalty,
            'max_noise': solver.max_noise,
            'operator_usage': out['operator_usage'], 'final_weights': out['final_weights'],
            'weight_history': out['weight_history'],
            'scheduler_calls_internal': out['scheduler_calls'], 'insertion_probes_internal': out['insertion_probes'],
            'route_infeasible_candidates': out['route_infeasible_candidates'],
            'wall_seconds': out['wall_seconds'], 'cpu_seconds': out['cpu_seconds'],
            'timing_scope': 'ALNS search only (construction + iterations); excludes reading the instance.',
        }
        _save_new(output_dir / 'result.json', result)
        return result
    except Exception as exc:
        _save_new(output_dir / 'failed.json', {'type': type(exc).__name__, 'message': str(exc)})
        raise


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    p.add_argument('--instance', required=True)
    p.add_argument('--seed', type=int, required=True)
    p.add_argument('--max-evaluations', type=int, required=True)
    p.add_argument('--output-dir', required=True)
    p.add_argument('--pin-cpu', type=int, default=None, help='logical CPU index to pin this process to (Windows)')
    p.add_argument('--cooling-mode', choices=('scaled', 'paper'), default='scaled')
    a = p.parse_args(argv)
    r = execute(a.instance, a.output_dir, seed=a.seed, max_evaluations=a.max_evaluations, pin_cpu=a.pin_cpu,
                cooling_mode=a.cooling_mode)
    print(json.dumps({'status': r['status'], 'evaluations': r['evaluations_used'],
                      'best_feasible_distance': r['best_feasible_distance'], 'best_is_feasible': r['best_is_feasible'],
                      'cpu': round(r['cpu_seconds'], 1), 'wall': round(r['wall_seconds'], 1)}))


if __name__ == '__main__':
    main()
