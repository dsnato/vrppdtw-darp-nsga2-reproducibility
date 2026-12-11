# V9 UFRPE Visual Study

Instance: `instances\v9_ufrpe.txt`

## Modeling rule

The UFRPE v9 instance uses `v9_ufrpe_matrix.json`: distance in kilometers and travel time in minutes. Cordeau benchmark instances remain Euclidean and are not mixed with this campus matrix.

## Best observed run

- Method: `baseline_nsga2`
- Budget: `small` (`pop_size=20`, `generations=30`)
- Seed: `1`
- Distance: `17.3000` km
- Total time: `811.6800` min
- Waiting time: `667.5800` min
- Violations: `0.000000`
- Feasible: `True`

## Constructive reference solution

- Distance: `19.9041` km
- Total duration: `793.1000` min
- Constraint violation: `0.000000`
- Feasible: `True`

## Summary by method and budget

### baseline_nsga2 / medium

- Runs: `10`
- Feasible rate: `100.00%`
- Mean distance: `17.3000` km
- Mean runtime: `25.5164` s

### baseline_nsga2 / small

- Runs: `10`
- Feasible rate: `100.00%`
- Mean distance: `17.4100` km
- Mean runtime: `8.5393` s

### constraint_lite_search / medium

- Runs: `10`
- Feasible rate: `100.00%`
- Mean distance: `17.3000` km
- Mean runtime: `86.2948` s

### constraint_lite_search / small

- Runs: `10`
- Feasible rate: `100.00%`
- Mean distance: `17.3400` km
- Mean runtime: `11.8428` s

### constraint_only / medium

- Runs: `10`
- Feasible rate: `100.00%`
- Mean distance: `17.3000` km
- Mean runtime: `21.5133` s

### constraint_only / small

- Runs: `10`
- Feasible rate: `100.00%`
- Mean distance: `17.3100` km
- Mean runtime: `5.8489` s

### surrogate_r250 / medium

- Runs: `10`
- Feasible rate: `100.00%`
- Mean distance: `17.3300` km
- Mean runtime: `335.6165` s

### surrogate_r250 / small

- Runs: `10`
- Feasible rate: `100.00%`
- Mean distance: `17.3300` km
- Mean runtime: `37.2940` s

## Figures

- `figures/01_best_route_map.svg`
- `figures/02_distance_boxplot.svg`
- `figures/03_feasibility_rate.svg`
- `figures/04_runtime_boxplot.svg`
- `figures/05_convergence_distance.svg`
- `figures/06_convergence_violations.svg`
- `figures/07_pareto_distance_violations.svg`
- `figures/08_pareto_distance_waiting_feasible.svg`
- `figures/09_heatmaps/*.svg`
- `figures/10_tradeoff_distance_runtime.svg` (spatial route/point map kept under the legacy file name)
- `figures/11_edge_frequency.svg`
- `figures/12_best_route_gantt.svg`
