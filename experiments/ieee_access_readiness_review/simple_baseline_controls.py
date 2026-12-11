"""Experimental building blocks for simple controls; not a campaign runner."""


def random_search(solver, *, target_evaluations, max_attempts):
    """Sample repaired random chromosomes, with a finite attempt limit.

    The supplied solver owns the decoder, cache and evaluation counter. A draw can
    hit the cache and therefore not consume a full evaluation. The distribution
    after precedence repair is not claimed to be uniform. No selection/evolution
    or local search is performed. This function does not save or validate routes.
    """
    if target_evaluations <= 0 or max_attempts <= 0:
        raise ValueError('Limits must be positive')
    if solver.avaliacoes != 0 or solver.evaluated_candidates:
        raise ValueError('Expected a fresh solver')
    if solver.max_evaluations != target_evaluations:
        raise ValueError('Solver evaluation limit must match target')
    attempts = 0
    cache_hits = 0
    while solver.avaliacoes < target_evaluations and attempts < max_attempts:
        chromosome = solver.novo_cromossomo()
        before = solver.avaliacoes
        solver.avaliar_solucao(chromosome)
        if solver.avaliacoes == before:
            cache_hits += 1
        elif solver.avaliacoes != before + 1:
            raise RuntimeError('Unexpected evaluation-counter change')
        attempts += 1
    return {'status': 'evaluation_budget_reached' if solver.avaliacoes == target_evaluations else 'attempt_limit_reached',
            'attempts': attempts, 'cache_hits': cache_hits, 'evaluations': solver.avaliacoes,
            'recorded_candidates': len(solver.evaluated_candidates),
            'sampling': 'shuffle all customer nodes then repair precedence; not asserted uniform'}


def initial_population_only(solver):
    """Evaluate only the solver's existing mixed initial population, without evolution."""
    if solver.avaliacoes != 0 or solver.evaluated_candidates:
        raise ValueError('Expected a fresh solver')
    population = solver.inicializar_populacao()
    return population, {'individuals': len(population), 'evaluations': solver.avaliacoes,
                        'recorded_candidates': len(solver.evaluated_candidates),
                        'limitations': ['Not an equal-evaluation-budget comparator unless separately designed.',
                                        'Initialization can reuse cached chromosomes.']}
