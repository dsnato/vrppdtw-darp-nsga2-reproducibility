# Final extension Cordeau benchmark summary - 10 seeds

Generated after completion of 90/90 executions in the extension benchmark. All selected best solutions are feasible and have zero mean violation in every completed method/instance block.

## Protocol

- Instances: `b5-40`, `a5-50`, `b8-96`.
- Methods: `constraint_only`, `constraint_ppdd_search`, `constraint_kpd3_search`.
- Seeds: 1-10.
- Population: 10.
- Generations: 10.
- Local search attempts: 3.
- PPDD attempts: 8.
- Max archive size: 100.
- Resume mode: enabled.

## Summary table

| Instance | Method | n | Feasible | Mean dist. | Median | Best | Worst | Mean viol. | Mean runtime (s) | Runtime ratio vs pure |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| b5-40 | Pure | 10 | 10 | 785.380 | 789.850 | 766.900 | 803.400 | 0.000 | 15.02 | 1.00x |
| b5-40 | PPDD | 10 | 10 | 780.850 | 786.300 | 750.300 | 803.300 | 0.000 | 31.51 | 2.10x |
| b5-40 | kPD3 | 10 | 10 | 783.460 | 784.250 | 742.000 | 805.700 | 0.000 | 50.49 | 3.36x |
| a5-50 | Pure | 10 | 10 | 902.660 | 904.900 | 875.100 | 926.900 | 0.000 | 30.84 | 1.00x |
| a5-50 | PPDD | 10 | 10 | 900.200 | 903.550 | 871.100 | 921.300 | 0.000 | 114.15 | 3.70x |
| a5-50 | kPD3 | 10 | 10 | 916.220 | 916.800 | 897.400 | 938.700 | 0.000 | 107.12 | 3.47x |
| b8-96 | Pure | 10 | 10 | 1719.390 | 1714.600 | 1666.400 | 1781.400 | 0.000 | 204.00 | 1.00x |
| b8-96 | PPDD | 10 | 10 | 1709.900 | 1715.350 | 1683.000 | 1728.400 | 0.000 | 2541.98 | 12.46x |
| b8-96 | kPD3 | 10 | 10 | 1706.990 | 1716.850 | 1662.000 | 1726.600 | 0.000 | 2736.72 | 13.42x |

## Winners by instance

| Instance | Best mean distance | Best single distance | Fastest mean runtime | Main reading |
|---|---|---|---|---|
| b5-40 | PPDD (780.850) | kPD3 (742.000) | Pure (15.02s) | PPDD improves mean quality; kPD3 found the best isolated solution but with higher cost. |
| a5-50 | PPDD (900.200) | PPDD (871.100) | Pure (30.84s) | PPDD is the best quality option; kPD3 degraded mean distance in this instance. |
| b8-96 | kPD3 (1706.990) | kPD3 (1662.000) | Pure (204.00s) | kPD3 improves quality on the largest extension, but with a high computational cost. |

## b8-96 focused interpretation

For `b8-96`, the intensification operators improved mean distance relative to the pure method. `constraint_only` obtained mean distance `1719.390` and best distance `1666.400` with mean runtime `204.00s`; `PPDD` obtained mean distance `1709.900` and best distance `1683.000` with mean runtime `2541.98s`; `kPD3` obtained mean distance `1706.990` and best distance `1662.000` with mean runtime `2736.72s`.

This complements the previous `a8-96` result. In `a8-96`, PPDD was the robust quality winner and kPD3 was unstable/costly. In `b8-96`, kPD3 became the quality winner, but its cost remained very high. The safer article-level interpretation is that PPDD/kPD3 are useful intensification operators for large instances, but their benefit is instance-dependent and must be reported together with runtime.

## Operational status

- `run_stderr.log` remained empty.
- The runner completed naturally and wrote `ablation_results.json`, `ablation_runs.csv`, and `ABLATION_REPORT.md`.
- This file is a focused final summary intended for article/report consolidation.
