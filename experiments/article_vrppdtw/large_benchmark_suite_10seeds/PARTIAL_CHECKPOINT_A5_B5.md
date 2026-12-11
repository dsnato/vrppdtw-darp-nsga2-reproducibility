# Checkpoint parcial da bateria grande Cordeau

Data: 2026-07-11.

Diretorio da bateria:
`experiments/article_vrppdtw/large_benchmark_suite_10seeds/`

## Escopo concluido neste checkpoint

Instancias completas:

- `a5-40`
- `b5-50`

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

## Leitura provisoria

- Em `a5-40`, `constraint_ppdd_search` foi o melhor metodo por distancia media
  e melhor caso, mantendo 100% de viabilidade.
- Em `b5-50`, `constraint_only` foi o melhor metodo por distancia media e
  melhor caso, tambem com 100% de viabilidade.
- A diferenca entre `a5-40` e `b5-50` indica que os operadores PPDD/kPD3 devem
  ser tratados como extensoes complementares, nao como substitutos universais do
  decodificador restritivo.
- A decisao editorial deve aguardar a conclusao das demais instancias grandes
  antes de atualizar o artigo e o relatorio.

