# Extension benchmark protocol - Cordeau large suite complements

Start date: 2026-07-12

## Purpose

Complement the previous 9-instance large benchmark suite with three additional official Cordeau DARP instances:

- `b5-40`
- `a5-50`
- `b8-96`

These instances were selected to complete natural paired extensions around the already executed set:

- `b5-40` complements the `a5-40`/`b5-50` region.
- `a5-50` complements the `b5-50` region.
- `b8-96` complements the already executed `a8-96` largest-instance case.

## Important seed clarification

The previous large suite used 10 random seeds per method. Because three methods were evaluated, each instance produced 30 executions in total.

This extension therefore preserves the same comparable protocol:

- 10 seeds per method;
- 3 methods;
- 30 executions per instance;
- 90 executions in this extension battery.

If a future 30-seed-per-method study is desired, all compared instances should be rerun under that expanded protocol.

## Methods

- `constraint_only`
- `constraint_ppdd_search`
- `constraint_kpd3_search`

## Parameters

- Seeds: 1-10
- Population size: 10
- Generations: 10
- Local search attempts: 3
- PPDD attempts: 8
- Max archive size: 100
- Runner: `experiments/article_vrppdtw/run_ablation_study.py`
- Resume mode: enabled

## Output

Results are stored in:

`experiments/article_vrppdtw/large_benchmark_suite_extensions_10seeds/`

