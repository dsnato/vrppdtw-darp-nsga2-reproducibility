# Final large Cordeau benchmark summary - 10 seeds
Generated after completion of 270/270 executions. All selected best solutions are feasible and have zero mean violation in every completed method/instance block.
## Protocol
- Instances: `a5-40`, `b5-50`, `a6-48`, `b6-48`, `a7-56`, `b7-56`, `a8-64`, `b8-64`, `a8-96`.
- Methods: `constraint_only`, `constraint_ppdd_search`, `constraint_kpd3_search`.
- Seeds: 1-10.
- Population: 10.
- Generations: 10.
- Local search attempts: 3.
- PPDD attempts: 8.
- Max archive size: 100.
## Summary table
| Instance | Method | n | Feasible | Mean dist. | Median | Best | Worst | Mean viol. | Mean runtime (s) | Runtime ratio vs pure | |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| a5-40 | Pure | 10 | 10 | 720.480 | 723.050 | 698.100 | 742.700 | 0.000 | 15.08 | 1.00x |
| a5-40 | PPDD | 10 | 10 | 709.570 | 707.600 | 694.900 | 727.300 | 0.000 | 41.85 | 2.77x |
| a5-40 | kPD3 | 10 | 10 | 713.200 | 712.300 | 696.500 | 731.500 | 0.000 | 43.89 | 2.91x |
| b5-50 | Pure | 10 | 10 | 959.990 | 962.750 | 931.000 | 980.700 | 0.000 | 28.76 | 1.00x |
| b5-50 | PPDD | 10 | 10 | 971.060 | 971.750 | 950.100 | 1000.800 | 0.000 | 103.44 | 3.60x |
| b5-50 | kPD3 | 10 | 10 | 974.500 | 970.350 | 953.500 | 1013.000 | 0.000 | 86.47 | 3.01x |
| a6-48 | Pure | 10 | 10 | 841.180 | 840.850 | 814.600 | 877.000 | 0.000 | 22.12 | 1.00x |
| a6-48 | PPDD | 10 | 10 | 841.390 | 837.350 | 827.200 | 855.100 | 0.000 | 81.92 | 3.70x |
| a6-48 | kPD3 | 10 | 10 | 840.030 | 846.950 | 804.600 | 862.300 | 0.000 | 73.22 | 3.31x |
| b6-48 | Pure | 10 | 10 | 924.060 | 923.750 | 902.100 | 937.100 | 0.000 | 20.62 | 1.00x |
| b6-48 | PPDD | 10 | 10 | 919.690 | 923.300 | 893.600 | 935.800 | 0.000 | 58.34 | 2.83x |
| b6-48 | kPD3 | 10 | 10 | 913.950 | 911.800 | 898.900 | 934.400 | 0.000 | 84.54 | 4.10x |
| a7-56 | Pure | 10 | 10 | 1079.230 | 1081.200 | 1054.600 | 1105.400 | 0.000 | 32.77 | 1.00x |
| a7-56 | PPDD | 10 | 10 | 1073.010 | 1078.550 | 1049.400 | 1096.300 | 0.000 | 159.21 | 4.86x |
| a7-56 | kPD3 | 10 | 10 | 1078.020 | 1075.950 | 1057.600 | 1116.800 | 0.000 | 138.56 | 4.23x |
| b7-56 | Pure | 10 | 10 | 1086.990 | 1095.400 | 1053.900 | 1104.800 | 0.000 | 59.51 | 1.00x |
| b7-56 | PPDD | 10 | 10 | 1086.090 | 1090.750 | 1055.300 | 1111.800 | 0.000 | 266.72 | 4.48x |
| b7-56 | kPD3 | 10 | 10 | 1085.690 | 1089.250 | 1051.800 | 1109.600 | 0.000 | 278.32 | 4.68x |
| a8-64 | Pure | 10 | 10 | 1105.010 | 1102.700 | 1085.800 | 1127.100 | 0.000 | 42.69 | 1.00x |
| a8-64 | PPDD | 10 | 10 | 1095.960 | 1100.450 | 1062.300 | 1115.100 | 0.000 | 271.94 | 6.37x |
| a8-64 | kPD3 | 10 | 10 | 1083.330 | 1087.200 | 1008.000 | 1130.700 | 0.000 | 314.72 | 7.37x |
| b8-64 | Pure | 10 | 10 | 1132.120 | 1128.050 | 1115.100 | 1153.500 | 0.000 | 43.14 | 1.00x |
| b8-64 | PPDD | 10 | 10 | 1126.290 | 1127.900 | 1087.000 | 1147.300 | 0.000 | 176.24 | 4.09x |
| b8-64 | kPD3 | 10 | 10 | 1133.320 | 1139.150 | 1100.200 | 1159.100 | 0.000 | 259.86 | 6.02x |
| a8-96 | Pure | 10 | 10 | 1783.380 | 1778.700 | 1757.900 | 1818.900 | 0.000 | 145.44 | 1.00x |
| a8-96 | PPDD | 10 | 10 | 1758.190 | 1756.800 | 1723.500 | 1801.300 | 0.000 | 1666.25 | 11.46x |
| a8-96 | kPD3 | 10 | 10 | 1799.420 | 1796.650 | 1739.000 | 1862.900 | 0.000 | 4256.41 | 29.27x |

## Winners by instance
| Instance | Best mean distance | Best single distance | Fastest mean runtime | Main reading |
|---|---|---|---|---|
| a5-40 | PPDD (709.570) | PPDD (694.900) | Pure (15.08s) | PPDD improves quality, with added computational cost. |
| b5-50 | Pure (959.990) | Pure (931.000) | Pure (28.76s) | Pure method remains best on mean distance. |
| a6-48 | kPD3 (840.030) | kPD3 (804.600) | Pure (22.12s) | kPD3 improves quality, with added computational cost. |
| b6-48 | kPD3 (913.950) | PPDD (893.600) | Pure (20.62s) | kPD3 improves quality, with added computational cost. |
| a7-56 | PPDD (1073.010) | PPDD (1049.400) | Pure (32.77s) | PPDD improves quality, with added computational cost. |
| b7-56 | kPD3 (1085.690) | kPD3 (1051.800) | Pure (59.51s) | kPD3 improves quality, with added computational cost. |
| a8-64 | kPD3 (1083.330) | kPD3 (1008.000) | Pure (42.69s) | kPD3 improves quality, with added computational cost. |
| b8-64 | PPDD (1126.290) | PPDD (1087.000) | Pure (43.14s) | PPDD improves quality, with added computational cost. |
| a8-96 | PPDD (1758.190) | PPDD (1723.500) | Pure (145.44s) | PPDD improves quality, with added computational cost. |

## a8-96 focused interpretation
For `a8-96`, PPDD produced the best mean distance (1758.190) and best single distance (1723.500), but required 11.46x the mean runtime of the pure method. kPD3 was worse than the pure method on mean distance (1799.420 vs. 1783.380) and required 29.27x the mean runtime. This supports presenting PPDD as the robust intensification operator for the largest tested instance, while treating kPD3 as unstable at this scale.
