# V9 UFRPE Visual Study

Instance: `instances\v9_ufrpe.txt`

## Modeling rule

The UFRPE v9 instance uses `v9_ufrpe_matrix.json`: distance in kilometers and travel time in minutes. Cordeau benchmark instances remain Euclidean and are not mixed with this campus matrix.

## Best observed run

- Method: `constraint_ppdd_search`
- Budget: `small` (`pop_size=20`, `generations=30`)
- Seed: `6`
- Distance: `16.0000` km
- Total time: `811.6800` min
- Waiting time: `671.1300` min
- Violations: `0.000000`
- Feasible: `True`

## Constructive reference solution

- Distance: `19.9041` km
- Total duration: `793.1000` min
- Constraint violation: `0.000000`
- Feasible: `True`

## Summary by method and budget

### constraint_kpd3_search / small

- Runs: `30`
- Feasible rate: `100.00%`
- Mean distance: `16.7933` km
- Mean runtime: `9.2522` s

### constraint_lite_search / small

- Runs: `30`
- Feasible rate: `100.00%`
- Mean distance: `17.4300` km
- Mean runtime: `8.7852` s

### constraint_only / small

- Runs: `30`
- Feasible rate: `100.00%`
- Mean distance: `17.4433` km
- Mean runtime: `6.0127` s

### constraint_ppdd_search / small

- Runs: `30`
- Feasible rate: `100.00%`
- Mean distance: `16.9900` km
- Mean runtime: `9.1262` s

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
