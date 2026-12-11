# Checkpoint parcial ampliado da bateria grande Cordeau

Data: 2026-07-11.

Diretorio da bateria:
`experiments/article_vrppdtw/large_benchmark_suite_10seeds/`

## Escopo concluido neste checkpoint

Instancias completas:

- `a5-40`
- `b5-50`
- `a6-48`
- `b6-48`

Metodos:

- `constraint_only`
- `constraint_ppdd_search`
- `constraint_kpd3_search`

Configuracao:

- 10 sementes por metodo;
- populacao 10;
- 10 geracoes;
- `ppdd_attempts=8`;
- `local_search_attempts=3`;
- `max_archive_size=100`.

## Resultados parciais

| Instancia | Metodo | n | Viaveis | Dist. media | Mediana | Melhor | Pior | Viol. media | Tempo medio |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| `a5-40` | `constraint_only` | 10 | 10 | 720.480 | 723.050 | 698.100 | 742.700 | 0.000 | 15.08 s |
| `a5-40` | `constraint_ppdd_search` | 10 | 10 | 709.570 | 707.600 | 694.900 | 727.300 | 0.000 | 41.85 s |
| `a5-40` | `constraint_kpd3_search` | 10 | 10 | 713.200 | 712.300 | 696.500 | 731.500 | 0.000 | 43.89 s |
| `b5-50` | `constraint_only` | 10 | 10 | 959.990 | 962.750 | 931.000 | 980.700 | 0.000 | 28.76 s |
| `b5-50` | `constraint_ppdd_search` | 10 | 10 | 971.060 | 971.750 | 950.100 | 1000.800 | 0.000 | 103.44 s |
| `b5-50` | `constraint_kpd3_search` | 10 | 10 | 974.500 | 970.350 | 953.500 | 1013.000 | 0.000 | 86.47 s |
| `a6-48` | `constraint_only` | 10 | 10 | 841.180 | 840.850 | 814.600 | 877.000 | 0.000 | 22.12 s |
| `a6-48` | `constraint_ppdd_search` | 10 | 10 | 841.390 | 837.350 | 827.200 | 855.100 | 0.000 | 81.92 s |
| `a6-48` | `constraint_kpd3_search` | 10 | 10 | 840.030 | 846.950 | 804.600 | 862.300 | 0.000 | 73.22 s |
| `b6-48` | `constraint_only` | 10 | 10 | 924.060 | 923.750 | 902.100 | 937.100 | 0.000 | 20.62 s |
| `b6-48` | `constraint_ppdd_search` | 10 | 10 | 919.690 | 923.300 | 893.600 | 935.800 | 0.000 | 58.34 s |
| `b6-48` | `constraint_kpd3_search` | 10 | 10 | 913.950 | 911.800 | 898.900 | 934.400 | 0.000 | 84.54 s |

## Vencedores por instancia

| Instancia | Melhor media | Melhor caso |
|---|---|---|
| `a5-40` | `constraint_ppdd_search` | `constraint_ppdd_search` |
| `b5-50` | `constraint_only` | `constraint_only` |
| `a6-48` | `constraint_kpd3_search` | `constraint_kpd3_search` |
| `b6-48` | `constraint_kpd3_search` | `constraint_ppdd_search` |

## Leitura provisoria

- Todas as quatro instancias completas atingiram 100% de viabilidade em todos
  os metodos.
- O ganho dos operadores PPDD/kPD3 nao e uniforme, mas aparece em instancias
  especificas:
  - PPDD venceu `a5-40` em media e melhor caso;
  - kPD3 venceu `a6-48` em media e melhor caso;
  - kPD3 venceu `b6-48` em media, enquanto PPDD obteve o melhor caso;
  - `constraint_only` venceu `b5-50` em media e melhor caso.
- A leitura editorial recomendada e apresentar PPDD/kPD3 como intensificadores
  complementares, com custo computacional maior e beneficio dependente da
  estrutura da instancia.
- A decisao final para artigo e relatorio deve aguardar a conclusao das demais
  instancias grandes: `a7-56`, `b7-56`, `a8-64`, `b8-64` e `a8-96`.

