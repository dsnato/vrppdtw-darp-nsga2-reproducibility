# Checkpoint parcial da bateria grande Cordeau ate `a8-64`

Data: 2026-07-11.

Diretorio da bateria:
`experiments/article_vrppdtw/large_benchmark_suite_10seeds/`

## Instancias completas

- `a5-40`
- `b5-50`
- `a6-48`
- `b6-48`
- `a7-56`
- `b7-56`
- `a8-64`

Configuracao: 10 sementes por metodo, populacao 10, 10 geracoes,
`ppdd_attempts=8`, `local_search_attempts=3` e `max_archive_size=100`.

## Destaque de `a8-64`

| Instancia | Metodo | n | Viaveis | Dist. media | Mediana | Melhor | Pior | Viol. media | Tempo medio |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| `a8-64` | `constraint_only` | 10 | 10 | 1105.010 | 1102.700 | 1085.800 | 1127.100 | 0.000 | 42.69 s |
| `a8-64` | `constraint_ppdd_search` | 10 | 10 | 1095.960 | 1100.450 | 1062.300 | 1115.100 | 0.000 | 271.94 s |
| `a8-64` | `constraint_kpd3_search` | 10 | 10 | 1083.330 | 1087.200 | 1008.000 | 1130.700 | 0.000 | 314.72 s |

## Vencedores por instancia ate aqui

| Instancia | Melhor media | Melhor caso |
|---|---|---|
| `a5-40` | `constraint_ppdd_search` | `constraint_ppdd_search` |
| `b5-50` | `constraint_only` | `constraint_only` |
| `a6-48` | `constraint_kpd3_search` | `constraint_kpd3_search` |
| `b6-48` | `constraint_kpd3_search` | `constraint_ppdd_search` |
| `a7-56` | `constraint_ppdd_search` | `constraint_ppdd_search` |
| `b7-56` | `constraint_kpd3_search` | `constraint_kpd3_search` |
| `a8-64` | `constraint_kpd3_search` | `constraint_kpd3_search` |

## Leitura provisoria

- Todas as sete instancias completas mantiveram 100% de viabilidade em todos os
  metodos.
- Em `a8-64`, kPD3 apresentou ganho expressivo: melhor media e melhor caso,
  incluindo melhor solucao de 1008.000 contra 1085.800 do metodo puro.
- O custo computacional dos operadores segue maior: em `a8-64`, kPD3 consumiu
  em media 314.72 s contra 42.69 s do metodo puro.
- A narrativa permanece: o decodificador restritivo e rapido e robusto; PPDD e
  kPD3 funcionam como intensificadores de qualidade, principalmente nas
  instancias maiores, com custo adicional.

