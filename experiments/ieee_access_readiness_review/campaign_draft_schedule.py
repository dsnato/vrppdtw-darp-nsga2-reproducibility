"""Reproducible scheduling proposal only: creates no runs or protocols."""
import random
import re
from pathlib import Path

METHODS = ('factorial_2d_pareto', 'factorial_2d_constraint', 'factorial_5d_pareto',
           'factorial_5d_constraint', 'random')
INSTANCES = ('a2-16', 'a3-24', 'a4-32', 'b2-16', 'b3-24', 'b4-32')
NAME = re.compile(r'^[a-zA-Z0-9_-]+$')


def draft_schedule(root, destination, *, instances, seeds, methods, order_seed, budget):
    root = Path(root).resolve(strict=True)
    destination = Path(destination).resolve()
    if not destination.is_relative_to(root) or destination == root:
        raise ValueError('Destination must be inside workspace and not the workspace root')
    instances, seeds, methods = list(instances), list(seeds), list(methods)
    for seq in (instances, seeds, methods):
        if not seq or len(seq) != len(set(seq)):
            raise ValueError('Lists must be nonempty and unique')
    if any(not isinstance(x, str) or not NAME.fullmatch(x) for x in instances + methods):
        raise ValueError('Unsafe identifier')
    if any(type(x) is not int or x < 0 for x in seeds):
        raise ValueError('Seeds must be nonnegative integers')
    if type(order_seed) is not int or type(budget) is not int or budget <= 0:
        raise ValueError('Invalid order seed or budget')
    rng = random.Random(order_seed)
    blocks = [(instance, seed) for instance in instances for seed in seeds]
    rng.shuffle(blocks)
    runs = []
    for instance, seed in blocks:
        order = methods.copy()
        rng.shuffle(order)
        for method in order:
            output = (destination / instance / str(seed) / method).resolve()
            if not output.is_relative_to(destination):
                raise ValueError('Output escapes destination')
            runs.append({'position': len(runs) + 1, 'instance': instance, 'seed': seed,
                         'method': method, 'max_evaluations': budget,
                         'output_dir': str(output), 'output_exists': output.exists()})
    return {'status': 'draft_not_runnable', 'order_seed': order_seed,
            'proposed_destination': str(destination), 'runs': runs,
            'existing_output_directories': sum(r['output_exists'] for r in runs),
            'limitations': ['Not a frozen protocol, execution command or evidence of seed independence.',
                'Randomized order is a proposal and does not guarantee balance or equal load.',
                'Does not check parents for all conflicts, lock paths, or execute any process.',
                'Budgets, timeout policy, bounds, code/environment and statistical plan remain subject to review.']}
