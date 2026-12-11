# Checkpoint parcial - bateria grande Cordeau ate b8-64

Data/hora local: 2026-07-11 17:57

## Escopo consolidado

Este checkpoint consolida as 8 primeiras instancias da bateria grande confirmatoria:

- `a5-40`
- `b5-50`
- `a6-48`
- `b6-48`
- `a7-56`
- `b7-56`
- `a8-64`
- `b8-64`

Protocolo:

- 10 sementes por metodo;
- populacao 10;
- 10 geracoes;
- metodos: `constraint_only`, `constraint_ppdd_search`, `constraint_kpd3_search`;
- resultados por semente em `experiments/article_vrppdtw/large_benchmark_suite_10seeds/`;
- todos os resultados consolidados ate este checkpoint apresentaram 100% de viabilidade e violacao media igual a zero.

## Resumo por instancia

| Instancia | Metodo | n | Viaveis | Media | Mediana | Melhor | Pior | Viol. media | Tempo medio |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| a5-40 | constraint_only | 10 | 10 | 720.480 | 723.050 | 698.100 | 742.700 | 0.000 | 15.08s |
| a5-40 | constraint_ppdd_search | 10 | 10 | 709.570 | 707.600 | 694.900 | 727.300 | 0.000 | 41.85s |
| a5-40 | constraint_kpd3_search | 10 | 10 | 713.200 | 712.300 | 696.500 | 731.500 | 0.000 | 43.89s |
| b5-50 | constraint_only | 10 | 10 | 959.990 | 962.750 | 931.000 | 980.700 | 0.000 | 28.76s |
| b5-50 | constraint_ppdd_search | 10 | 10 | 971.060 | 971.750 | 950.100 | 1000.800 | 0.000 | 103.44s |
| b5-50 | constraint_kpd3_search | 10 | 10 | 974.500 | 970.350 | 953.500 | 1013.000 | 0.000 | 86.47s |
| a6-48 | constraint_only | 10 | 10 | 841.180 | 840.850 | 814.600 | 877.000 | 0.000 | 22.12s |
| a6-48 | constraint_ppdd_search | 10 | 10 | 841.390 | 837.350 | 827.200 | 855.100 | 0.000 | 81.92s |
| a6-48 | constraint_kpd3_search | 10 | 10 | 840.030 | 846.950 | 804.600 | 862.300 | 0.000 | 73.22s |
| b6-48 | constraint_only | 10 | 10 | 924.060 | 923.750 | 902.100 | 937.100 | 0.000 | 20.62s |
| b6-48 | constraint_ppdd_search | 10 | 10 | 919.690 | 923.300 | 893.600 | 935.800 | 0.000 | 58.34s |
| b6-48 | constraint_kpd3_search | 10 | 10 | 913.950 | 911.800 | 898.900 | 934.400 | 0.000 | 84.54s |
| a7-56 | constraint_only | 10 | 10 | 1079.230 | 1081.200 | 1054.600 | 1105.400 | 0.000 | 32.77s |
| a7-56 | constraint_ppdd_search | 10 | 10 | 1073.010 | 1078.550 | 1049.400 | 1096.300 | 0.000 | 159.21s |
| a7-56 | constraint_kpd3_search | 10 | 10 | 1078.020 | 1075.950 | 1057.600 | 1116.800 | 0.000 | 138.56s |
| b7-56 | constraint_only | 10 | 10 | 1086.990 | 1095.400 | 1053.900 | 1104.800 | 0.000 | 59.51s |
| b7-56 | constraint_ppdd_search | 10 | 10 | 1086.090 | 1090.750 | 1055.300 | 1111.800 | 0.000 | 266.72s |
| b7-56 | constraint_kpd3_search | 10 | 10 | 1085.690 | 1089.250 | 1051.800 | 1109.600 | 0.000 | 278.32s |
| a8-64 | constraint_only | 10 | 10 | 1105.010 | 1102.700 | 1085.800 | 1127.100 | 0.000 | 42.69s |
| a8-64 | constraint_ppdd_search | 10 | 10 | 1095.960 | 1100.450 | 1062.300 | 1115.100 | 0.000 | 271.94s |
| a8-64 | constraint_kpd3_search | 10 | 10 | 1083.330 | 1087.200 | 1008.000 | 1130.700 | 0.000 | 314.72s |
| b8-64 | constraint_only | 10 | 10 | 1132.120 | 1128.050 | 1115.100 | 1153.500 | 0.000 | 43.14s |
| b8-64 | constraint_ppdd_search | 10 | 10 | 1126.290 | 1127.900 | 1087.000 | 1147.300 | 0.000 | 176.24s |
| b8-64 | constraint_kpd3_search | 10 | 10 | 1133.320 | 1139.150 | 1100.200 | 1159.100 | 0.000 | 259.86s |

## Leitura parcial

- `PPDD` venceu por media e melhor caso em `a5-40`, `a7-56` e `b8-64`.
- `kPD3` venceu por media e melhor caso em `a6-48`, `b7-56` e `a8-64`.
- Em `b6-48`, `kPD3` venceu por media, mas `PPDD` produziu o melhor caso.
- Em `b5-50`, o metodo puro (`constraint_only`) permaneceu superior em media e melhor caso.

Interpretacao provisoria: os operadores com sequencias agrupadas de pickups/deliveries agregam valor, mas de forma dependente da instancia. A evidencia ate `b8-64` favorece apresentar PPDD/kPD3 como intensificadores complementares, nao como substitutos universalmente dominantes do metodo puro.

## Estado da bateria

- 240/270 execucoes concluidas.
- Processo Python PID `51340` segue ativo.
- `run_stderr.log` permanece vazio.
- Proxima instancia esperada: `a8-96`, ultima da lista principal autorizada.
